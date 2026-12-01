import http.client
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jornada import caminhos, disciplinas, servidor

MAKEFILE = """\
.PHONY: subir limpar
export UID := $(shell id -u)
# ---------------------------------------------------------------- ambiente
subir:       ## sobe tudo
\tdocker compose up -d
consertar:   ## recria (NAO apaga os dados)
\techo ok
limpar:      ## para tudo e APAGA o banco
\techo ok
interno:
\techo $(x)
# --- provas
eco:         ## mostra o valor (make eco t=abc)
\t@test -n "$(t)" || (echo "uso: make eco t=abc" && exit 1)
\t@echo "valor=$(t)"
"""


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        raiz = Path(self._tmp.name).resolve()
        for nome, sub in (("JORNADA_HOME", "casa"), ("JORNADA_CONFIG", "cfg")):
            antigo = os.environ.get(nome)
            os.environ[nome] = str(raiz / sub)
            self.addCleanup(self._restaurar, nome, antigo)
        self.d = raiz / "casa" / "jornada_dados_sql"
        (self.d / "aulas").mkdir(parents=True)
        (self.d / "README.md").write_text("# Olá\n", encoding="utf-8")
        (self.d / "Makefile").write_text(MAKEFILE, encoding="utf-8")
        (raiz / "segredo.txt").write_text("nao", encoding="utf-8")
        (self.d / "atalho.txt").symlink_to(raiz / "segredo.txt")

    @staticmethod
    def _restaurar(nome, antigo):
        os.environ.pop(nome, None)
        if antigo is not None:
            os.environ[nome] = antigo


class Conteudo(Base):
    def test_catalogo_valido(self):
        self.assertTrue(disciplinas.carregar_catalogo()["disciplinas"])

    def test_nao_sai_da_disciplina(self):
        for c in ("../../segredo.txt", "aulas/../../../segredo.txt", "atalho.txt"):
            with self.assertRaises(PermissionError, msg=c):
                disciplinas.ler_doc("jornada_dados_sql", c)

    def test_id_malicioso(self):
        for i in ("..", "../x", "a/b", ""):
            with self.assertRaises(KeyError, msg=i):
                disciplinas.pasta_da(i)

    def test_makefile(self):
        alvos = {a["nome"]: a for a in disciplinas._ler_makefile(MAKEFILE)}
        self.assertEqual(set(alvos), {"subir", "consertar", "limpar", "eco"})
        self.assertEqual(alvos["subir"]["grupo"], "ambiente")
        self.assertTrue(alvos["limpar"]["perigoso"])
        self.assertFalse(alvos["consertar"]["perigoso"])
        self.assertEqual(alvos["eco"]["parametros"], [{"nome": "t", "obrigatorio": True}])
        self.assertEqual(alvos["limpar"]["parametros"], [])


class Http(Base):
    def setUp(self):
        super().setUp()
        self.srv = servidor.criar(0)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(self.srv.central.fechar_todas)
        self.porta = self.srv.server_address[1]

    def pedir(self, metodo, caminho, corpo=None, cookie=True, **cab):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=10)
        if cookie:
            cab["Cookie"] = "%s=%s" % (servidor.COOKIE, self.srv.token)
        c.request(metodo, caminho, json.dumps(corpo) if corpo is not None else None, cab)
        r = c.getresponse()
        bruto = r.read()
        c.close()
        try:
            return r.status, json.loads(bruto)
        except ValueError:
            return r.status, bruto

    def rodar(self, **pedido):
        st, s = self.pedir("POST", "/api/sessoes", dict(tipo="comando", disciplina="jornada_dados_sql", **pedido))
        if st != 201:
            return st, s
        for _ in range(100):
            sessao = self.srv.central._sessoes[s["id"]]
            if not sessao.viva:
                return sessao.codigo, sessao.historico.decode()
            time.sleep(0.05)
        self.fail("o comando nao terminou")

    def test_exige_token_host_e_origem(self):
        self.assertEqual(self.pedir("GET", "/api/inicio", cookie=False)[0], 401)
        self.assertEqual(self.pedir("GET", "/", cookie=False)[0], 401)
        self.assertEqual(self.pedir("GET", "/?t=errado", cookie=False)[0], 403)
        self.assertEqual(self.pedir("GET", "/api/inicio", Host="evil.example")[0], 403)
        self.assertEqual(self.pedir("POST", "/api/sessoes", {"tipo": "shell"}, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.pedir("GET", "/api/inicio")[0], 200)

    def test_token_privado(self):
        self.assertEqual((caminhos.config() / "token").stat().st_mode & 0o077, 0)

    def test_comando_com_parametro_nao_passa_por_shell(self):
        codigo, saida = self.rodar(alvo="eco", parametros={"t": "abc"})
        self.assertEqual(codigo, 0)
        self.assertIn("valor=abc", saida)
        self.assertEqual(self.rodar(alvo="eco", parametros={})[0], 400)
        self.assertEqual(self.rodar(alvo="eco", parametros={"SHELL": "x"})[0], 400)
        self.assertEqual(self.rodar(alvo="interno")[0], 404)

    def test_progresso(self):
        st, p = self.pedir("PUT", "/api/progresso/jornada_dados_sql", {"concluida": {"caminho": "README.md", "valor": True}})
        self.assertEqual((st, p["concluidas"]), (200, ["README.md"]))
        _, p = self.pedir("PUT", "/api/progresso/jornada_dados_sql", {"concluida": {"caminho": "README.md", "valor": False}})
        self.assertEqual(p["concluidas"], [])

    def test_nao_instala_o_que_nao_esta_publicado(self):
        self.assertEqual(self.pedir("POST", "/api/sessoes", {"tipo": "instalar", "disciplina": "jornada_dados_ml"})[0], 409)


if __name__ == "__main__":
    unittest.main()
