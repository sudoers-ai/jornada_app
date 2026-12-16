"""A tela Meu trabalho: códigos do Cogno, relógio, dicas, moedas e a chave de entrega."""
import datetime as dt
import http.client
import itertools
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cogno_teste  # noqa: E402
import disciplina_teste  # noqa: E402
from jornada import caminhos, disciplinas, servidor, trabalho  # noqa: E402

EMAIL = "ana.souza@email.com"
DIA = dt.datetime(2027, 4, 20, 9, 0, 0)
PRAZO = dt.date(2027, 5, 24)


class Ambiente(unittest.TestCase):
    """Pastas de mentira e a disciplina liga_teste instalada."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        raiz = Path(self._tmp.name).resolve()
        self.cat_arq = disciplina_teste.catalogo(caminhos.CATALOGO, raiz / "catalogo.json")
        for nome, valor in (("JORNADA_HOME", raiz / "casa"), ("JORNADA_CONFIG", raiz / "cfg"), ("JORNADA_CATALOGO", self.cat_arq)):
            antigo = os.environ.get(nome)
            os.environ[nome] = str(valor)
            self.addCleanup(self._restaurar, nome, antigo)
        self.raiz = disciplina_teste.criar(raiz / "casa")
        self.cat = disciplinas.carregar_catalogo()
        self.d = disciplinas.buscar(self.cat, disciplina_teste.ID)
        self.cogno = cogno_teste.Cogno()

    @staticmethod
    def _restaurar(nome, antigo):
        os.environ.pop(nome, None)
        if antigo is not None:
            os.environ[nome] = antigo

    def abrir(self, nivel, prazo=PRAZO, email=EMAIL, disciplina=disciplina_teste.ID, **kw):
        return self.cogno.abertura(email, disciplina, nivel, prazo, abertura=DIA.date(), **kw)

    def painel(self, agora=DIA):
        return trabalho.painel(self.d, self.raiz, agora)

    def item(self, c, agora=DIA):
        return next(x for x in self.painel(agora)["chamados"] if x["id"] == c)


class Missoes(Ambiente):
    def test_missao_da_pontos_uma_vez_so(self):
        r = trabalho.cumprir_missao("ep0")
        self.assertEqual((r["nova"], r["ganhou"], r["pontos"]), (True, 10, 10))
        r = trabalho.cumprir_missao("ep0")
        self.assertEqual((r["nova"], r["ganhou"], r["pontos"]), (False, 0, 10))
        trabalho.cumprir_missao("comentar")
        self.assertEqual(trabalho.missoes(), {"feitas": ["comentar", "ep0"], "pontos": 40, "maximo": 220, "codigo": None})
        with self.assertRaises(trabalho.Recusa):
            trabalho.cumprir_missao("curtir-tudo")

    def test_codigo_de_heroi_e_indicacao(self):
        from cogno_teste import codigo_heroi as do_cogno
        meu, colega = trabalho.codigo_heroi("ana@x.com"), trabalho.codigo_heroi("bia@x.com")
        self.assertRegex(meu, r"^LIGA-[0-9A-Z]{6}$")
        self.assertEqual(meu, do_cogno("ana@x.com"))  # o Cogno refaz o mesmo codigo
        with self.assertRaises(trabalho.Recusa) as e:
            trabalho.cadastrar("Ana Souza", "ana@x.com", indicado=meu)
        self.assertEqual(e.exception.extra["campo"], "indicado")
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "ana@x.com", indicado="LIGA-12")
        al = trabalho.cadastrar("Ana Souza", "ana@x.com", indicado=" liga " + colega[5:].lower())
        self.assertEqual(al["indicado"], colega)
        self.assertEqual(trabalho.missoes()["codigo"], meu)


class Moedas(unittest.TestCase):
    """A tabela aprovada em 15/12/2026 é o teste: os mesmos casos vão testar o Cogno."""

    TABELA = {  # nivel: (dentro, ate o dobro, mais que o dobro, cada dica paga, 3 dicas no tempo, pior caso)
        "junior": (40, 32, 24, 4, 32, 10),
        "pleno": (140, 112, 84, 28, 84, 25),
        "senior": (360, 288, 216, 108, 144, 43),
    }

    def test_a_tabela(self):
        for nivel, esperado in self.TABELA.items():
            h, m, d = cogno_teste.TABELA[nivel]
            p = m * 60
            obtido = (trabalho.moedas(h, m, d, 0, p, 0), trabalho.moedas(h, m, d, 0, 2 * p, 0), trabalho.moedas(h, m, d, 0, 2 * p + 1, 0),
                      trabalho.moedas(h, m, d, 1, 0, 0) - trabalho.moedas(h, m, d, 2, 0, 0), trabalho.moedas(h, m, d, 3, 0, 0),
                      trabalho.moedas(h, m, d, 3, 2 * p + 1, 8))
            self.assertEqual(obtido, esperado, nivel)
        self.assertEqual([trabalho.moedas(20, 0, 0, 0, 99999, a) for a in (0, 7, 8)], [20, 15, 10])

    def test_o_maximo(self):
        maximo = 6 * 20 + sum(3 * self.TABELA[n][0] for n in self.TABELA)
        self.assertEqual(maximo, 1740)
        self.assertEqual(3 * sum(cogno_teste.BONUS[n] for n in ("iniciante", "junior", "pleno", "senior")), 375)

    def test_todas_as_combinacoes(self):
        """Resolver rende pelo menos 1; dica, tempo e atraso nunca aumentam; o nível de cima rende mais; o Cogno concorda."""
        niveis = ["junior", "pleno", "senior"]
        for nivel, dicas, frac, atraso in itertools.product(niveis, range(4), (0, .5, 1, 1.5, 2, 3), (-3, 0, 1, 7, 8, 40)):
            h, m, d = cogno_teste.TABELA[nivel]
            seg = int(frac * m * 60)
            v = trabalho.moedas(h, m, d, dicas, seg, atraso)
            self.assertGreaterEqual(v, 1)
            self.assertEqual(v, cogno_teste.conta(h, m, d, dicas, seg, atraso))
            if dicas < 3:
                self.assertGreaterEqual(v, trabalho.moedas(h, m, d, dicas + 1, seg, atraso))
            self.assertGreaterEqual(v, trabalho.moedas(h, m, d, dicas, seg + m * 60, atraso))
            self.assertGreaterEqual(v, trabalho.moedas(h, m, d, dicas, seg, atraso + 7))
            if nivel != "senior":
                h2, m2, d2 = cogno_teste.TABELA[niveis[niveis.index(nivel) + 1]]
                self.assertGreater(trabalho.moedas(h2, m2, d2, dicas, int(frac * m2 * 60), atraso), v)


class Codigos(Ambiente):
    def setUp(self):
        super().setUp()
        trabalho.cadastrar("Ana Souza", EMAIL)

    def colar(self, codigo):
        return trabalho.colar_codigo(self.d, codigo, self.cat, DIA)

    def recusa(self, codigo, trecho):
        with self.assertRaises(trabalho.Recusa) as r:
            self.colar(codigo)
        self.assertIn(trecho, r.exception.mensagem)

    def test_abertura(self):
        r = self.colar(self.abrir("junior"))
        self.assertEqual((r["tipo"], r["nivel"]), ("abertura", "junior"))
        self.assertIn("24/05/2027", r["mensagem"])
        nv = {n["nivel"]: n for n in self.painel()["niveis"]}
        self.assertEqual((nv["junior"]["estado"], nv["junior"]["faltam"], nv["pleno"]["estado"]), ("aberto", 34, "sem_codigo"))

    def test_aceita_codigo_mal_colado(self):
        c = self.abrir("iniciante")
        self.colar("  " + c.lower().replace("0", "o") + "\n")

    def test_recusas_com_mensagem_clara(self):
        self.recusa(self.abrir("junior", email="bia@email.com"), "outro e-mail")
        self.recusa(self.abrir("junior", disciplina="jornada_dados_ml"), "Machine Learning")
        c = self.abrir("junior")
        self.recusa(c[:-3], "incompleto")
        trocado = c[:10] + ("A" if c[10] != "A" else "B") + c[11:]
        self.recusa(trocado, "incompleto")
        self.recusa("ola", "não parece um código")
        self.recusa("LIGA1-abc.123", "chave de entrega")
        self.colar(c)
        self.recusa(c, "já foi usado")

    def test_codigo_novo_do_mesmo_nivel_troca_o_prazo(self):
        self.colar(self.abrir("junior"))
        r = self.colar(self.abrir("junior", prazo=dt.date(2027, 6, 1)))
        self.assertIn("atualizado", r["mensagem"])
        self.assertEqual(next(n for n in self.painel()["niveis"] if n["nivel"] == "junior")["prazo"], "2027-06-01")

    def test_bonus_de_nivel_trancado_e_recusado_e_entra_depois(self):
        b = self.cogno.bonus(EMAIL, disciplina_teste.ID, "senior")
        self.recusa(b, "ainda está trancado")
        self.colar(self.abrir("senior"))
        self.colar(b)
        self.assertEqual(self.painel()["saldo"], 60)

    def test_bonus_ate_3_por_nivel(self):
        self.colar(self.abrir("junior"))
        for _ in range(3):
            self.colar(self.cogno.bonus(EMAIL, disciplina_teste.ID, "junior"))
        self.recusa(self.cogno.bonus(EMAIL, disciplina_teste.ID, "junior"), "já usou os 3")
        self.assertEqual(self.painel()["saldo"], 60)

    def test_sem_cadastro_nao_cola(self):
        os.remove(caminhos.config() / "trabalho.json")
        self.recusa(self.abrir("junior"), "cadastro")


class Cadastro(Ambiente):
    def test_valida(self):
        for nome, email, campo in (("A", EMAIL, "nome"), ("Ana Souza", "ana@", "email"), ("Ana Souza", "", "email")):
            with self.assertRaises(trabalho.Recusa) as r:
                trabalho.cadastrar(nome, email)
            self.assertEqual(r.exception.extra["campo"], campo)
        self.assertEqual(trabalho.cadastrar("  Ana   Souza ", " Ana.Souza@Email.com ")["email"], EMAIL)

    def test_arquivo_privado(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        self.assertEqual((caminhos.config() / "trabalho.json").stat().st_mode & 0o077, 0)

    def test_nao_troca_o_email_depois_de_colar_codigo(self):
        trabalho.cadastrar("Ana Souza", "ana@errado.com")
        trabalho.cadastrar("Ana Souza", EMAIL)  # antes de colar codigo, pode corrigir
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "outro@email.com")
        trabalho.cadastrar("Ana Souza Lima", EMAIL)  # o nome pode mudar


class Caminho(Ambiente):
    """O caminho do aluno, do cadastro à chave, com o relógio controlado."""

    def setUp(self):
        super().setUp()
        trabalho.cadastrar("Ana Souza", EMAIL)

    def conferir(self, agora, e=None, c=None, certo=True):
        return trabalho.registrar_conferencia(self.d, self.raiz, e=e, c=c, certo=certo, mensagem="msg", agora=agora)

    def andar(self, inicio, segundos, passo=10):
        """O relógio do servidor batendo com a página aberta."""
        t = inicio
        for _ in range(int(segundos // passo)):
            t += dt.timedelta(seconds=passo)
            trabalho.tique(True, t)
        return t

    def test_proximo_passo_guia_o_aluno(self):
        self.assertEqual(self.painel()["proximo"]["acao"], "codigo")
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        self.assertEqual((self.painel()["proximo"]["acao"], self.painel()["proximo"]["id"]), ("etapa", "1"))
        for e in "123":
            self.conferir(DIA, e=e)
        p = self.painel()["proximo"]
        self.assertEqual((p["acao"], p["nivel"]), ("entregar", "junior"))
        trabalho.colar_codigo(self.d, self.abrir("junior"), self.cat, DIA)
        self.assertEqual(self.painel()["proximo"]["rotulo"], "Abrir o chamado j1")
        trabalho.abrir_chamado(self.d, self.raiz, "j1", DIA)
        self.assertEqual(self.painel()["proximo"]["rotulo"], "Continuar o chamado j1")

    def test_etapas(self):
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        r = self.conferir(DIA, e="1", certo=False)
        self.assertEqual((r["certo"], r["moedas"], r["saldo"]), (False, None, 0))
        r = self.conferir(DIA, e="1")
        self.assertEqual((r["primeira"], r["moedas"], r["saldo"]), (True, 20, 20))
        self.assertFalse(self.conferir(DIA, e="1")["primeira"])  # paga uma vez
        self.assertIsNone(self.conferir(DIA, e="9"))  # etapa que nao conta nao e registrada
        atrasado = dt.datetime.combine(PRAZO + dt.timedelta(days=3), dt.time(10))
        self.assertEqual(self.conferir(atrasado, e="2")["moedas"], 15)
        e1 = self.painel()["etapas"][0]
        self.assertEqual((e1["tentativas"], e1["moedas"]), (3, 20))

    def test_chamado_trancado_sem_codigo(self):
        self.assertIn("trancado", trabalho.pode_abrir(self.d, self.raiz, "j1"))
        self.assertIsNone(trabalho.abrir_chamado(self.d, self.raiz, "j1", DIA))
        self.assertEqual(self.item("j1")["estado"], "trancado")

    def test_chamado_com_dicas_e_relogio(self):
        trabalho.colar_codigo(self.d, self.abrir("pleno"), self.cat, DIA)
        self.assertEqual(self.conferir(DIA, c="p2")["contou"], False)  # sem abrir, nao conta
        trabalho.abrir_chamado(self.d, self.raiz, "p2", DIA)
        t = self.andar(DIA, 600)
        it = self.item("p2", t)
        self.assertEqual((it["estado"], it["segundos"], it["vale"]), ("aberto", 600, 140))
        self.assertEqual(it["faixas"], [{"ate": 7200, "valor": 140}, {"ate": 14400, "valor": 112}, {"ate": None, "valor": 84}])
        self.assertEqual(it["precos"], [0, 28, 28])
        self.assertEqual(trabalho.pedir_dica(self.d, self.raiz, "p2", agora=t)["custo"], 0)  # a 1a e gratis
        with self.assertRaises(trabalho.Recusa) as r:
            trabalho.pedir_dica(self.d, self.raiz, "p2", agora=t)  # a 2a pede confirmacao com o preco
        self.assertEqual(r.exception.extra["confirmar"], {"n": 2, "custo": 28, "de": 140, "para": 112})
        with self.assertRaises(trabalho.Recusa):
            trabalho.pedir_dica(self.d, self.raiz, "p2", custo=10, agora=t)  # preco errado nao passa
        d2 = trabalho.pedir_dica(self.d, self.raiz, "p2", custo=28, agora=t)
        self.assertIn("uniq -d", d2["texto"])
        trabalho.relogio(self.d, "p2", "pausar", t)
        t2 = t + dt.timedelta(hours=5)
        trabalho.tique(True, t2)
        self.assertEqual(self.item("p2", t2)["segundos"], 600)  # pausado nao anda
        trabalho.relogio(self.d, "p2", "continuar", t2)
        t3 = self.andar(t2, 7200)  # passa das 2h previstas: 80%
        r = self.conferir(t3, c="p2")
        self.assertEqual((r["primeira"], r["moedas"]), (True, 90))  # 70*2 * 0,8 (2 dicas: -20%) * 0,8 (tempo)
        it = self.item("p2", t3 + dt.timedelta(hours=1))
        self.assertEqual((it["estado"], it["segundos"], it["moedas"]), ("resolvido", 7800, 90))
        self.assertEqual(trabalho.pedir_dica(self.d, self.raiz, "p2", agora=t3)["custo"], 0)  # depois de resolver, gratis
        self.assertEqual(self.item("p2", t3)["moedas"], 90)

    def test_relogio_so_anda_com_a_pagina_aberta(self):
        trabalho.colar_codigo(self.d, self.abrir("junior"), self.cat, DIA)
        trabalho.abrir_chamado(self.d, self.raiz, "j1", DIA)
        t = self.andar(DIA, 100)
        t += dt.timedelta(hours=8)  # maquina dormindo: o buraco nao conta
        trabalho.tique(True, t)
        t = self.andar(t, 50)
        trabalho.tique(False, t + dt.timedelta(seconds=10))  # pagina fechada
        t += dt.timedelta(seconds=40)
        trabalho.tique(True, t)
        self.assertEqual(self.item("j1", t)["segundos"], 150)
        trabalho.abrir_chamado(self.d, self.raiz, "j2", t)  # abrir outro pausa o primeiro
        t = self.andar(t, 30)
        self.assertEqual((self.item("j1", t)["estado"], self.item("j1", t)["segundos"], self.item("j2", t)["segundos"]), ("pausado", 150, 30))
        trabalho.abrir_chamado(self.d, self.raiz, "0", t)  # make cenario c=0 desfaz e para o relogio
        self.assertEqual(self.item("j2", t)["estado"], "pausado")

    def test_a_chave_e_o_cogno_chegam_ao_mesmo_saldo(self):
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        for e in "123":
            self.conferir(DIA, e=e)
        trabalho.colar_codigo(self.d, self.abrir("junior"), self.cat, DIA)
        trabalho.colar_codigo(self.d, self.cogno.bonus(EMAIL, disciplina_teste.ID, "junior"), self.cat, DIA)
        t = DIA
        for c, dicas, segundos in (("j1", 0, 600), ("j2", 2, 4000), ("j3", 3, 9000)):
            trabalho.abrir_chamado(self.d, self.raiz, c, t)
            for _ in range(dicas):
                try:
                    trabalho.pedir_dica(self.d, self.raiz, c, agora=t)
                except trabalho.Recusa as r:
                    trabalho.pedir_dica(self.d, self.raiz, c, custo=r.extra["confirmar"]["custo"], agora=t)
            t = self.andar(t, segundos)
            self.conferir(t, c=c)
        atrasado = dt.datetime.combine(PRAZO + dt.timedelta(days=10), dt.time(10))
        trabalho.colar_codigo(self.d, self.abrir("pleno"), self.cat, DIA)
        trabalho.abrir_chamado(self.d, self.raiz, "p1", atrasado)
        self.conferir(self.andar(atrasado, 60), c="p1")
        saldo = self.painel()["saldo"]
        self.assertEqual(saldo, 60 + 20 + 40 + 29 + 19 + 70)  # etapas, bonus, j1, j2, j3, p1 com 10 dias de atraso
        r = trabalho.chave(self.d, self.raiz, DIA)
        self.assertLess(len(r["chave"]), 600)
        avaliado = self.cogno.avaliar(r["chave"], EMAIL)
        self.assertEqual((avaliado["ok"], avaliado["moedas"], avaliado["previa_do_app"]), (True, saldo, saldo))
        self.assertFalse(self.cogno.avaliar(r["chave"], "bia@email.com")["ok"])
        outro = cogno_teste.Cogno(semente=99)  # um Cogno que nao emitiu esses codigos nao paga nada
        self.assertEqual(outro.avaliar(r["chave"], EMAIL)["moedas"], 0)
        with self.assertRaises(trabalho.Recusa):
            trabalho.ler_chave(r["chave"][:-20] + r["chave"][-8:])
        self.assertEqual(trabalho.ler_chave(" " + r["chave"][:50] + "\n" + r["chave"][50:])["m"], EMAIL)


class Repositorio(Ambiente):
    def test_le_os_chamados_do_repo(self):
        ch = trabalho.chamados_do_repo(self.raiz)
        self.assertEqual(list(ch), list(trabalho.CHAMADOS))
        self.assertEqual((ch["p2"]["de"], ch["p2"]["dicas"]), ("Rui, da logística", 3))
        self.assertEqual(ch["p2"]["titulo"], "Cliente comprando rápido demais")

    def test_ultima_linha(self):
        saida = b"\x1b[1mConferindo\x1b[0m...\r\n\x1b[31mFalta a etapa 2: o arquivo feito/2 n\xc3\xa3o existe.\x1b[0m\r\nmake: *** [Makefile:5: conferir] Error 1\r\n"
        self.assertEqual(trabalho.ultima_linha(saida), "Falta a etapa 2: o arquivo feito/2 não existe.")

    def test_catalogo_recusa_avaliacao_errada(self):
        for ruim in ({"etapas": []}, {"etapas": [{"e": "x", "titulo": "a"}]}, {"etapas": [{"e": "1"}]},
                     {"etapas": [{"e": "1", "titulo": "a"}, {"e": "1", "titulo": "b"}]},
                     {"etapas": [{"e": "1", "titulo": "a", "roteiro": "../fora.md"}]}):
            with self.assertRaises(ValueError, msg=ruim):
                disciplinas._validar_avaliacao({"id": "x", "avaliacao": ruim})

    def test_disciplinas_com_entrega_no_catalogo_de_verdade(self):
        os.environ.pop("JORNADA_CATALOGO")
        cat = disciplinas.carregar_catalogo()
        com = {d["id"]: [e["e"] for e in d["avaliacao"]["etapas"]] for d in cat["disciplinas"] if d.get("avaliacao")}
        self.assertEqual(com["jornada_dados_modelagem_ds"], ["3", "4", "5", "6", "7"])
        self.assertNotIn("jornada_dados_sql", com)


class Http(Ambiente):
    """Pelo servidor, como a página faz: só registra para quem se cadastrou."""

    def setUp(self):
        super().setUp()
        self.srv = servidor.criar(0)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(self.srv.central.fechar_todas)

    def pedir(self, metodo, caminho, corpo=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        c.request(metodo, caminho, json.dumps(corpo) if corpo is not None else None,
                  {"Cookie": "%s=%s" % (servidor.COOKIE, self.srv.token)})
        r = c.getresponse()
        dados = json.loads(r.read() or b"{}")
        c.close()
        return r.status, dados

    def rodar(self, alvo, **parametros):
        st, s = self.pedir("POST", "/api/sessoes", {"tipo": "comando", "disciplina": disciplina_teste.ID, "alvo": alvo, "parametros": parametros})
        if st != 201:
            return st, s
        for _ in range(200):
            sessao = self.srv.central._sessoes[s["id"]]
            if not sessao.viva:
                return sessao.codigo, sessao.historico.decode()
            time.sleep(0.03)
        self.fail("o comando nao terminou")

    def test_sem_cadastro_nada_muda(self):
        self.assertEqual(self.rodar("conferir", e="1")[0], 2)
        self.assertEqual(self.rodar("cenario", c="j1")[0], 0)
        self.assertEqual(self.rodar("dica", c="j1")[0], 0)
        self.assertFalse((caminhos.config() / "trabalho.json").exists())
        self.assertIsNone(self.pedir("GET", "/api/inicio")[1]["aluno"])

    def test_caminho_pelo_servidor(self):
        st, r = self.pedir("POST", "/api/trabalho/cadastro", {"nome": "A", "email": EMAIL})
        self.assertEqual((st, r["campo"]), (409, "nome"))
        self.assertEqual(self.pedir("POST", "/api/trabalho/cadastro", {"nome": "Ana Souza", "email": EMAIL})[0], 200)
        st, r = self.pedir("POST", "/api/trabalho/%s/codigo" % disciplina_teste.ID, {"codigo": self.cogno.abertura(EMAIL, disciplina_teste.ID, "iniciante", PRAZO)})
        self.assertEqual((st, r["tipo"], r["painel"]["proximo"]["acao"]), (200, "abertura", "etapa"))
        self.assertEqual(self.rodar("conferir", e="1")[0], 2)
        (self.raiz / "feito").mkdir()
        (self.raiz / "feito" / "1").write_text("ok")
        self.assertEqual(self.rodar("conferir", e="1")[0], 0)
        st, p = self.pedir("GET", "/api/trabalho/%s" % disciplina_teste.ID)
        e1 = p["etapas"][0]
        self.assertEqual((e1["tentativas"], e1["moedas"], p["saldo"]), (2, 20, 20))
        self.assertEqual(e1["mensagem"], "Etapa 1 certa.")
        st, r = self.rodar("cenario", c="j1")
        self.assertEqual((st, "trancado" in r["erro"]), (409, True))
        self.pedir("POST", "/api/trabalho/%s/codigo" % disciplina_teste.ID, {"codigo": self.cogno.abertura(EMAIL, disciplina_teste.ID, "junior", PRAZO)})
        self.assertEqual(self.rodar("cenario", c="j1")[0], 0)
        st, r = self.rodar("dica", c="j1")
        self.assertEqual((st, r.get("trabalho_dica")), (409, "j1"))
        st, r = self.pedir("POST", "/api/trabalho/%s/dica" % disciplina_teste.ID, {"c": "j1"})
        self.assertEqual((st, r["n"], r["custo"]), (200, 1, 0))
        st, r = self.pedir("POST", "/api/trabalho/%s/dica" % disciplina_teste.ID, {"c": "j1"})
        self.assertEqual((st, r["confirmar"]["custo"]), (409, 4))
        (self.raiz / "solucao").mkdir()
        (self.raiz / "solucao" / "j1").write_text("ok")
        self.assertEqual(self.rodar("conferir", c="j1")[0], 0)
        st, p = self.pedir("GET", "/api/trabalho/%s" % disciplina_teste.ID)
        self.assertEqual((p["chamados"][0]["estado"], p["chamados"][0]["moedas"], p["saldo"]), ("resolvido", 40, 60))
        st, k = self.pedir("GET", "/api/trabalho/%s/chave" % disciplina_teste.ID)
        self.assertEqual(self.cogno.avaliar(k["chave"], EMAIL)["moedas"], 60)
        st, g = self.pedir("GET", "/api/trabalho")
        self.assertEqual((g["total"], g["disciplinas"][0]["id"]), (60, disciplina_teste.ID))

    def test_disciplina_sem_entrega(self):
        (caminhos.pasta() / "jornada_dados_sql").mkdir()
        self.assertEqual(self.pedir("GET", "/api/trabalho/jornada_dados_sql")[0], 404)


if __name__ == "__main__":
    unittest.main()
