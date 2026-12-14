"""Testes do ARA 457 Espelho (unittest, só biblioteca padrão)."""

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from espelho import cli  # noqa: E402
from espelho.core import (ESPERADAS_EXEMPLO, EXEMPLO, ErroEspelho,  # noqa: E402
                          comparar, descobrir_na_pasta, eh_placeholder,
                          eh_sensivel, exemplo, hash_curto, ler_arquivo,
                          nome_do_arquivo, parse_texto, tipo_de)
from espelho.report import grafico_svg, texto  # noqa: E402
from espelho.server import HOST, Manipulador  # noqa: E402


def amb(nome, texto_cfg, formato=""):
    return parse_texto(texto_cfg, nome, formato)


def status_de(rel, chave):
    return {r.chave: r.status for r in rel.reflexos}[chave]


class TestExemplo(unittest.TestCase):
    def test_total_e_ambientes(self):
        rel = exemplo()
        self.assertEqual(rel.ambientes, ["dev", "staging", "prod"])
        self.assertEqual(rel.resumo["total_chaves"], 16)
        self.assertEqual(rel.resumo["chaves_por_ambiente"],
                         {"dev": 16, "staging": 14, "prod": 14})

    def test_contagem_por_status(self):
        self.assertEqual(exemplo().resumo["por_status"], {
            "alinhada": 2, "esperada": 3, "divergente": 5, "faltando": 3,
            "vazia": 1, "placeholder": 1, "segredo_repetido": 1})

    def test_indice_e_problemas(self):
        rel = exemplo()
        self.assertEqual(rel.resumo["problemas"], 11)
        self.assertEqual(rel.resumo["indice_reflexo"], 31.2)
        self.assertTrue(rel.tem_problema)

    def test_status_chave_a_chave(self):
        rel = exemplo()
        esperado = {
            "APP_NAME": "alinhada", "CACHE_TTL_S": "alinhada",
            "APP_ENV": "esperada", "DATABASE_URL": "esperada",
            "PUBLIC_URL": "esperada", "PORT": "divergente",
            "DEBUG": "divergente", "LOG_LEVEL": "divergente",
            "API_KEY": "divergente", "FEATURE_BETA": "divergente",
            "SMTP_HOST": "faltando", "PAYMENT_WEBHOOK_SECRET": "faltando",
            "LEGACY_MODE": "faltando", "SENTRY_DSN": "vazia",
            "ANALYTICS_ID": "placeholder",
            "SESSION_SECRET": "segredo_repetido",
        }
        for chave, status in esperado.items():
            self.assertEqual(status_de(rel, chave), status, chave)

    def test_ordenacao_pior_primeiro(self):
        rel = exemplo()
        self.assertEqual(rel.reflexos[0].status, "faltando")
        self.assertEqual(rel.reflexos[-1].status, "alinhada")

    def test_exemplo_bate_com_arquivos(self):
        for nome, conteudo in EXEMPLO.items():
            arquivo = RAIZ / "exemplo" / f"{nome}.env"
            self.assertEqual(arquivo.read_text(encoding="utf-8"), conteudo)

    def test_esperadas_do_exemplo(self):
        self.assertEqual(ESPERADAS_EXEMPLO,
                         ["APP_ENV", "DATABASE_URL", "PUBLIC_URL"])


class TestPrivacidade(unittest.TestCase):
    SEGREDOS = ["segredo-sintetico-repetido", "dev-chave-sintetica-001",
                "whsec_sintetico_prod", "postgres://db-prod.internal",
                "espelho-app", "staging.exemplo.com"]

    def test_json_sem_valores(self):
        bruto = json.dumps(exemplo().to_dict(), ensure_ascii=False)
        for segredo in self.SEGREDOS:
            self.assertNotIn(segredo, bruto)

    def test_texto_sem_valores(self):
        relatorio = texto(exemplo())
        for segredo in self.SEGREDOS:
            self.assertNotIn(segredo, relatorio)

    def test_grafico_sem_valores(self):
        svg = grafico_svg(exemplo())
        for segredo in self.SEGREDOS:
            self.assertNotIn(segredo, svg)

    def test_aviso_sem_conteudo_da_linha(self):
        a = amb("dev", "LINHA_SEM_IGUAL segredo-que-nao-pode-vazar\nA=1\n")
        self.assertEqual(len(a.avisos), 1)
        self.assertNotIn("segredo-que-nao-pode-vazar", a.avisos[0])

    def test_hash_curto_formato(self):
        h = hash_curto("qualquer-coisa")
        self.assertEqual(len(h), 8)
        int(h, 16)  # é hexadecimal
        self.assertEqual(h, hash_curto("qualquer-coisa"))
        self.assertNotEqual(h, hash_curto("outra-coisa"))


