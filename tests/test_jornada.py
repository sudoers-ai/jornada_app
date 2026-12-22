import http.client
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jornada import caminhos, disciplinas, noar, servidor, trabalho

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

    def test_mapa_em_breve(self):
        # os cartoes "em breve" do Mapa vivem num arquivo a parte, nunca no catalogo.json (de que o Cogno depende)
        cat = disciplinas.carregar_catalogo()
        self.assertNotIn("mapa_em_breve", cat)
        dados = json.loads((caminhos.WEB / "mapa_em_breve.json").read_text(encoding="utf-8"))
        # os 23 cursos da Fase 3 foram liberados no catalogo: nao sobrou nenhum "em breve" no Mapa
        self.assertEqual(dados["cartoes"], [])
        # os nomes de jornada do catalogo nao se repetem
        nomes = [d["jornada"]["nome"].lower() for d in cat["disciplinas"] if (d.get("jornada") or {}).get("nome")]
        self.assertEqual(len(set(nomes)), len(nomes))

    def test_nomes_de_jornada_do_capitulo_0(self):
        # o capitulo 0 do Mapa (os gratuitos, a trilha Fundamentos) mostra um nome de jornada em cada cartao
        cat = disciplinas.carregar_catalogo()
        disc = {d["id"]: d for d in cat["disciplinas"]}
        esperado = {
            "jornada_primeiros_passos": "A tela preta que dá medo",
            "jornada_sql_do_zero": "A contagem que levava a manhã inteira",
            "jornada_python_do_zero": "A planilha que se copia toda sexta",
            "jornada_linux_do_zero": "O servidor que só obedece por escrito",
        }
        fund = next(t for t in cat["trilhas"] if t["id"] == "fundamentos")
        self.assertEqual(set(fund["disciplinas"]), set(esperado))     # os 4 gratuitos sao o capitulo 0
        for cid, nome in esperado.items():
            self.assertEqual(disc[cid]["jornada"]["nome"], nome, cid)
        # os nomes do capitulo 0 nao repetem os outros nomes de jornada ja existentes
        outros = [d["jornada"]["nome"] for d in cat["disciplinas"]
                  if d.get("jornada", {}).get("nome") and d["id"] not in esperado]
        self.assertFalse(set(esperado.values()) & set(outros))

    def test_perfis_ampliados_preservam_insignia(self):
        # Data Scientist com todas as 15 DS, Governança no Data Engineer, jornada_dados no Analytics Engineer.
        # Os 23 da Fase 3 foram liberados no catalogo como os 15 de hoje: toda disciplina de cada perfil existe
        # de verdade, entao o Mestre (que conclui tudo) ganha a insígnia e o aluno pode fechar o perfil pelo Cogno;
        # somar disciplinas não derruba insígnia de ninguém (regra do Linux: ninguém tinha a insígnia ainda).
        cat = disciplinas.carregar_catalogo()
        trilhas = {t["id"]: t for t in cat["trilhas"]}
        todas = {d["id"] for d in cat["disciplinas"]} | {e["id"] for e in cat.get("em_breve", [])}
        jornadas = {t["insignia"]: t["disciplinas"] for t in cat["trilhas"] if t.get("insignia")}
        esperado = {
            "data_scientist": {"jornada_dados_ds_deep_learning", "jornada_dados_ds_series_temporais", "jornada_dados_ds_ia_analytics", "jornada_dados_mlops", "jornada_dados_ds_storytelling"},
            "data_engineer": {"jornada_dados_governanca"},
            "analytics_engineer": {"jornada_dados"},
        }
        for pid, novos in esperado.items():
            ids = trilhas[pid]["disciplinas"]
            self.assertLessEqual(novos, set(ids), pid)              # a ampliação entrou
            self.assertTrue(all(x in todas for x in jornadas[pid]), pid)  # toda disciplina do perfil existe no catálogo
        self.assertEqual(len(trilhas["data_scientist"]["disciplinas"]), 15)

    def test_linux_em_breve_nao_tira_insignia_de_fundamentos(self):
        # o Linux do zero entra na trilha Fundamentos (repositório publicado: disciplina de verdade no catálogo)
        cat = disciplinas.carregar_catalogo()
        fund = next(t for t in cat["trilhas"] if t["id"] == "fundamentos")
        self.assertIn("jornada_linux_do_zero", fund["disciplinas"])
        self.assertIn("jornada_linux_do_zero", {d["id"] for d in cat["disciplinas"]})  # entrega no catálogo
        # Fundamentos não tem badge: nenhuma insígnia de jornada depende dos seus cursos, nem do Linux
        self.assertNotIn("insignia", fund)
        jornadas = {t["insignia"]: t["disciplinas"] for t in cat["trilhas"] if t.get("insignia")}
        self.assertNotIn("fundamentos", jornadas)
        self.assertFalse(any("jornada_linux_do_zero" in ids for ids in jornadas.values()))
        # os dois casos: com ou sem o Linux concluído, as mesmas insígnias de jornada são ganhas (o Linux não derruba nenhuma)
        tudo = {d for ids in jornadas.values() for d in ids}
        ganhou = lambda conc: {i["id"] for i in trabalho.insignias([], [], None, jornadas, conc) if i["ganhou"]}
        self.assertEqual(ganhou(set(tudo)), ganhou(set(tudo) | {"jornada_linux_do_zero"}))
        self.assertTrue(ganhou(set(tudo)))                      # quem concluiu as jornadas tem os badges
        self.assertEqual(ganhou(set()), ganhou({"jornada_linux_do_zero"}))  # quem não concluiu nada também não muda

    def test_modelagem_ds_em_data_scientist(self):
        cat = disciplinas.carregar_catalogo()
        trilhas = {t["id"]: t["disciplinas"] for t in cat["trilhas"]}
        # modelagem_ds serve a quem analisa e a quem modela: Data Analyst, Analytics Engineer e Data Scientist
        for tid in ("data_analyst", "analytics_engineer", "data_scientist"):
            self.assertIn("jornada_dados_modelagem_ds", trilhas[tid])
        # na Data Scientist, logo depois de ds_eda (a ordem nao muda a insignia; e so a leitura do aluno)
        ds = trilhas["data_scientist"]
        self.assertEqual(ds.index("jornada_dados_modelagem_ds"), ds.index("jornada_dados_ds_eda") + 1)

    def test_insignia_de_trilha_independe_da_ordem(self):
        # trabalho.insignias confere a trilha com all(d in concluidas): a ordem da lista nao importa
        ids = ["jornada_dados_ds_fundamentos", "jornada_dados_modelagem_ds", "jornada_dados_ml"]
        concl = set(ids)
        a = trabalho.insignias([], [], None, {"data_scientist": ids}, concl)
        b = trabalho.insignias([], [], None, {"data_scientist": list(reversed(ids))}, concl)
        self.assertEqual(a, b)
        self.assertTrue(any(i["id"] == "data_scientist" and i["ganhou"] for i in a))

    def test_integracao_aponta_para_disciplina_do_catalogo(self):
        cat = disciplinas.carregar_catalogo()
        ids = {d["id"] for d in cat["disciplinas"]}
        com = {d["id"]: d["integracao"] for d in cat["disciplinas"] if d.get("integracao")}
        self.assertEqual(com["jornada_dados_nosql"]["com"], "jornada_dados")
        for i in com.values():
            self.assertIn(i["com"], ids)

    def test_nao_sai_da_disciplina(self):
        for c in ("../../segredo.txt", "aulas/../../../segredo.txt", "atalho.txt"):
            with self.assertRaises(PermissionError, msg=c):
                disciplinas.ler_doc("jornada_dados_sql", c)

    def test_id_malicioso(self):
        for i in ("..", "../x", "a/b", ""):
            with self.assertRaises(KeyError, msg=i):
                disciplinas.pasta_da(i)

    def test_makefile_vale_mais_que_o_catalogo(self):
        d = {"id": "jornada_dados_sql", "comandos": [{"nome": "subir", "descricao": "x", "comando": "y"}, {"nome": "novo", "descricao": "x", "comando": "y"}]}
        nomes = [a["nome"] for a in disciplinas.comandos(d)["alvos"]]
        self.assertEqual((nomes.count("subir"), nomes.count("novo")), (1, 1))

    def test_makefile(self):
        alvos = {a["nome"]: a for a in disciplinas._ler_makefile(MAKEFILE)}
        self.assertEqual(set(alvos), {"subir", "consertar", "limpar", "eco"})
        self.assertEqual(alvos["subir"]["grupo"], "ambiente")
        self.assertTrue(alvos["limpar"]["perigoso"])
        self.assertFalse(alvos["consertar"]["perigoso"])
        self.assertEqual(alvos["eco"]["parametros"], [{"nome": "t", "obrigatorio": True}])
        self.assertEqual(alvos["limpar"]["parametros"], [])

    def test_manutencao_nao_vira_botao(self):
        texto = MAKEFILE + "testar-trilha: ## (manutencao) executa a trilha e APAGA o schema\n\techo x\n" \
            "# ---------------------------------------------------------- manutencao\n" \
            "notebooks: ## gera os notebooks de novo\n\techo y\n"
        nomes = {a["nome"] for a in disciplinas._ler_makefile(texto)}
        self.assertEqual(nomes, {"subir", "consertar", "limpar", "eco"})

    def test_json_estragado_vira_copia(self):
        from jornada import estado, trabalho
        caminhos.config().mkdir(parents=True, exist_ok=True)
        for arq, ler in ((caminhos.config() / "trabalho.json", trabalho._ler), (caminhos.config() / "estado.json", estado.ler)):
            arq.write_text('{"disciplinas": {"x": ', encoding="utf-8")
            self.assertEqual(ler()["disciplinas"], {})
            self.assertFalse(arq.exists())
            copia = list(caminhos.config().glob(arq.stem + ".estragado-*" + arq.suffix))
            self.assertEqual(len(copia), 1)
            self.assertIn('"x"', copia[0].read_text(encoding="utf-8"))

    def test_artigos_do_medium(self):
        cat = disciplinas.carregar_catalogo()
        itens = [a for g in cat["artigos"]["grupos"] for a in g["itens"]]
        self.assertGreaterEqual(len(itens), 4)
        self.assertEqual(len({a["url"] for a in itens}), len(itens), "artigo repetido")
        for a in itens:
            self.assertTrue(a["url"].startswith("https://medium.com/"), a["url"])

    def test_artigo_com_disciplina_inexistente_nao_carrega(self):
        with self.assertRaises(ValueError):
            disciplinas._validar_artigos({"grupos": [{"titulo": "x", "itens": [
                {"titulo": "y", "url": "https://medium.com/z", "disciplinas": ["nao_existe"]}]}]}, {"jornada_dados"})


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

    def test_porta_ocupada_e_jornada_ja_aberta(self):
        # rodar `jornada` de novo: acha a que ja esta aberta, em vez de quebrar ou subir outra
        self.assertEqual(servidor.ja_aberta(self.porta, 1), self.porta)
        outro = servidor.criar(self.porta, tentativas=3)
        self.addCleanup(outro.server_close)
        self.assertNotEqual(outro.server_address[1], self.porta)
        import socket
        livre = socket.socket()
        livre.bind(("127.0.0.1", 0))
        self.assertIsNone(servidor.ja_aberta(livre.getsockname()[1], 1))
        livre.close()

    def test_exige_token_host_e_origem(self):
        self.assertEqual(self.pedir("GET", "/api/inicio", cookie=False)[0], 401)
        self.assertEqual(self.pedir("GET", "/", cookie=False)[0], 401)
        self.assertEqual(self.pedir("GET", "/?t=errado", cookie=False)[0], 403)
        self.assertEqual(self.pedir("GET", "/api/inicio", Host="evil.example")[0], 403)
        self.assertEqual(self.pedir("POST", "/api/sessoes", {"tipo": "shell"}, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.pedir("GET", "/api/inicio")[0], 200)

    def test_token_privado(self):
        self.assertEqual((caminhos.config() / "token").stat().st_mode & 0o077, 0)

    def test_token_novo_a_cada_inicio(self):
        self.assertEqual(servidor.ler_token(), self.srv.token)
        outro = servidor.criar(0)
        self.addCleanup(outro.server_close)
        self.assertNotEqual(outro.token, self.srv.token)
        self.assertEqual(servidor.ler_token(), outro.token)
        self.assertEqual((caminhos.config() / "token").stat().st_mode & 0o077, 0)

    def test_convite_vale_uma_vez(self):
        c = self.srv.convite()
        conn = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=10)
        conn.request("GET", "/?c=" + c)
        r = conn.getresponse()
        r.read()
        self.assertEqual(r.status, 302)
        self.assertIn("%s=%s" % (servidor.COOKIE, self.srv.token), r.getheader("Set-Cookie"))
        conn.close()
        self.assertEqual(self.pedir("GET", "/?c=" + c, cookie=False)[0], 403)  # ja usado
        velho = self.srv.convite()
        self.srv._convites[velho] = 0  # venceu
        self.assertEqual(self.pedir("GET", "/?c=" + velho, cookie=False)[0], 403)
        self.assertEqual(self.pedir("GET", "/?c=inventado", cookie=False)[0], 403)

    def test_convite_para_quem_roda_jornada_de_novo(self):
        c = servidor.pedir_convite(self.porta, servidor.ler_token())
        self.assertTrue(self.srv.usar_convite(c))
        self.assertIsNone(servidor.pedir_convite(self.porta, "x" * 43))
        self.assertEqual(self.pedir("POST", "/api/convite", cookie=False)[0], 401)

    def test_endereco_no_wsl_usa_jornada_localhost(self):
        from unittest import mock
        with mock.patch.object(servidor.ambiente, "eh_wsl", return_value=True):
            self.assertEqual(servidor.url_de(4747, "x"), "http://jornada.localhost:4747/?t=x")
        with mock.patch.object(servidor.ambiente, "eh_wsl", return_value=False):
            self.assertEqual(servidor.url_de(4747, "y", "c"), "http://127.0.0.1:4747/?c=y")

    def test_jornada_localhost(self):
        self.assertEqual(self.pedir("GET", "/api/inicio", Host="jornada.localhost:%d" % self.porta)[0], 200)
        self.assertEqual(self.pedir("GET", "/api/inicio", Host="outro.localhost:%d" % self.porta)[0], 403)

    def test_token_fora_do_ascii_nao_quebra(self):
        st, _ = self.pedir("GET", "/api/inicio", cookie=False, Cookie="%s=ção" % servidor.COOKIE)
        self.assertEqual(st, 401)
        self.assertEqual(self.pedir("GET", "/?t=%C3%A7%C3%A3o", cookie=False)[0], 403)
        self.assertEqual(self.pedir("GET", "/?c=%C3%A7", cookie=False)[0], 403)

    def test_limite_de_terminais_e_comando_que_falta(self):
        from unittest import mock
        from jornada import sessoes
        with mock.patch.object(sessoes, "SESSOES_MAX", 0):
            st, r = self.pedir("POST", "/api/sessoes", {"tipo": "shell"})
        self.assertEqual((st, r["erro"]), (409, "Muitos terminais abertos: feche algum antes de abrir outro."))
        # sem git ou make: mensagem clara, em vez de [Errno 2] no terminal
        with self.assertRaisesRegex(sessoes.Recusa, "make não está instalado.*jornada doutor"):
            with mock.patch.object(sessoes.shutil, "which", return_value=None):
                self.srv.central.abrir(["make", "ajuda"], str(caminhos.pasta()), "make", "comando")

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
        disciplinas.buscar(self.srv.catalogo, "jornada_dados_ml")["repo"] = None
        self.assertEqual(self.pedir("POST", "/api/sessoes", {"tipo": "instalar", "disciplina": "jornada_dados_ml"})[0], 409)


