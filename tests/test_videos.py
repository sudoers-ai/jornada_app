"""Os videos do roteiro e a dica de apoio: o videos.json (jornada/videos.py), a rota /api/videos e o arquivo do app.

Tudo com dados inventados: nenhum teste vai a internet.
"""
import http.client
import json
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path

from jornada import caminhos, servidor, videos

YML = """\
# comentario
canal: "@Canal"
catalogo: cat/canal.tsv
catalogo_medium: cat/medium.tsv
etapas:
  02_a_consulta:
    - LONGO000001
    - CURTO000001
chamados:
  j1:
    - CURTO000002
artigos_etapas:
  02_a_consulta:
    - 0123456789ab
  03_so_artigo:
    - 0123456789ab
artigos_chamados:
  j1:
    - 0123456789ab
apoio:
  Tema:
    - CURTO000002
"""
CANAL = ("LONGO000001\tAula longa: o relacional por dentro\tvideos\n"
         "CURTO000001\tÍndices em 30 segundos\tshorts\n"
         "CURTO000002\tPor que o JOIN duplica linhas?\tShorts\n")
MEDIUM = ("data\tuso\ttitulo\turl\n"
          "2024-01-02\tcurso\tIndexes, explained\thttps://medium.com/@alguem/indexes-explained-0123456789ab\n")


class Curso(unittest.TestCase):
    def test_titulos_do_catalogo_e_o_short_primeiro(self):
        c = videos.curso(YML, CANAL, MEDIUM)
        etapa = c["etapas"]["02_a_consulta"]
        self.assertEqual([(v["id"], v["titulo"], v["curto"]) for v in etapa["videos"]],
                         [("CURTO000001", "Índices em 30 segundos", True), ("LONGO000001", "Aula longa: o relacional por dentro", False)])
        self.assertEqual(etapa["artigos"], [{"id": "0123456789ab", "titulo": "Indexes, explained",
                                             "url": "https://medium.com/@alguem/indexes-explained-0123456789ab"}])
        self.assertEqual(c["chamados"]["j1"]["videos"], [{"id": "CURTO000002", "titulo": "Por que o JOIN duplica linhas?", "curto": True}])
        self.assertEqual(list(c["etapas"]["03_so_artigo"]), ["artigos"])   # etapa so com artigo tambem entra
        self.assertNotIn("apoio", json.dumps(c))   # so etapas e chamados

    def test_nunca_inventa_titulo(self):
        with self.assertRaisesRegex(ValueError, "FALTA0000001"):
            videos.curso(YML.replace("CURTO000002", "FALTA0000001"), CANAL, MEDIUM)
        with self.assertRaisesRegex(ValueError, "ffffffffffff"):
            videos.curso(YML.replace("0123456789ab", "ffffffffffff"), CANAL, MEDIUM)

    def test_yaml_recusa_o_que_nao_entende(self):
        with self.assertRaises(ValueError):
            videos.ler_yaml("etapas:\n  - a\n  b: c\n")