class TestParserEnv(unittest.TestCase):
    def test_basico_e_comentarios(self):
        a = amb("dev", "# nota\n\nA=1\nB=dois\n")
        self.assertEqual(a.valores, {"A": "1", "B": "dois"})

    def test_export_e_espacos(self):
        a = amb("dev", "export A = 1 \n")
        self.assertEqual(a.valores, {"A": "1"})

    def test_aspas_duplas_e_simples(self):
        a = amb("dev", 'A="com espacos"\nB=\'literal # nao-comentario\'\n')
        self.assertEqual(a.valores["A"], "com espacos")
        self.assertEqual(a.valores["B"], "literal # nao-comentario")

    def test_comentario_no_fim(self):
        a = amb("dev", "A=valor # nota\nB=sem#nota\n")
        self.assertEqual(a.valores["A"], "valor")
        self.assertEqual(a.valores["B"], "sem#nota")

    def test_igual_dentro_do_valor(self):
        a = amb("dev", "URL=postgres://h/db?ssl=true&x=1\n")
        self.assertEqual(a.valores["URL"], "postgres://h/db?ssl=true&x=1")

    def test_chave_minuscula_normaliza(self):
        a = amb("dev", "database_url=x\n")
        self.assertIn("DATABASE_URL", a.valores)

    def test_duplicada_vale_ultima_com_aviso(self):
        a = amb("dev", "A=1\nA=2\n")
        self.assertEqual(a.valores["A"], "2")
        self.assertTrue(any("duplicada" in x for x in a.avisos))

    def test_linha_invalida_vira_aviso(self):
        a = amb("dev", "isto nao e config\nA=1\n")
        self.assertEqual(a.valores, {"A": "1"})
        self.assertEqual(len(a.avisos), 1)

    def test_valor_vazio(self):
        a = amb("dev", "A=\nB= \n")
        self.assertEqual(a.valores, {"A": "", "B": ""})


class TestOutrosFormatos(unittest.TestCase):
    def test_json_achata_aninhado(self):
        a = amb("dev", '{"db": {"host": "h", "port": 5432}, "debug": true,'
                       ' "nada": null}')
        self.assertEqual(a.formato, "json")
        self.assertEqual(a.valores["DB.HOST"], "h")
        self.assertEqual(a.valores["DB.PORT"], "5432")
        self.assertEqual(a.valores["DEBUG"], "true")
        self.assertEqual(a.valores["NADA"], "")

    def test_json_invalido(self):
        with self.assertRaises(ErroEspelho):
            amb("dev", "{quebrado", "json")

    def test_json_nao_objeto(self):
        with self.assertRaises(ErroEspelho):
            amb("dev", "[1, 2]", "json")

    def test_ini_com_secoes(self):
        a = amb("dev", "[db]\nhost = h\nport: 5432\n; nota\nsolto=1\n", "ini")
        self.assertEqual(a.valores["DB.HOST"], "h")
        self.assertEqual(a.valores["DB.PORT"], "5432")
        self.assertEqual(a.valores["DB.SOLTO"], "1")  # segue na seção [db]

    def test_yaml_simples_aninhado(self):
        a = amb("dev", "app:\n  nome: espelho\n  porta: 3000\ndebug: true\n",
                "yaml")
        self.assertEqual(a.valores["APP.NOME"], "espelho")
        self.assertEqual(a.valores["APP.PORTA"], "3000")
        self.assertEqual(a.valores["DEBUG"], "true")

    def test_formatos_diferentes_comparam(self):
        rel = comparar([amb("dev", "A=1\nB=x\n"),
                        amb("prod", '{"a": 1, "b": "y"}')])
        self.assertEqual(status_de(rel, "A"), "alinhada")
        self.assertEqual(status_de(rel, "B"), "divergente")


