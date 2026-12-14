"""Servidor local do Espelho — somente 127.0.0.1, só biblioteca padrão.

API JSON:
  GET  /                sala de espelhos (interface)
  GET  /api/saude       {"ok": true, ...}
  GET  /api/exemplo     relatório do exemplo determinístico
  GET  /api/grafico.svg gráfico SVG do exemplo
  POST /api/comparar    {"ambientes": {"dev": "…", "prod": "…"},
                         "esperadas"?: ["DATABASE_URL"], "ignorar"?: []}
Erros: 400 entrada inválida · 404 rota desconhecida · 405 método errado.
A resposta nunca contém valores de configuração — só nomes e hashes.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .core import (ErroEspelho, comparar, exemplo, parse_texto)
from .report import grafico_svg
from .web import PAGINA

HOST = "127.0.0.1"
PORTA_PADRAO = 4570
LIMITE_CORPO = 1_000_000

ROTAS_GET = {"/", "/api/saude", "/api/exemplo", "/api/grafico.svg"}
ROTAS_POST = {"/api/comparar"}


def _lista_de_chaves(dados: dict, campo: str) -> list:
    valor = dados.get(campo) or []
    if isinstance(valor, str):
        valor = [v.strip() for v in valor.split(",")]
    if not isinstance(valor, list) or not all(
            isinstance(v, str) for v in valor):
        raise ErroEspelho(f"'{campo}' precisa ser uma lista de chaves")
    return [v for v in valor if v.strip()]


class Manipulador(BaseHTTPRequestHandler):
    server_version = f"Espelho/{__version__}"

    def _enviar(self, status: int, corpo: bytes, tipo: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, status: int, dados: dict) -> None:
        self._enviar(status,
                     json.dumps(dados, ensure_ascii=False).encode("utf-8"),
                     "application/json; charset=utf-8")

    def _erro(self, status: int, mensagem: str) -> None:
        self._json(status, {"erro": mensagem})

    def log_message(self, formato, *args):  # silêncio no terminal
        pass

    def do_GET(self) -> None:
        rota = self.path.split("?", 1)[0]
        if rota == "/":
            self._enviar(200, PAGINA.encode("utf-8"),
                         "text/html; charset=utf-8")
        elif rota == "/api/saude":
            self._json(200, {"ok": True, "app": "ara457-espelho",
                             "versao": __version__})
        elif rota == "/api/exemplo":
            self._json(200, exemplo().to_dict())
        elif rota == "/api/grafico.svg":
            self._enviar(200, grafico_svg(exemplo()).encode("utf-8"),
                         "image/svg+xml; charset=utf-8")
        elif rota in ROTAS_POST:
            self._erro(405, "use POST /api/comparar")
        else:
            self._erro(404, f"rota não encontrada: {rota}")

    def do_POST(self) -> None:
        rota = self.path.split("?", 1)[0]
        if rota not in ROTAS_POST:
            if rota in ROTAS_GET:
                self._erro(405, "método não permitido nesta rota")
            else:
                self._erro(404, f"rota não encontrada: {rota}")
            return
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tamanho = 0
        if tamanho <= 0 or tamanho > LIMITE_CORPO:
            self._erro(400, "corpo JSON ausente ou grande demais (máx. 1 MB)")
            return
        try:
            dados = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._erro(400, "JSON inválido")
            return
        if not isinstance(dados, dict):
            self._erro(400, "esperado um objeto JSON")
            return
        ambientes_brutos = dados.get("ambientes")
        if not isinstance(ambientes_brutos, dict):
            self._erro(400, "'ambientes' precisa ser um objeto "
                            "{nome: texto da configuração}")
            return
        try:
            ambientes = []
            for nome, conteudo in ambientes_brutos.items():
                nome = str(nome).strip()
                if not nome:
                    raise ErroEspelho("nome de ambiente vazio")
                if not isinstance(conteudo, str):
                    raise ErroEspelho(
                        f"ambiente {nome}: conteúdo precisa ser texto")
                ambientes.append(parse_texto(conteudo, nome))
            relatorio = comparar(
                ambientes,
                esperadas=_lista_de_chaves(dados, "esperadas"),
                ignorar=_lista_de_chaves(dados, "ignorar"))
        except ErroEspelho as erro:
            self._erro(400, str(erro))
            return
        self._json(200, relatorio.to_dict())

    def do_PUT(self) -> None:
        self._metodo_errado()

    def do_DELETE(self) -> None:
        self._metodo_errado()

    def do_PATCH(self) -> None:
        self._metodo_errado()

    def _metodo_errado(self) -> None:
        rota = self.path.split("?", 1)[0]
        if rota in ROTAS_GET or rota in ROTAS_POST:
            self._erro(405, "método não permitido nesta rota")
        else:
            self._erro(404, f"rota não encontrada: {rota}")


def servir(porta: int = PORTA_PADRAO) -> None:
    servidor = ThreadingHTTPServer((HOST, porta), Manipulador)
    print(f"ARA 457 Espelho em http://{HOST}:{porta} "
          "(somente nesta máquina; Ctrl+C para sair)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEspelhos cobertos. Até logo.")
    finally:
        servidor.server_close()