class Novidades(Base):
    def git(self, pasta, *args):
        subprocess.run(["git", "-C", str(pasta), "-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"] + list(args),
                       check=True, capture_output=True)

    def test_avisa_o_que_ler_antes_de_atualizar(self):
        origem = caminhos.pasta().parent / "origem"
        origem.mkdir()
        self.git(origem, "init", "-q", "-b", "main")
        (origem / "README.md").write_text("# A\n", encoding="utf-8")
        self.git(origem, "add", "-A")
        self.git(origem, "commit", "-qm", "um")
        clone = caminhos.pasta() / "jornada_dados"
        subprocess.run(["git", "clone", "-q", str(origem), str(clone)], check=True, capture_output=True)
        self.assertEqual(disciplinas.novidades("jornada_dados")["commits"], [])
        (origem / "README.md").write_text("# A\n\n## Já usava? Leia antes\ntexto\n```bash\n# nao e titulo\n```\n### sub\nfim\n## Outra\nfora\n", encoding="utf-8")
        self.git(origem, "commit", "-qam", "dois")
        (clone / "README.md").write_text("# meu\n", encoding="utf-8")
        n = disciplinas.novidades("jornada_dados")
        self.assertEqual((n["commits"], n["conflito"], n["erro"]), (["dois"], ["README.md"], None))
        self.assertEqual([x["titulo"] for x in n["leia"]], ["Já usava? Leia antes"])
        self.assertIn("fim", n["leia"][0]["texto"])
        self.assertNotIn("fora", n["leia"][0]["texto"])