class TestComparacao(unittest.TestCase):
    def test_alinhada_e_divergente(self):
        rel = comparar([amb("dev", "A=1\nB=1\n"), amb("prod", "A=1\nB=2\n")])
        self.assertEqual(status_de(rel, "A"), "alinhada")
        self.assertEqual(status_de(rel, "B"), "divergente")
        self.assertEqual(rel.resumo["indice_reflexo"], 50.0)

    def test_faltando(self):
        rel = comparar([amb("dev", "A=1\n"), amb("prod", "B=1\n")])
        self.assertEqual(status_de(rel, "A"), "faltando")
        self.assertEqual(status_de(rel, "B"), "faltando")
        reflexo = {r.chave: r for r in rel.reflexos}["A"]
        self.assertEqual(reflexo.por_ambiente["prod"]["estado"], "ausente")
        self.assertIsNone(reflexo.por_ambiente["prod"]["hash"])

    def test_vazia(self):
        rel = comparar([amb("dev", "A=\n"), amb("prod", "A=x\n")])
        self.assertEqual(status_de(rel, "A"), "vazia")

    def test_placeholder(self):
        rel = comparar([amb("dev", "A=changeme\n"), amb("prod", "A=real\n")])
        self.assertEqual(status_de(rel, "A"), "placeholder")

    def test_segredo_repetido(self):
        rel = comparar([amb("dev", "API_TOKEN=abc\n"),
                        amb("prod", "API_TOKEN=abc\n")])
        self.assertEqual(status_de(rel, "API_TOKEN"), "segredo_repetido")

    def test_segredo_diferente_e_divergente(self):
        rel = comparar([amb("dev", "API_TOKEN=abc\n"),
                        amb("prod", "API_TOKEN=xyz\n")])
        self.assertEqual(status_de(rel, "API_TOKEN"), "divergente")

    def test_esperada_nao_e_problema(self):
        rel = comparar([amb("dev", "HOST=a\n"), amb("prod", "HOST=b\n")],
                       esperadas=["host"])
        self.assertEqual(status_de(rel, "HOST"), "esperada")
        self.assertFalse(rel.tem_problema)
        self.assertEqual(rel.resumo["indice_reflexo"], 100.0)

    def test_ignorar(self):
        rel = comparar([amb("dev", "A=1\nB=1\n"), amb("prod", "A=2\nB=1\n")],
                       ignorar=["A"])
        self.assertEqual(rel.resumo["total_chaves"], 1)
        self.assertEqual(rel.ignoradas, ["A"])
        self.assertFalse(rel.tem_problema)

    def test_tipos_diferentes(self):
        rel = comparar([amb("dev", "PORTA=3000\n"),
                        amb("prod", "PORTA=trinta\n")])
        reflexo = rel.reflexos[0]
        self.assertTrue(reflexo.tipos_diferentes)
        self.assertEqual(reflexo.por_ambiente["dev"]["tipo"], "inteiro")
        self.assertEqual(reflexo.por_ambiente["prod"]["tipo"], "texto")

    def test_tres_ambientes_um_difere(self):
        rel = comparar([amb("dev", "A=1\n"), amb("staging", "A=1\n"),
                        amb("prod", "A=2\n")])
        self.assertEqual(status_de(rel, "A"), "divergente")

    def test_minimo_dois_ambientes(self):
        with self.assertRaises(ErroEspelho):
            comparar([amb("dev", "A=1\n")])

    def test_nomes_repetidos(self):
        with self.assertRaises(ErroEspelho):
            comparar([amb("dev", "A=1\n"), amb("dev", "A=1\n")])

    def test_sem_chaves_indice_cem(self):
        rel = comparar([amb("dev", ""), amb("prod", "")])
        self.assertEqual(rel.resumo["total_chaves"], 0)
        self.assertEqual(rel.resumo["indice_reflexo"], 100.0)

    def test_sensivel_marcado(self):
        rel = comparar([amb("dev", "DB_PASSWORD=x\nNOME=y\n"),
                        amb("prod", "DB_PASSWORD=z\nNOME=y\n")])
        marcas = {r.chave: r.sensivel for r in rel.reflexos}
        self.assertTrue(marcas["DB_PASSWORD"])
        self.assertFalse(marcas["NOME"])


class TestClassificadores(unittest.TestCase):
    def test_sensivel(self):
        for chave in ("SESSION_SECRET", "API_KEY", "DB_PASSWORD",
                      "AUTH_TOKEN", "PRIVATE_KEY", "SENTRY_DSN"):
            self.assertTrue(eh_sensivel(chave), chave)
        for chave in ("APP_NAME", "PORT", "LOG_LEVEL"):
            self.assertFalse(eh_sensivel(chave), chave)

    def test_placeholder(self):
        for valor in ("changeme", "TODO", "<sua-chave>", "xxxx",
                      "your-api-key", "UA-XXXX"):
            self.assertTrue(eh_placeholder(valor), valor)
        for valor in ("espelho-app", "3000", "UA-000999"):
            self.assertFalse(eh_placeholder(valor), valor)

    def test_tipos(self):
        self.assertEqual(tipo_de(""), "vazio")
        self.assertEqual(tipo_de("true"), "booleano")
        self.assertEqual(tipo_de("3000"), "inteiro")
        self.assertEqual(tipo_de("1.5"), "decimal")
        self.assertEqual(tipo_de("https://exemplo.com"), "url")
        self.assertEqual(tipo_de("info"), "texto")