class Gerar(unittest.TestCase):
    def test_de_pastas_locais_e_curso_sem_videos(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            (raiz / "liga_a" / "cat").mkdir(parents=True)
            (raiz / "liga_a" / "videos.yml").write_text(YML, encoding="utf-8")
            (raiz / "liga_a" / "cat" / "canal.tsv").write_text(CANAL, encoding="utf-8")
            (raiz / "liga_a" / "cat" / "medium.tsv").write_text(MEDIUM, encoding="utf-8")
            (raiz / "liga_b").mkdir()   # sem videos.yml: fica de fora
            (raiz / "liga_d").mkdir()   # videos.yml so com apoio (sem etapa nem chamado): entra vazio
            (raiz / "liga_d" / "videos.yml").write_text("canal: \"@Canal\"\napoio:\n  Tema:\n    - CURTO000002\n", encoding="utf-8")
            cat = {"disciplinas": [{"id": "liga_a", "repo": "x"}, {"id": "liga_b", "repo": "x"}, {"id": "liga_c"}, {"id": "liga_d", "repo": "x"}]}
            d = videos.gerar(cat, lambda disc: videos._de_pasta(raiz / disc["id"]), "ramo/teste")
        self.assertEqual((d["versao"], d["ramo"], d["canal"], list(d["cursos"])), (1, "ramo/teste", "@Canal", ["liga_a", "liga_d"]))
        self.assertEqual(d["cursos"]["liga_d"], {})
        self.assertTrue(videos.texto(d).endswith("}\n"))


class ArquivoDoApp(unittest.TestCase):
    """O videos.json que vai no repositorio: o app e o site leem este mesmo arquivo."""

    def test_formato(self):
        d = json.loads(caminhos.RAIZ_APP.joinpath("videos.json").read_text(encoding="utf-8"))
        self.assertEqual(d["versao"], 1)
        ids = {x["id"] for x in json.loads(caminhos.CATALOGO.read_text(encoding="utf-8"))["disciplinas"]}
        self.assertTrue(d["cursos"])
        for curso, c in d["cursos"].items():
            self.assertIn(curso, ids)
            for grupo, itens in c.items():
                self.assertIn(grupo, ("etapas", "chamados"))
                for chave, g in itens.items():
                    if grupo == "chamados":
                        self.assertRegex(chave, r"^[jps][123]$")
                    for v in g.get("videos", []):
                        self.assertRegex(v["id"], r"^[\w-]{6,20}$")
                        self.assertTrue(v["titulo"].strip())
                        self.assertIsInstance(v["curto"], bool)
                    for a in g.get("artigos", []):
                        self.assertRegex(a["url"], r"^https://([\w-]+\.)*medium\.com/")
                        self.assertTrue(a["titulo"].strip())

    def test_sem_arquivo_o_app_abre_sem_videos(self):
        antigo = os.environ.get("JORNADA_VIDEOS")
        os.environ["JORNADA_VIDEOS"] = "/nao/existe/videos.json"
        try:
            self.assertEqual(videos.carregar()["cursos"], {})
        finally:
            if antigo is None:
                os.environ.pop("JORNADA_VIDEOS", None)
            else:
                os.environ["JORNADA_VIDEOS"] = antigo


class Rota(unittest.TestCase):
    def test_api_videos(self):
        with tempfile.TemporaryDirectory() as t:
            arq = Path(t) / "videos.json"
            arq.write_text(json.dumps({"versao": 1, "ramo": "r", "canal": "c", "cursos": {"liga_a": {"etapas": {"1": {"videos": []}}}}}), encoding="utf-8")
            velho = {k: os.environ.get(k) for k in ("JORNADA_VIDEOS", "JORNADA_HOME", "JORNADA_CONFIG")}
            os.environ.update(JORNADA_VIDEOS=str(arq), JORNADA_HOME=str(Path(t) / "casa"), JORNADA_CONFIG=str(Path(t) / "cfg"))
            srv = servidor.criar(0)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
            try:
                c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
                c.request("GET", "/api/videos", None, {"Cookie": "%s=%s" % (servidor.COOKIE, srv.token)})
                r = c.getresponse()
                corpo = json.loads(r.read())
                semcookie = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
                semcookie.request("GET", "/api/videos")
                recusado = semcookie.getresponse().status
                c.close()
                semcookie.close()
            finally:
                srv.shutdown()
                srv.server_close()
                srv.central.fechar_todas()
                for k, v in velho.items():
                    os.environ.pop(k, None)
                    if v is not None:
                        os.environ[k] = v
        self.assertEqual((r.status, list(corpo["cursos"])), (200, ["liga_a"]))
        self.assertIn(recusado, (401, 403))


class PoliticaDaPagina(unittest.TestCase):
    def test_so_o_youtube_sem_cookies_e_permitido_em_quadro(self):
        m = re.search(r"frame-src ([^;]+);", servidor.CSP_PAGINA)
        self.assertIn("https://www.youtube-nocookie.com", m.group(1).split())
        self.assertNotIn("*", m.group(1))


if __name__ == "__main__":
    unittest.main()