class NoAr(Base):
    CAT = {"disciplinas": [{"id": "jornada_dados_sql", "titulo": "SQL"}, {"id": "jornada_dados", "titulo": "Lake", "ram_gb": 9999}]}

    def setUp(self):
        super().setUp()
        casa = caminhos.pasta()
        self.linhas = [
            "pg\trunning\tUp 2 minutes (healthy)\t127.0.0.1:5434->5432/tcp\t%s\tpostgres" % (casa / "jornada_dados_sql"),
            "mw\tExited (1) 3 seconds ago\tx\t\t/\t",  # linha fora do padrao: estado desconhecido
            "caiu\texited\tExited (1) 3 seconds ago\t\t%s\tapp" % (casa / "jornada_dados_sql"),
            "parou\texited\tExited (137) 3 hours ago\t\t%s\tapp2" % (casa / "jornada_dados_sql"),
            "kafka\trunning\tUp 1 hour\t0.0.0.0:9092->9092/tcp, [::]:9092->9092/tcp\t/outro/lugar/jornada_dados\tkafka",
            "alheio\trunning\tUp 1 hour\t0.0.0.0:3000-3001->3000-3001/tcp\t/x/blog\tweb",
        ]
        antigo = noar._linhas
        noar._linhas = lambda: self.linhas
        noar._cache = (0.0, None)
        self.addCleanup(setattr, noar, "_linhas", antigo)
        self.addCleanup(setattr, noar, "_cache", (0.0, None))

    def test_retrato(self):
        r = noar.agora(self.CAT, novo=True)
        d = {x["id"]: x for x in r["disciplinas"]}
        self.assertEqual((d["jornada_dados_sql"]["no_ar"], d["jornada_dados_sql"]["caidos"]), (1, 1))
        self.assertTrue(d["jornada_dados_sql"]["aqui"])
        self.assertFalse(d["jornada_dados"]["aqui"])
        self.assertEqual(r["outros"], 1)
        self.assertEqual([c["nome"] for c in d["jornada_dados_sql"]["containers"]], ["caiu", "pg"])
        self.assertEqual(noar._ler_linha(self.linhas[5])["portas"][1]["maquina"], 3001)

    def test_avisa_da_outra_e_da_memoria(self):
        a = noar.avisos(self.CAT, self.CAT["disciplinas"][0])
        self.assertEqual([x["id"] for x in a["outras"]], ["jornada_dados"])
        self.linhas[:] = self.linhas[:1]
        self.assertIsNone(noar.avisos(self.CAT, self.CAT["disciplinas"][0]))
        a = noar.avisos(self.CAT, self.CAT["disciplinas"][1])
        self.assertEqual([x["id"] for x in a["outras"]], ["jornada_dados_sql"])

    def test_avisa_de_quem_ainda_esta_subindo(self):
        self.linhas[:] = []
        a = noar.avisos(self.CAT, self.CAT["disciplinas"][0], ["jornada_dados"])
        self.assertTrue(a["outras"][0]["subindo"])

    def test_docker_desligado(self):
        noar._linhas = lambda: None
        self.assertFalse(noar.agora(self.CAT, novo=True)["docker"])
        self.assertIsNone(noar.avisos(self.CAT, self.CAT["disciplinas"][0]))

    def test_parar_so_os_ligados(self):
        self.assertEqual(noar.nomes_no_ar(self.CAT, "jornada_dados_sql"), ["pg"])

    def test_reconhece_o_que_sobe(self):
        for r in ("\t$(DC) up -d --build", "\t@docker compose --profile x up -d", "\tcd a && $(DC) up", '$DC --profile "${P[$A]}" up -d'):
            self.assertTrue(disciplinas.sobe_containers(r), r)
        for r in ('\t@echo "docker compose up -d"', '  dica "  docker compose up -d"', "\t$(DC) ps", "# docker compose up", "\t$(DC) logs -f $(s)"):
            self.assertFalse(disciplinas.sobe_containers(r), r)

    def test_reconhece_o_que_e_terminal(self):
        for r in ("\t@docker exec -it ml_postgres psql -U sudoers", "\t@docker exec -it -e X=1 $(CONTAINER) psql",
                  "\tdocker run --rm -ti imagem bash", "\t$(DC) exec --tty jupyter bash"):
            self.assertTrue(disciplinas.interativo(r), r)
        for r in ("\t@docker exec -i pg psql < $(f)", "\tdocker build -t antifraude:v1 .", "\t$(DC) exec -T jupyter python x.py",
                  "\t$(DC) run --rm seeder python seed.py", '\t@echo "docker exec -it pg psql"', "\tmake conferir"):
            self.assertFalse(disciplinas.interativo(r), r)