class TestArquivos(unittest.TestCase):
    def test_nome_do_arquivo(self):
        casos = {".env": "dev", ".env.staging": "staging",
                 ".env.production": "prod", "dev.env": "dev",
                 "prod.env": "prod", "config-staging.env": "staging",
                 "homolog.env": "homolog"}
        for arquivo, nome in casos.items():
            self.assertEqual(nome_do_arquivo(Path(arquivo)), nome, arquivo)

    def test_ler_arquivo_inexistente(self):
        with self.assertRaises(ErroEspelho):
            ler_arquivo(Path("/nao/existe.env"), "dev")

    def test_descobrir_na_pasta(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / ".env").write_text("A=1\n")
            (pasta / ".env.staging").write_text("A=1\n")
            (pasta / ".env.production").write_text("A=2\n")
            (pasta / ".env.example").write_text("A=\n")
            (pasta / "README.md").write_text("oi\n")
            achados = descobrir_na_pasta(pasta)
            self.assertEqual(len(achados), 3)

    def test_descobrir_poucos(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".env").write_text("A=1\n")
            with self.assertRaises(ErroEspelho):
                descobrir_na_pasta(Path(tmp))


class TestCLI(unittest.TestCase):
    def test_demo_e_help(self):
        self.assertEqual(cli.main(["demo"]), 0)
        self.assertEqual(cli.main(["demo", "--json"]), 0)
        self.assertEqual(cli.main(["help"]), 0)
        self.assertEqual(cli.main(["--version"]), 0)
        self.assertEqual(cli.main([]), 0)

    def test_comando_desconhecido(self):
        self.assertEqual(cli.main(["voar"]), 2)

    def test_scan_exemplo_divergente_sai_1(self):
        codigo = cli.main(["scan", str(RAIZ / "exemplo" / "dev.env"),
                           str(RAIZ / "exemplo" / "staging.env"),
                           str(RAIZ / "exemplo" / "prod.env")])
        self.assertEqual(codigo, 1)

    def test_scan_sem_falhar_sai_0(self):
        codigo = cli.main(["scan", "--sem-falhar", "--json",
                           str(RAIZ / "exemplo" / "dev.env"),
                           str(RAIZ / "exemplo" / "prod.env")])
        self.assertEqual(codigo, 0)

    def test_scan_alinhado_sai_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "dev.env"
            b = Path(tmp) / "prod.env"
            a.write_text("A=1\n")
            b.write_text("A=1\n")
            self.assertEqual(cli.main(["scan", str(a), str(b)]), 0)

    def test_scan_nome_explicito_e_esperado(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "um.txt"
            b = Path(tmp) / "dois.txt"
            a.write_text("HOST=a\n")
            b.write_text("HOST=b\n")
            codigo = cli.main(["scan", f"dev={a}", f"prod={b}",
                               "--esperado", "HOST"])
            self.assertEqual(codigo, 0)

    def test_scan_pasta(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".env").write_text("A=1\n")
            (Path(tmp) / ".env.production").write_text("A=1\n")
            self.assertEqual(cli.main(["scan", tmp]), 0)

    def test_scan_sem_alvos(self):
        self.assertEqual(cli.main(["scan"]), 2)

    def test_scan_opcao_desconhecida(self):
        self.assertEqual(cli.main(["scan", "--voar", "a", "b"]), 2)

    def test_grafico_bate_byte_a_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "grafico.svg"
            self.assertEqual(cli.main(["grafico", str(destino)]), 0)
            self.assertEqual(destino.read_bytes(),
                             (RAIZ / "assets" / "grafico.svg").read_bytes())


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer((HOST, 0), Manipulador)
        cls.porta = cls.servidor.server_address[1]
        cls.fio = threading.Thread(target=cls.servidor.serve_forever,
                                   daemon=True)
        cls.fio.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def _pedir(self, rota, metodo="GET", corpo=None):
        dados = None
        cabecalhos = {}
        if corpo is not None:
            dados = corpo if isinstance(corpo, bytes) else \
                json.dumps(corpo).encode("utf-8")
            cabecalhos["Content-Type"] = "application/json"
        req = urllib.request.Request(
            f"http://{HOST}:{self.porta}{rota}", data=dados,
            headers=cabecalhos, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as erro:
            return erro.code, erro.read().decode("utf-8")

    def test_host_eh_local(self):
        self.assertEqual(HOST, "127.0.0.1")

    def test_pagina(self):
        status, corpo = self._pedir("/")
        self.assertEqual(status, 200)
        self.assertIn("sala de espelhos", corpo)
        self.assertIn("cfg-dev", corpo)
        self.assertNotIn("http://cdn", corpo)
        self.assertNotIn("https://cdn", corpo)

    def test_saude(self):
        status, corpo = self._pedir("/api/saude")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(corpo)["ok"])

    def test_exemplo(self):
        status, corpo = self._pedir("/api/exemplo")
        self.assertEqual(status, 200)
        dados = json.loads(corpo)
        self.assertEqual(dados["resumo"]["total_chaves"], 16)
        self.assertNotIn("segredo-sintetico-repetido", corpo)

    def test_grafico(self):
        status, corpo = self._pedir("/api/grafico.svg")
        self.assertEqual(status, 200)
        self.assertIn("<svg", corpo)

    def test_comparar_ok_sem_valores(self):
        status, corpo = self._pedir("/api/comparar", "POST", {
            "ambientes": {"dev": "A=valor-secreto-1\nB=1\n",
                          "prod": "A=valor-secreto-2\nB=1\n"}})
        self.assertEqual(status, 200)
        self.assertNotIn("valor-secreto", corpo)
        dados = json.loads(corpo)
        self.assertEqual(dados["resumo"]["por_status"]["divergente"], 1)

    def test_comparar_esperadas(self):
        status, corpo = self._pedir("/api/comparar", "POST", {
            "ambientes": {"dev": "HOST=a\n", "prod": "HOST=b\n"},
            "esperadas": ["HOST"]})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(corpo)["resumo"]["problemas"], 0)

    def test_comparar_um_ambiente_400(self):
        status, _ = self._pedir("/api/comparar", "POST",
                                {"ambientes": {"dev": "A=1\n"}})
        self.assertEqual(status, 400)

    def test_comparar_sem_ambientes_400(self):
        status, _ = self._pedir("/api/comparar", "POST", {"oi": 1})
        self.assertEqual(status, 400)

    def test_comparar_json_quebrado_400(self):
        status, _ = self._pedir("/api/comparar", "POST", b"{quebrado")
        self.assertEqual(status, 400)

    def test_rota_desconhecida_404(self):
        status, _ = self._pedir("/api/nada")
        self.assertEqual(status, 404)
        status, _ = self._pedir("/api/nada", "POST", {})
        self.assertEqual(status, 404)

    def test_metodo_errado_405(self):
        status, _ = self._pedir("/api/comparar")          # GET no POST
        self.assertEqual(status, 405)
        status, _ = self._pedir("/api/saude", "POST", {})  # POST no GET
        self.assertEqual(status, 405)
        status, _ = self._pedir("/", "PUT", {})
        self.assertEqual(status, 405)
        status, _ = self._pedir("/api/exemplo", "DELETE")
        self.assertEqual(status, 405)


class TestAssets(unittest.TestCase):
    def test_grafico_no_repositorio(self):
        svg = (RAIZ / "assets" / "grafico.svg").read_text(encoding="utf-8")
        self.assertEqual(svg, grafico_svg(exemplo()))
        self.assertIn("31,2%", svg)

    def test_logo_existe(self):
        logo = (RAIZ / "assets" / "logo.svg").read_text(encoding="utf-8")
        self.assertIn("<svg", logo)
        self.assertIn("457", logo)

    def test_print_e_gif_820x460(self):
        # dimensões lidas do cabeçalho, sem depender de PIL no CI
        import struct
        png = (RAIZ / "assets" / "print.png").read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", png[16:24]), (820, 460))
        gif = (RAIZ / "assets" / "demo.gif").read_bytes()
        self.assertIn(gif[:6], (b"GIF87a", b"GIF89a"))
        self.assertEqual(struct.unpack("<HH", gif[6:10]), (820, 460))

    def test_readme_gif_no_topo(self):
        linhas = (RAIZ / "README.md").read_text(encoding="utf-8").splitlines()
        primeiras = "\n".join(linhas[:6])
        self.assertIn("assets/demo.gif", primeiras)


if __name__ == "__main__":
    unittest.main()
