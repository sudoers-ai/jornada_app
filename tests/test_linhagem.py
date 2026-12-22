"""O capitulo 5 do Mapa («O final — e agora?») e A Linhagem: so a estrutura, atras do interruptor trabalho.CAPITULO5_ABERTO.

    python3 -m unittest tests.test_linhagem

O cartao aparece trancado para todos; a pagina e os dados so saem para o Mestre dos Dados com o interruptor ligado.
O texto de exemplo vive so aqui e nas fotos: o jornada/linhagem.json nunca o tem.
"""
import datetime as dt
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))

import cogno_teste  # noqa: E402
import disciplina_teste  # noqa: E402
from jornada import caminhos, disciplinas, servidor, site, trabalho  # noqa: E402

EMAIL = "ana.souza@email.com"
DIA = dt.datetime(2026, 12, 20, 10, 0, 0)
ERAS = ["Era 1 — Os Registros Antigos", "Era 2 — Os Reinos e os Mares", "Era 3 — A Travessia",
        "Era 4 — O Novo Mundo", "Era 5 — A Era Digital"]
APP_JS = (caminhos.WEB / "app.js").read_text(encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        raiz = Path(self._tmp.name).resolve()
        cat_arq = disciplina_teste.catalogo(caminhos.CATALOGO, raiz / "catalogo.json")
        for nome, valor in (("JORNADA_HOME", raiz / "casa"), ("JORNADA_CONFIG", raiz / "cfg"), ("JORNADA_CATALOGO", cat_arq)):
            antigo = os.environ.get(nome)
            os.environ[nome] = str(valor)
            self.addCleanup(self._restaurar, nome, antigo)
        disciplina_teste.criar(raiz / "casa")
        self.raiz = raiz
        self.cogno = cogno_teste.Cogno()
        trabalho.cadastrar("Ana Souza", EMAIL)
        antigo = trabalho.CAPITULO5_ABERTO
        self.addCleanup(setattr, trabalho, "CAPITULO5_ABERTO", antigo)

    @staticmethod
    def _restaurar(nome, antigo):
        os.environ.pop(nome, None)
        if antigo is not None:
            os.environ[nome] = antigo

    def dar_titulo(self, titulo=trabalho.TITULO_LINHAGEM):
        """Ninguem tem o titulo ainda (nao esta no contrato com o Cogno): o teste o poe direto no estado do aluno."""
        d = trabalho._ler()
        d["titulos"] = [titulo]
        trabalho._gravar(d)

    def site(self, heroi=None):
        saida = self.raiz / "site"
        fontes = self.raiz / "fontes"
        fontes.mkdir(exist_ok=True)
        mestre = {"aluno": {"nome": "Mestre de Teste", "brasao": {"emblema": 0, "cor": 0}, "desde": "2026-02-01T10:00:00",
                            "codigo": cogno_teste.codigo_heroi("mestre.teste@email.com")}, "certificados": [], "resiliencia": 0}
        site.gerar(saida, fontes, mestre, heroi)
        return saida


class Dados(unittest.TestCase):
    def test_cinco_eras_de_titulo_fixo_e_sem_texto(self):
        d = trabalho.linhagem_dados()
        self.assertEqual([e["titulo"] for e in d["eras"]], ERAS)
        for e in d["eras"]:
            self.assertEqual((e["texto"], e["itens"]), ("", []))   # a estrutura: o texto vem depois, de outra pessoa
        self.assertEqual(d["selos"], {"lenda": "diz a árvore que...", "historia": "documentado"})
        self.assertEqual(d["continua"], "continua na Jornada ▼")   # antes da Era 5 (a ultima): o elo com a Cronologia

    def test_texto_de_exemplo_nunca_entra_no_json(self):
        bruto = caminhos.LINHAGEM.read_text(encoding="utf-8")
        self.assertNotIn("texto de exemplo", bruto)

    def test_interruptor_nasce_desligado(self):
        self.assertIs(trabalho.CAPITULO5_ABERTO, False)


class Acesso(Base):
    def test_titulo_da_regra_e_uma_constante(self):
        self.assertEqual(trabalho.TITULO_LINHAGEM, "Guardião da Linhagem")
        self.assertNotIn(trabalho.TITULO_LINHAGEM, trabalho.TITULOS)   # fora do contrato com o Cogno, por enquanto

    def test_ninguem_tem_o_titulo_hoje(self):
        trabalho.CAPITULO5_ABERTO = True
        self.assertFalse(trabalho.tem_titulo(trabalho.TITULO_LINHAGEM))
        self.assertFalse(trabalho.linhagem_liberada())

    def test_desligado_ninguem_abre_nem_quem_tem_o_titulo(self):
        self.dar_titulo()
        self.assertTrue(trabalho.tem_titulo(trabalho.TITULO_LINHAGEM))
        self.assertFalse(trabalho.linhagem_liberada())

    def test_ligado_e_com_o_titulo_abre(self):
        self.dar_titulo()
        trabalho.CAPITULO5_ABERTO = True
        self.assertTrue(trabalho.linhagem_liberada())

    def test_ligado_sem_o_titulo_nao_abre(self):
        trabalho.CAPITULO5_ABERTO = True
        self.assertFalse(trabalho.linhagem_liberada())
        # outro titulo, mesmo o mais alto de hoje, nao e este
        self.dar_titulo("Mestre dos Dados")
        self.assertFalse(trabalho.linhagem_liberada())


class Posto(Base):
    """O rotulo antes do nivel: o titulo mais alto que a pessoa tem (trabalho.posto), no app e na vitrine do site."""

    def test_funcao_unica(self):
        mestre = [{"id": "mestre_dados", "ganhou": True}]
        self.assertEqual(trabalho.posto(None, []), "Aspirante")
        self.assertEqual(trabalho.posto([], [{"id": "mestre_dados", "ganhou": False}]), "Aspirante")
        self.assertEqual(trabalho.posto([], mestre), "Mestre dos Dados")
        self.assertEqual(trabalho.posto([trabalho.TITULO_LINHAGEM], []), "Guardião da Linhagem")
        self.assertEqual(trabalho.posto([trabalho.TITULO_LINHAGEM], mestre), "Guardião da Linhagem")   # o mais alto vence

    def test_resumo_do_aluno(self):
        pasta = lambda i: self.raiz / "casa" / i  # noqa: E731
        self.assertEqual(trabalho.resumo(disciplinas.carregar_catalogo(), pasta, DIA)["posto"], "Aspirante")
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", trabalho.INSIGNIA_MESTRE), DIA)
        self.assertEqual(trabalho.resumo(disciplinas.carregar_catalogo(), pasta, DIA)["posto"], "Mestre dos Dados")
        self.dar_titulo()
        self.assertEqual(trabalho.resumo(disciplinas.carregar_catalogo(), pasta, DIA)["posto"], "Guardião da Linhagem")

    def test_vitrine_do_mestre_mostra_mestre_dos_dados(self):
        saida = self.site()
        trab = json.loads((saida / "dados" / "trabalho.json").read_text(encoding="utf-8"))
        self.assertEqual(trab["posto"], "Mestre dos Dados")

    def test_app_usa_so_a_funcao_do_posto(self):
        self.assertEqual(APP_JS.count("const postoDe = (r) => (r && r.posto) || POSTO_PADRAO;"), 1)
        self.assertEqual(APP_JS.count("const POSTO_PADRAO = 'Aspirante';"), 1)


class Http(Base):
    def setUp(self):
        super().setUp()
        self.srv = servidor.criar(0)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(self.srv.central.fechar_todas)

    def pedir(self, caminho):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        c.request("GET", caminho, None, {"Cookie": "%s=%s" % (servidor.COOKIE, self.srv.token)})
        r = c.getresponse()
        corpo = json.loads(r.read())
        c.close()
        return r.status, corpo

    def test_desligado_o_servidor_nao_entrega_nada(self):
        self.dar_titulo()
        self.assertEqual(self.pedir("/api/inicio")[1]["linhagem"], {"liberada": False})
        st, corpo = self.pedir("/api/linhagem")
        self.assertEqual(st, 404)
        self.assertNotIn("eras", corpo)

    def test_ligado_e_com_o_titulo_o_servidor_entrega_as_eras(self):
        self.dar_titulo()
        trabalho.CAPITULO5_ABERTO = True
        self.assertEqual(self.pedir("/api/inicio")[1]["linhagem"], {"liberada": True})
        st, corpo = self.pedir("/api/linhagem")
        self.assertEqual(st, 200)
        self.assertEqual([e["titulo"] for e in corpo["eras"]], ERAS)

    def test_ligado_sem_o_titulo_o_servidor_nega(self):
        trabalho.CAPITULO5_ABERTO = True
        self.assertEqual(self.pedir("/api/inicio")[1]["linhagem"], {"liberada": False})
        self.assertEqual(self.pedir("/api/linhagem")[0], 404)


class Site(Base):
    def test_desligado_o_site_nao_leva_os_dados(self):
        saida = self.site()
        inicio = json.loads((saida / "dados" / "inicio.json").read_text(encoding="utf-8"))
        self.assertEqual(inicio["linhagem"], {"liberada": False})
        self.assertFalse((saida / "dados" / "linhagem.json").exists())
        # nem a estrutura das Eras viaja nos arquivos servidos
        for f in saida.rglob("*"):
            if f.is_file() and f.suffix in (".js", ".html", ".json", ".css"):
                self.assertNotIn("Os Registros Antigos", f.read_text(encoding="utf-8"), f.name)

    def test_ligado_sem_o_titulo_o_site_continua_trancado(self):
        trabalho.CAPITULO5_ABERTO = True
        saida = self.site()
        self.assertEqual(json.loads((saida / "dados" / "inicio.json").read_text(encoding="utf-8"))["linhagem"], {"liberada": False})
        self.assertFalse((saida / "dados" / "linhagem.json").exists())

    def test_site_publico_fica_sempre_fechado(self):
        # ligado, e quem gera o site com o titulo (de verdade ou forcado): o site nao sabe quem e o visitante
        trabalho.CAPITULO5_ABERTO = True
        trabalho.tem_titulo, original = (lambda t: True), trabalho.tem_titulo
        self.addCleanup(setattr, trabalho, "tem_titulo", original)
        for heroi in (None, {"nome": "Capitão Manza", "titulo": "Mestre dos Dados", "frase": "oi", "brasao": {"emblema": 5, "cor": 1},
                             "codigo": "LIGA-BBD501", "selo": "ABCD1234"}):
            saida = self.site(heroi)
            self.assertEqual(json.loads((saida / "dados" / "inicio.json").read_text(encoding="utf-8"))["linhagem"], {"liberada": False})
            self.assertFalse((saida / "dados" / "linhagem.json").exists())
            for f in saida.rglob("*"):
                if f.is_file() and f.suffix in (".js", ".html", ".json", ".css"):
                    self.assertNotIn("Os Registros Antigos", f.read_text(encoding="utf-8"), f.name)


class Cartao(unittest.TestCase):
    """O que o app.js declara: os textos e o icone num lugar so (CAP5), sem 'em breve' e sem cadeado."""

    def test_constantes_num_lugar_so(self):
        ini = APP_JS.index("const CAP5 = {")
        bloco = APP_JS[ini:APP_JS.index("};", ini)]
        for trecho in ("icone: '⛔'", "guardioes: 'Guardiões'", "capitulo: 'Capítulo 6'", "titulo: 'O final — e agora?'",
                       "linhagem: 'A Linhagem'", "negado: () => 'sem permissão — somente ' + CAP5.guardioes"):
            self.assertEqual(bloco.count(trecho), 1, trecho)
        for solto in ("O final — e agora?", "sem permissão"):
            self.assertEqual(APP_JS.count(solto), 1, solto)   # so a linha de CAP5
        self.assertNotIn("somente Guardiões", APP_JS)        # o nome do titulo so existe em CAP5.guardioes

    def test_sem_em_breve_e_sem_cadeado_no_cartao(self):
        ini = APP_JS.index("function cartaoCapitulo5")
        fim = APP_JS.index("A página do capítulo 6", ini)
        bloco = APP_JS[ini:fim].lower()
        self.assertNotIn("em breve", bloco)
        self.assertNotIn("🔒", bloco)
        css = (caminhos.WEB / "app.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", css[css.index(".c5-cartao"):])

    def test_so_o_guardiao_da_linhagem_e_guardiao(self):
        """O aluno e Aspirante; Guardiao e conquista rara. Os textos do app que chamavam todo aluno de Guardiao mudaram."""
        for velho in ("'Guardião · ' + BRASAO", "'Guardião da Liga Sudoers", "Todo Guardião começa", "brasão de Guardião",
                      "Carteira de Guardião", "número de Guardião", "código de Guardião", "cada Guardião"):
            self.assertNotIn(velho, APP_JS, velho)
        self.assertNotIn("'Aspirante · '", APP_JS)   # o rotulo vem de postoDe (resumo.posto), num lugar so
        self.assertEqual(APP_JS.count("postoDe(r) + ' · ' + BRASAO.niveis["), 5)
        for novo in ("Todo Aspirante começa na superfície", "Seu brasão de Aspirante", "Carteira de Aspirante", "cada Aspirante precisa descobrir"):
            self.assertIn(novo, APP_JS, novo)
        # ficam: a campanha, a central e os mandamentos do Guardiao
        for fica in ("Procuram-se novos Guardiões", "central dos Guardiões", "mandamento do Guardião", "8 mandamentos do Guardião"):
            self.assertIn(fica, APP_JS, fica)

    def test_aluno_comum_e_aspirante_nos_textos_de_apoio(self):
        como = (caminhos.WEB / "como_funciona.md").read_text(encoding="utf-8")
        for velho in ("ser Guardião, de Guardião Iniciante", "carteira de Guardião", "cada Guardião o descobre"):
            self.assertNotIn(velho, como, velho)
        for novo in ("ser Aspirante, de Aspirante Iniciante para cima", "carteira de Aspirante", "cada Aspirante o descobre"):
            self.assertIn(novo, como, novo)
        self.assertIn("mandamentos do Guardião", como)   # fica
        self.assertNotIn("precisa já ser Guardião", APP_JS)
        self.assertIn("como Aspirante (de Iniciante em diante)", APP_JS)

    def test_como_funciona_diz_que_nao_ha_gabarito(self):
        como = (caminhos.WEB / "como_funciona.md").read_text(encoding="utf-8")
        tokens = como.split("## Os tokens de conhecimento e as insígnias")[1].split("### ")[0]
        self.assertIn("Não existe gabarito à disposição: as respostas ficam guardadas e não vêm com os cursos.", tokens)
        self.assertIn("nunca com a resposta pronta.", tokens)
        self.assertIn("Travou? Cada curso tem uma parte para quando algo dá errado, o `make conferir` diz o que falta,", tokens)
        self.assertNotIn("Se deu errado", como)

    def test_certificado_e_cartao_de_curso_usam_o_posto(self):
        self.assertNotIn("'Aspirante da Liga Sudoers", APP_JS)
        self.assertEqual(APP_JS.count("postoDe(r) + ' da Liga Sudoers"), 2)   # o cartao do curso e o certificado

    def test_mapa_numera_como_a_cronologia(self):
        """Da tela, o Mapa vai de 1 a 5 (a Cronologia); o indice interno e o campo modulo do catalogo continuam de 0."""
        self.assertIn("const numeroCap = (t) => t.cap + 1;", APP_JS)
        self.assertEqual(APP_JS.count("numeroCap(t)"), 3)    # o rotulo, o icone do painel e o numero da aba
        self.assertNotIn("'Capítulo ' + t.cap", APP_JS)
        self.assertNotIn("String(t.cap)", APP_JS)
        self.assertIn("t: { id: 'cap' + i, cap: i,", APP_JS)   # o id guardado no navegador nao muda
        ini = APP_JS.index("const MAPA_CAPITULOS = [")
        titulos = re.findall(r"\{ titulo: '([^']+)'", APP_JS[ini:APP_JS.index("];", ini)])
        cron = re.findall(r"capitulo: 'Capítulo \d', titulo: '([^']+)'", APP_JS)
        self.assertEqual(titulos, cron)    # o mesmo titulo para o mesmo numero
        self.assertEqual(titulos, ["O mundo comum", "O chamado", "As provações", "O caminho de volta", "O retorno com o elixir"])
        self.assertIn("rota: '#/capitulo6'", APP_JS)

    def test_cartao_da_linhagem_fica_no_topo_da_cronologia(self):
        self.assertIn("topo, cartaoCapitulo5(CAP5.linhagem, null, 'c5-linhagem'), marcos, fecho, criador()", APP_JS)

    def test_continua_na_jornada_fica_antes_da_ultima_era(self):
        self.assertIn("i === (dados.eras || []).length - 1 && dados.continua", APP_JS)

    def test_a_cronologia_do_dono_nao_mudou(self):
        self.assertIn("{ capitulo: 'Capítulo 5', titulo: 'O retorno com o elixir', periodo: '2026'", APP_JS)


if __name__ == "__main__":
    unittest.main()