class TextosParaQualquerPessoa(unittest.TestCase):
    """A Jornada serve a qualquer pessoa, com ou sem MBA e com ou sem Docker."""

    def setUp(self):
        self.app_js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")

    def test_tutorial_nao_diz_que_toda_disciplina_usa_docker(self):
        self.assertIn("roda na sua máquina; a maioria usa Docker.", self.app_js)
        self.assertNotIn("roda na sua máquina, com Docker", self.app_js)

    def test_sem_disciplina_do_seu_modulo(self):
        self.assertNotIn("disciplina do seu módulo", self.app_js)
        for novo in ("Na lista abaixo, escolha uma disciplina e instale.", "Instale uma disciplina para começar.",
                     "Abra a sua disciplina e vá em Meu trabalho."):
            self.assertIn(novo, self.app_js)

    def test_atualizar_avisa_que_ficam_os_arquivos_da_pessoa(self):
        # "vai recusar" so vale com o servidor de antes, que nao manda voltam e ainda roda o git pull (ver Dialogo, em test_atualizar.py)
        self.assertRegex(self.app_js, r"n\.voltam \? 'Você alterou arquivos que também mudaram no curso; ao atualizar, ficam os seus, com uma cópia guardada: '\s+"
                                      r": 'Você alterou arquivos que também mudaram, e o git vai recusar a atualização até você guardá-los: ';")
        self.assertEqual(self.app_js.count("o git vai recusar"), 1)
        self.assertIn("voltam.length ? h('p', null, 'Estes arquivos do curso, que você apagou, voltam: ', h('strong', null, voltam.join(', ')))", self.app_js)

    def test_disco_do_sql_do_zero_em_mb(self):
        sql = next(d for d in disciplinas.carregar_catalogo()["disciplinas"] if d["id"] == "jornada_sql_do_zero")
        self.assertEqual(sql["disco_gb"], 0.5)
        self.assertIn("(d.disco_gb < 1 ? d.disco_gb * 1000 + ' MB' : gb(d.disco_gb)) + ' de disco'", self.app_js)


if __name__ == "__main__":
    unittest.main()
