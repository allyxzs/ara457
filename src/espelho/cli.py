"""CLI do Espelho: demo, scan, serve, grafico, help.

Códigos de saída: 0 tudo alinhado (ou demo) · 1 há divergências no scan
(útil em CI local) · 2 uso/entrada inválida. `--sem-falhar` força 0.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from . import __version__
from .core import (ErroEspelho, comparar, descobrir_na_pasta, exemplo,
                   ler_arquivo, nome_do_arquivo)
from .report import grafico_svg, texto
from .server import PORTA_PADRAO, servir

AJUDA = """ARA 457 · Espelho — detector local de ambientes divergentes
Três ambientes, um só reflexo.

Uso:
  ./bin/ara457 demo [--json]
      Compara o exemplo embutido (dev × staging × prod, valores sintéticos).

  ./bin/ara457 scan <arquivos…> [opções]
      Compara arquivos de configuração locais (.env, JSON, INI, YAML).
      Nomeie cada ambiente com nome=caminho ou deixe o nome vir do arquivo
      (.env → dev, .env.staging → staging, .env.production → prod).
      Um único argumento que seja uma pasta procura .env* dentro dela.
      Sai com código 1 se houver divergência (bom para CI), 0 se alinhado.

  ./bin/ara457 serve [--porta N]
      Sala de espelhos em http://127.0.0.1:4570 (somente nesta máquina).

  ./bin/ara457 grafico [saida.svg]
      Gera o gráfico SVG do exemplo (padrão: assets/grafico.svg).

  ./bin/ara457 help
      Esta ajuda. (--help e -h também funcionam; --version mostra a versão.)

Opções do scan:
  --json              relatório em JSON (só nomes, estados e hashes)
  --esperado CHAVE    diferença esperada nesta chave (repete ou usa vírgula)
  --ignorar CHAVE     não compara esta chave (repete ou usa vírgula)
  --sem-falhar        sai com 0 mesmo havendo divergência

Privacidade: 100% local, sem rede. Nenhum valor de configuração é exibido,
gravado ou enviado — o relatório traz só nomes de chaves, estados
(presente/ausente/vazia), tipos e um hash curto de cada valor.
"""


def _opcoes_lista(args: list, bandeira: str) -> tuple:
    """Extrai --bandeira A,B (repetível); devolve (valores, resto)."""
    valores, resto, i = [], [], 0
    while i < len(args):
        arg = args[i]
        if arg == bandeira:
            if i + 1 >= len(args):
                raise ErroEspelho(f"{bandeira} precisa de um valor")
            valores += [v.strip() for v in args[i + 1].split(",") if v.strip()]
            i += 2
        elif arg.startswith(bandeira + "="):
            valores += [v.strip() for v in arg.split("=", 1)[1].split(",")
                        if v.strip()]
            i += 1
        else:
            resto.append(arg)
            i += 1
    return valores, resto


def _cmd_demo(args: list) -> int:
    if args not in ([], ["--json"]):
        raise ErroEspelho("uso: ara457 demo [--json]")
    relatorio = exemplo()
    if args == ["--json"]:
        print(json.dumps(relatorio.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(texto(relatorio), end="")
    return 0


def _cmd_scan(args: list) -> int:
    esperadas, args = _opcoes_lista(args, "--esperado")
    ignorar, args = _opcoes_lista(args, "--ignorar")
    em_json = "--json" in args
    sem_falhar = "--sem-falhar" in args
    alvos = [a for a in args if a not in ("--json", "--sem-falhar")]
    desconhecidas = [a for a in alvos if a.startswith("--")]
    if desconhecidas:
        raise ErroEspelho("opção desconhecida: " + desconhecidas[0])
    if not alvos:
        raise ErroEspelho("uso: ara457 scan <arquivos…> "
                          "(ex.: scan .env .env.staging .env.production)")

    pares = []  # (nome, caminho)
    if len(alvos) == 1 and "=" not in alvos[0] and Path(alvos[0]).is_dir():
        for caminho in descobrir_na_pasta(Path(alvos[0])):
            pares.append((nome_do_arquivo(caminho), caminho))
    else:
        for alvo in alvos:
            if "=" in alvo and not Path(alvo).exists():
                nome, _, caminho = alvo.partition("=")
                if not nome.strip() or not caminho.strip():
                    raise ErroEspelho(f"alvo inválido: {alvo} "
                                      "(esperado nome=caminho)")
                pares.append((nome.strip(), Path(caminho.strip())))
            else:
                caminho = Path(alvo)
                pares.append((nome_do_arquivo(caminho), caminho))

    ambientes = [ler_arquivo(caminho, nome) for nome, caminho in pares]
    relatorio = comparar(ambientes, esperadas=esperadas, ignorar=ignorar)
    if em_json:
        print(json.dumps(relatorio.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(texto(relatorio), end="")
    if relatorio.tem_problema and not sem_falhar:
        return 1
    return 0


def _cmd_serve(args: list) -> int:
    porta = PORTA_PADRAO
    i = 0
    while i < len(args):
        if args[i] == "--porta" and i + 1 < len(args):
            try:
                porta = int(args[i + 1])
            except ValueError:
                raise ErroEspelho("--porta precisa ser um número") from None
            i += 2
        elif args[i].startswith("--porta="):
            try:
                porta = int(args[i].split("=", 1)[1])
            except ValueError:
                raise ErroEspelho("--porta precisa ser um número") from None
            i += 1
        else:
            raise ErroEspelho("uso: ara457 serve [--porta N]")
    if not 1 <= porta <= 65535:
        raise ErroEspelho("--porta fora do intervalo 1–65535")
    servir(porta)
    return 0


def _cmd_grafico(args: list) -> int:
    if len(args) > 1:
        raise ErroEspelho("uso: ara457 grafico [saida.svg]")
    if args:
        destino = Path(args[0])
    else:
        destino = Path(__file__).resolve().parents[2] / "assets" / "grafico.svg"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(grafico_svg(exemplo()), encoding="utf-8")
    print(f"gráfico gravado em {destino}")
    return 0


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    comando = args[0] if args else "help"
    resto = args[1:]
    try:
        if comando in ("help", "--help", "-h"):
            print(AJUDA)
            return 0
        if comando in ("--version", "-V", "version"):
            print(f"ara457-espelho {__version__}")
            return 0
        if comando == "demo":
            return _cmd_demo(resto)
        if comando == "scan":
            return _cmd_scan(resto)
        if comando == "serve":
            return _cmd_serve(resto)
        if comando == "grafico":
            return _cmd_grafico(resto)
        print(f"comando desconhecido: {comando}\n", file=sys.stderr)
        print(AJUDA, file=sys.stderr)
        return 2
    except ErroEspelho as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
