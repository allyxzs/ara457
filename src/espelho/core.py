"""Núcleo do Espelho: leitura de configs e comparação entre ambientes.

Privacidade por construção: os valores lidos vivem só em memória durante a
comparação. O relatório carrega apenas nomes de chaves, estados
(presente/ausente/vazia), tipos inferidos e um hash curto (8 hex do
SHA-256) de cada valor — nunca o valor em si. Avisos de leitura citam
número de linha e nome de chave, jamais o conteúdo da linha.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

MAX_BYTES = 1_000_000          # teto por arquivo de configuração
MAX_CHAVES = 5_000             # teto de chaves por ambiente
MAX_AMBIENTES = 8
MIN_AMBIENTES = 2

# Chaves cujo valor idêntico em todos os ambientes merece alerta: segredo
# compartilhado entre dev e produção é vazamento esperando acontecer.
_RE_SENSIVEL = re.compile(
    r"(SECRET|TOKEN|PASSWORD|PASSWD|API_?KEY|PRIVATE|CREDENTIAL|"
    r"ACCESS_?KEY|AUTH|CERT|_DSN$|WEBHOOK)", re.IGNORECASE)

# Valores que cheiram a "esqueci de preencher de verdade".
_PLACEHOLDERS = {
    "changeme", "change-me", "change_me", "example", "exemplo", "todo",
    "xxx", "xxxx", "placeholder", "your-key-here", "sua-chave-aqui",
    "replace-me", "replaceme", "dummy", "test123", "123456", "senha123",
    "password", "secret", "none", "null", "undefined", "<valor>",
}
_RE_PLACEHOLDER = re.compile(
    r"^(<[^>]+>|\$\{[^}]+\}|x{3,}.*|.*-xxxx.*|your[-_].*|sua[-_].*)$",
    re.IGNORECASE)

_RE_CHAVE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")
_RE_INTEIRO = re.compile(r"^[+-]?\d+$")
_RE_DECIMAL = re.compile(r"^[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?$")
_RE_URL = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://\S+$")
_BOOLEANOS = {"true", "false", "yes", "no", "on", "off", "sim", "nao", "não"}

STATUS_ROTULOS = {
    "alinhada": "alinhada",
    "esperada": "diferença esperada",
    "divergente": "divergente",
    "faltando": "faltando em algum ambiente",
    "vazia": "vazia em algum ambiente",
    "placeholder": "valor placeholder",
    "segredo_repetido": "segredo repetido entre ambientes",
}
# Ordem de gravidade para listar: o pior reflexo primeiro.
ORDEM_STATUS = ["faltando", "segredo_repetido", "placeholder", "vazia",
                "divergente", "esperada", "alinhada"]
PROBLEMAS = {"faltando", "segredo_repetido", "placeholder", "vazia",
             "divergente"}


class ErroEspelho(ValueError):
    """Entrada inválida (vira 400 na API / código 2 na CLI)."""


@dataclass
class Ambiente:
    nome: str
    valores: dict = field(default_factory=dict)      # CHAVE -> valor (memória)
    avisos: list = field(default_factory=list)       # sem conteúdo de linha
    formato: str = "env"


@dataclass
class Reflexo:
    chave: str
    status: str
    sensivel: bool
    por_ambiente: dict          # nome -> {estado, hash, tipo}
    tipos_diferentes: bool = False

    def to_dict(self) -> dict:
        return {
            "chave": self.chave,
            "status": self.status,
            "rotulo": STATUS_ROTULOS[self.status],
            "sensivel": self.sensivel,
            "tipos_diferentes": self.tipos_diferentes,
            "ambientes": self.por_ambiente,
        }


@dataclass
class Relatorio:
    ambientes: list             # nomes, na ordem dada
    reflexos: list              # list[Reflexo]
    resumo: dict
    avisos: dict                # nome -> [avisos]
    ignoradas: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "ambientes": self.ambientes,
            "resumo": self.resumo,
            "reflexos": [r.to_dict() for r in self.reflexos],
            "avisos": self.avisos,
            "ignoradas": self.ignoradas,
        }

    @property
    def tem_problema(self) -> bool:
        return any(r.status in PROBLEMAS for r in self.reflexos)


# --------------------------------------------------------------------------
# Utilidades de valor (nunca devolvem o valor)
# --------------------------------------------------------------------------

def hash_curto(valor: str) -> str:
    """8 primeiros hex do SHA-256 — o suficiente para ver se bate."""
    return hashlib.sha256(valor.encode("utf-8")).hexdigest()[:8]


def eh_sensivel(chave: str) -> bool:
    return bool(_RE_SENSIVEL.search(chave))


def eh_placeholder(valor: str) -> bool:
    v = valor.strip().lower()
    return v in _PLACEHOLDERS or bool(_RE_PLACEHOLDER.match(v))


def tipo_de(valor: str) -> str:
    v = valor.strip()
    if v == "":
        return "vazio"
    if v.lower() in _BOOLEANOS:
        return "booleano"
    if _RE_INTEIRO.match(v):
        return "inteiro"
    if _RE_DECIMAL.match(v):
        return "decimal"
    if _RE_URL.match(v):
        return "url"
    return "texto"


def normalizar_chave(chave: str) -> str:
    return chave.strip().upper().replace("-", "_")


# --------------------------------------------------------------------------
# Leitores: .env / .properties, JSON, INI e YAML simples
# --------------------------------------------------------------------------

def _registrar(amb: Ambiente, chave_bruta: str, valor: str, linha: int) -> None:
    chave = normalizar_chave(chave_bruta)
    if not _RE_CHAVE.match(chave_bruta.strip()):
        amb.avisos.append(f"linha {linha}: chave ignorada (nome inválido)")
        return
    if chave in amb.valores:
        amb.avisos.append(f"linha {linha}: chave {chave} duplicada "
                          "(vale a última ocorrência)")
    amb.valores[chave] = valor
    if len(amb.valores) > MAX_CHAVES:
        raise ErroEspelho(f"ambiente {amb.nome}: mais de {MAX_CHAVES} chaves")


def _desquotar(valor: str) -> str:
    v = valor.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        corpo = v[1:-1]
        if v[0] == '"':
            corpo = (corpo.replace("\\n", "\n").replace("\\t", "\t")
                     .replace('\\"', '"').replace("\\\\", "\\"))
        return corpo
    # comentário no fim da linha, só fora de aspas: "valor # nota"
    corte = v.find(" #")
    if corte != -1:
        v = v[:corte].rstrip()
    return v


def parse_env(texto: str, nome: str) -> Ambiente:
    amb = Ambiente(nome=nome, formato="env")
    for numero, linha in enumerate(texto.splitlines(), start=1):
        s = linha.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[len("export "):].lstrip()
        if "=" not in s:
            amb.avisos.append(f"linha {numero}: sem '=' — ignorada")
            continue
        chave, _, valor = s.partition("=")
        _registrar(amb, chave, _desquotar(valor), numero)
    return amb


def parse_ini(texto: str, nome: str) -> Ambiente:
    amb = Ambiente(nome=nome, formato="ini")
    secao = ""
    for numero, linha in enumerate(texto.splitlines(), start=1):
        s = linha.strip()
        if not s or s.startswith(("#", ";")):
            continue
        if s.startswith("[") and s.endswith("]"):
            secao = s[1:-1].strip()
            continue
        separador = "=" if "=" in s else (":" if ":" in s else "")
        if not separador:
            amb.avisos.append(f"linha {numero}: sem separador — ignorada")
            continue
        chave, _, valor = s.partition(separador)
        completa = f"{secao}.{chave.strip()}" if secao else chave.strip()
        _registrar(amb, completa, _desquotar(valor), numero)
    return amb


def parse_yaml(texto: str, nome: str) -> Ambiente:
    """YAML simples: pares chave: valor com aninhamento por indentação."""
    amb = Ambiente(nome=nome, formato="yaml")
    pilha: list = []            # [(indentação, chave)]
    for numero, linha in enumerate(texto.splitlines(), start=1):
        if not linha.strip() or linha.strip().startswith("#"):
            continue
        if linha.strip() in ("---", "..."):
            continue
        indent = len(linha) - len(linha.lstrip(" "))
        s = linha.strip()
        if s.startswith("- ") or ":" not in s:
            amb.avisos.append(f"linha {numero}: fora do YAML simples — "
                              "ignorada")
            continue
        chave, _, valor = s.partition(":")
        chave = chave.strip().strip("\"'")
        valor = valor.strip()
        while pilha and pilha[-1][0] >= indent:
            pilha.pop()
        caminho = ".".join([c for _, c in pilha] + [chave])
        if valor == "":
            pilha.append((indent, chave))
        else:
            _registrar(amb, caminho, _desquotar(valor), numero)
    return amb


def _achatar_json(obj, prefixo: str, amb: Ambiente) -> None:
    if isinstance(obj, dict):
        for chave in sorted(obj):
            caminho = f"{prefixo}.{chave}" if prefixo else str(chave)
            _achatar_json(obj[chave], caminho, amb)
    elif isinstance(obj, list):
        _registrar(amb, prefixo,
                   json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
                   0)
    elif obj is None:
        _registrar(amb, prefixo, "", 0)
    elif isinstance(obj, bool):
        _registrar(amb, prefixo, "true" if obj else "false", 0)
    else:
        _registrar(amb, prefixo, str(obj), 0)


def parse_json(texto: str, nome: str) -> Ambiente:
    try:
        dados = json.loads(texto)
    except ValueError:
        raise ErroEspelho(f"ambiente {nome}: JSON inválido") from None
    if not isinstance(dados, dict):
        raise ErroEspelho(f"ambiente {nome}: JSON precisa ser um objeto")
    amb = Ambiente(nome=nome, formato="json")
    _achatar_json(dados, "", amb)
    return amb


def detectar_formato(texto: str, caminho: str = "") -> str:
    ext = Path(caminho).suffix.lower() if caminho else ""
    if ext == ".json":
        return "json"
    if ext in (".ini", ".cfg", ".conf"):
        return "ini"
    if ext in (".yaml", ".yml"):
        return "yaml"
    if texto.lstrip().startswith("{"):
        return "json"
    return "env"


def parse_texto(texto: str, nome: str, formato: str = "") -> Ambiente:
    if not isinstance(texto, str):
        raise ErroEspelho(f"ambiente {nome}: conteúdo precisa ser texto")
    if len(texto.encode("utf-8")) > MAX_BYTES:
        raise ErroEspelho(f"ambiente {nome}: arquivo grande demais "
                          f"(máx. {MAX_BYTES // 1000} KB)")
    fmt = formato or detectar_formato(texto)
    leitor = {"env": parse_env, "ini": parse_ini, "yaml": parse_yaml,
              "json": parse_json}.get(fmt)
    if leitor is None:
        raise ErroEspelho(f"formato desconhecido: {fmt}")
    return leitor(texto, nome)


def ler_arquivo(caminho: Path, nome: str) -> Ambiente:
    if not caminho.is_file():
        raise ErroEspelho(f"arquivo não encontrado: {caminho}")
    if caminho.stat().st_size > MAX_BYTES:
        raise ErroEspelho(f"{caminho}: grande demais "
                          f"(máx. {MAX_BYTES // 1000} KB)")
    try:
        texto = caminho.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise ErroEspelho(f"não consegui ler {caminho} como UTF-8") from None
    amb = parse_texto(texto, nome, detectar_formato(texto, str(caminho)))
    return amb


def nome_do_arquivo(caminho: Path) -> str:
    """Infere o nome do ambiente: .env→dev, .env.production→prod etc."""
    nome = caminho.name.lower()
    apelidos = {"production": "prod", "prod": "prod", "staging": "staging",
                "stage": "staging", "development": "dev", "dev": "dev",
                "test": "test", "testing": "test", "local": "local"}
    if nome in (".env", "env"):
        return "dev"
    if nome.startswith(".env."):
        resto = nome[len(".env."):]
        return apelidos.get(resto, resto)
    tronco = caminho.stem.lower()
    for separador in (".", "-", "_"):
        if separador in tronco:
            cauda = tronco.rsplit(separador, 1)[-1]
            if cauda in apelidos:
                return apelidos[cauda]
            cabeca = tronco.split(separador, 1)[0]
            if cabeca in apelidos:
                return apelidos[cabeca]
    return apelidos.get(tronco, tronco)


def descobrir_na_pasta(pasta: Path) -> list:
    """Acha configs de ambiente numa pasta: .env, .env.*, *.env."""
    if not pasta.is_dir():
        raise ErroEspelho(f"pasta não encontrada: {pasta}")
    achados = []
    for filho in sorted(pasta.iterdir()):
        if not filho.is_file():
            continue
        n = filho.name.lower()
        if n == ".env" or n.startswith(".env.") or n.endswith(".env"):
            if n.endswith((".example", ".sample", ".template", ".dist")):
                continue
            achados.append(filho)
    if len(achados) < MIN_AMBIENTES:
        raise ErroEspelho(
            f"achei {len(achados)} arquivo(s) de ambiente em {pasta}; "
            "preciso de pelo menos 2 (.env, .env.staging, .env.production…)")
    return achados


# --------------------------------------------------------------------------
# Comparação
# --------------------------------------------------------------------------

def _classificar(chave: str, valores: dict, esperadas: set) -> str:
    presentes = {n: v for n, v in valores.items() if v is not None}
    if len(presentes) < len(valores):
        return "faltando"
    if any(v.strip() == "" for v in presentes.values()):
        return "vazia"
    if any(eh_placeholder(v) for v in presentes.values()):
        return "placeholder"
    distintos = set(presentes.values())
    if len(distintos) == 1:
        if eh_sensivel(chave) and len(presentes) > 1:
            return "segredo_repetido"
        return "alinhada"
    if chave in esperadas:
        return "esperada"
    return "divergente"


def comparar(ambientes: list, esperadas=(), ignorar=()) -> Relatorio:
    if len(ambientes) < MIN_AMBIENTES:
        raise ErroEspelho("preciso de pelo menos 2 ambientes para comparar")
    if len(ambientes) > MAX_AMBIENTES:
        raise ErroEspelho(f"no máximo {MAX_AMBIENTES} ambientes por vez")
    nomes = [a.nome for a in ambientes]
    if len(set(nomes)) != len(nomes):
        raise ErroEspelho("nomes de ambiente repetidos: " + ", ".join(nomes))
    esperadas_set = {normalizar_chave(c) for c in esperadas if str(c).strip()}
    ignorar_set = {normalizar_chave(c) for c in ignorar if str(c).strip()}

    todas = set()
    for amb in ambientes:
        todas.update(amb.valores)
    ignoradas = sorted(todas & ignorar_set)
    chaves = sorted(todas - ignorar_set)

    reflexos = []
    for chave in chaves:
        valores = {a.nome: a.valores.get(chave) for a in ambientes}
        status = _classificar(chave, valores, esperadas_set)
        por_ambiente = {}
        tipos = set()
        for nome, valor in valores.items():
            if valor is None:
                por_ambiente[nome] = {"estado": "ausente", "hash": None,
                                      "tipo": None}
            elif valor.strip() == "":
                por_ambiente[nome] = {"estado": "vazia", "hash": None,
                                      "tipo": "vazio"}
                tipos.add("vazio")
            else:
                tipo = tipo_de(valor)
                tipos.add(tipo)
                por_ambiente[nome] = {"estado": "presente",
                                      "hash": hash_curto(valor),
                                      "tipo": tipo}
        reflexos.append(Reflexo(
            chave=chave, status=status, sensivel=eh_sensivel(chave),
            por_ambiente=por_ambiente,
            tipos_diferentes=len(tipos - {"vazio"}) > 1))

    reflexos.sort(key=lambda r: (ORDEM_STATUS.index(r.status), r.chave))
    contagem = {s: 0 for s in STATUS_ROTULOS}
    for r in reflexos:
        contagem[r.status] += 1
    total = len(reflexos)
    sem_problema = contagem["alinhada"] + contagem["esperada"]
    resumo = {
        "total_chaves": total,
        "por_status": contagem,
        "problemas": sum(contagem[s] for s in PROBLEMAS),
        "indice_reflexo": round(100.0 * sem_problema / total, 1) if total else 100.0,
        "chaves_por_ambiente": {a.nome: len(a.valores) for a in ambientes},
    }
    return Relatorio(
        ambientes=nomes, reflexos=reflexos, resumo=resumo,
        avisos={a.nome: a.avisos for a in ambientes if a.avisos},
        ignoradas=ignoradas)


# --------------------------------------------------------------------------
# Exemplo determinístico (valores sintéticos, nenhum segredo de verdade)
# --------------------------------------------------------------------------

ESPERADAS_EXEMPLO = ["APP_ENV", "DATABASE_URL", "PUBLIC_URL"]

EXEMPLO = {
    "dev": """\
# ambiente de desenvolvimento (exemplo sintético)
APP_NAME=espelho-app
APP_ENV=dev
PORT=3000
DEBUG=true
LOG_LEVEL=debug
CACHE_TTL_S=60
DATABASE_URL=postgres://localhost:5432/espelho_dev
PUBLIC_URL=http://localhost:3000
API_KEY=dev-chave-sintetica-001
SESSION_SECRET=segredo-sintetico-repetido
FEATURE_BETA=true
SMTP_HOST=localhost
PAYMENT_WEBHOOK_SECRET=whsec_sintetico_dev
SENTRY_DSN=https://exemplo@sentry.invalid/1
ANALYTICS_ID=UA-000001
LEGACY_MODE=on
""",
    "staging": """\
# ambiente de homologação (exemplo sintético)
APP_NAME=espelho-app
APP_ENV=staging
PORT=3000
DEBUG=false
LOG_LEVEL=info
CACHE_TTL_S=60
DATABASE_URL=postgres://db-staging.internal:5432/espelho
PUBLIC_URL=https://staging.exemplo.com
API_KEY=staging-chave-sintetica-002
SESSION_SECRET=segredo-sintetico-repetido
FEATURE_BETA=true
SMTP_HOST=smtp.exemplo.com
SENTRY_DSN=
ANALYTICS_ID=changeme
""",
    "prod": """\
# ambiente de produção (exemplo sintético)
APP_NAME=espelho-app
APP_ENV=production
PORT=8080
DEBUG=false
LOG_LEVEL=info
CACHE_TTL_S=60
DATABASE_URL=postgres://db-prod.internal:5432/espelho
PUBLIC_URL=https://app.exemplo.com
API_KEY=prod-chave-sintetica-003
SESSION_SECRET=segredo-sintetico-repetido
FEATURE_BETA=false
PAYMENT_WEBHOOK_SECRET=whsec_sintetico_prod
SENTRY_DSN=https://exemplo@sentry.invalid/2
ANALYTICS_ID=UA-000999
""",
}


def exemplo() -> Relatorio:
    ambientes = [parse_texto(texto, nome) for nome, texto in EXEMPLO.items()]
    return comparar(ambientes, esperadas=ESPERADAS_EXEMPLO)
