import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import disciplina_teste  # noqa: E402
from jornada import caminhos, disciplinas, estado, narrativa, servidor, site, trabalho  # noqa: E402

ID = disciplina_teste.ID
# tudo inventado: nenhum texto daqui vai para um curso
FICTICIO = {"disciplina": ID, "titulo": "O farol de mentira", "etapas": {
    "1": {"titulo": "A lanterna", "historia": "Era uma vez um farol.\n\nNele morava um pato.",
          "perguntas": [{"id": "LT-E1-Q1", "texto": "Quem morava no farol?", "alternativas": ["um pato", "um gato"]},
                        {"id": "LT-E1-Q2", "texto": "Quantas janelas tem o farol? (um número)"}],
          "materiais": [{"tipo": "video", "url": "https://example.com/v", "titulo": "O farol por dentro"}],
          "variacoes": {"leitura": "O pato releu a placa.", "conceito": "O pato entendeu a luz."}},
    "2": {"titulo": "A escada", "historia": "A escada tem degraus."},
    "3": {"variacoes": {"avancado": "O pato subiu voando."}}}}


class Ambiente(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name).resolve()
        antes = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(antes)))
        os.environ["JORNADA_HOME"] = str(self.tmp / "casa")
        os.environ["JORNADA_CONFIG"] = str(self.tmp / "cfg")
        os.environ["JORNADA_CATALOGO"] = str(disciplina_teste.catalogo(caminhos.CATALOGO, self.tmp / "catalogo.json"))
        self.raiz = disciplina_teste.criar(self.tmp / "casa")
        self.d = disciplinas.buscar(disciplinas.carregar_catalogo(), ID)

    def gravar(self, dados):
        texto = dados if isinstance(dados, str) else json.dumps(dados, ensure_ascii=False)
        (self.raiz / "narrativa.json").write_text(texto, encoding="utf-8")


class Leitor(Ambiente):
    def test_sem_arquivo(self):
        self.assertIsNone(narrativa.ler(ID, self.raiz))
        self.assertEqual(narrativa.para_tela(self.d, self.raiz), {"titulo": "", "etapas": []})

    def test_valido(self):
        self.gravar(dict(FICTICIO, problemas={"j1": {"historia": "x", "ensino": "y", "dificuldades_esperadas": ["z"]}}))
        n = narrativa.ler(ID, self.raiz)
        self.assertEqual(n["titulo"], "O farol de mentira")
        um = n["etapas"]["1"]
        self.assertEqual(um["perguntas"], [
            {"id": "LT-E1-Q1", "texto": "Quem morava no farol?", "alternativas": ["um pato", "um gato"]},
            {"id": "LT-E1-Q2", "texto": "Quantas janelas tem o farol? (um número)", "alternativas": []}])
        self.assertEqual(um["materiais"][0]["url"], "https://example.com/v")
        self.assertEqual(n["etapas"]["2"]["perguntas"], [])

    def test_malformado(self):
        def etapa(**campos):
            return {"disciplina": ID, "etapas": {"1": campos}}
        casos = ["{", "[]", "null", "[" * 100000, dict(FICTICIO, disciplina="outra"), {"disciplina": ID},
                 {"disciplina": ID, "etapas": []}, {"disciplina": ID, "etapas": {"1": "texto"}}, etapa(historia=3),
                 etapa(perguntas="uma"), etapa(perguntas=[3]), etapa(perguntas=[""]), etapa(perguntas=[{"alternativas": ["a", "b"]}]),
                 etapa(perguntas=[{"id": "LT-E1-Q1", "texto": "t", "alternativas": ["só uma"]}]),
                 etapa(perguntas=[{"id": "LT-E1-Q1", "texto": "t", "alternativas": "ab"}]),
                 etapa(materiais=[{"tipo": "video", "url": "javascript:alert(1)", "titulo": "t"}]),
                 etapa(materiais=[{"tipo": "outro", "url": "https://example.com", "titulo": "t"}]),
                 etapa(historia="x" * narrativa.TAMANHO_MAX)]
        for caso in casos:
            self.gravar(caso)
            self.assertIsNone(narrativa.ler(ID, self.raiz), str(caso)[:80])
        (self.raiz / "narrativa.json").write_bytes(b"\xff\xfe\x00")
        self.assertIsNone(narrativa.ler(ID, self.raiz))

    def test_variacoes(self):
        def arquivo(v):
            return {"disciplina": ID, "etapas": {"1": {"variacoes": v}}}
        quatro = {"leitura": " a ", "conceito": "b", "sequencia": "c", "avancado": "d"}
        for bom, lido in ((quatro, dict(quatro, leitura="a")), ({"avancado": "d"}, {"avancado": "d"}), ({}, {}), (None, {})):
            self.gravar(arquivo(bom))
            self.assertEqual(narrativa.ler(ID, self.raiz)["etapas"]["1"]["variacoes"], lido, bom)
        casos = [{"outra": "x"}, {"leitura": "a", "Leitura": "b"}, {"leitura": ""}, {"leitura": "  "}, {"leitura": None},
                 {"leitura": 3}, {"leitura": ["a"]}, {"leitura": "a", "gabarito": "b"}, {"leitura": {"resposta": "a"}},
                 ["a"], "a", {"leitura": "x" * narrativa.TAMANHO_MAX}]
        for caso in casos:
            self.gravar(arquivo(caso))
            self.assertIsNone(narrativa.ler(ID, self.raiz), str(caso)[:80])

    def test_id_obrigatorio_e_unico_no_arquivo(self):
        def arquivo(*etapas):
            return {"disciplina": ID, "etapas": {str(e): {"perguntas": p} for e, p in enumerate(etapas, 1)}}
        um, dois = {"id": "LT-E1-Q1", "texto": "t"}, {"id": "LT-PORTAO-Q2", "texto": "u"}
        self.gravar(arquivo([um], [dois]))
        self.assertIsNotNone(narrativa.ler(ID, self.raiz))
        casos = [arquivo(["só o texto"]), arquivo([{"texto": "t"}]), arquivo([dict(um, id="")]), arquivo([dict(um, id=3)]),
                 arquivo([dict(um, id="pergunta um")]), arquivo([dict(um, id="LT-E1-Q1 (a)")]),
                 arquivo([um, dict(dois, id=um["id"])]), arquivo([um], [dict(dois, id=um["id"])])]
        for caso in casos:
            self.gravar(caso)
            self.assertIsNone(narrativa.ler(ID, self.raiz), caso)

    def test_chave_de_resposta_recusa_o_arquivo_inteiro(self):
        for chave in ("resposta", "Respostas", "gabarito", "correta", "alternativa_correta", "aceitas", "certa",
                      "respostaCerta", "solução", "critério", "answer"):
            ruim = json.loads(json.dumps(FICTICIO))
            ruim["etapas"]["1"]["perguntas"][0][chave] = "um pato"
            self.gravar(ruim)
            self.assertIsNone(narrativa.ler(ID, self.raiz), chave)
        self.gravar(dict(FICTICIO, problemas={"j1": {"gabarito": []}}))
        self.assertIsNone(narrativa.ler(ID, self.raiz))
        # a chave repetida, que o JSON descartaria, continua no arquivo publico: tambem recusa
        self.gravar(json.dumps(FICTICIO)[:-1] + ', "x": {"resposta": "a"}, "x": 1}')
        self.assertIsNone(narrativa.ler(ID, self.raiz))

    def test_link_para_fora_da_disciplina(self):
        fora = self.tmp / "fora.json"
        fora.write_text(json.dumps(FICTICIO), encoding="utf-8")
        (self.raiz / "narrativa.json").symlink_to(fora)
        self.assertIsNone(narrativa.ler(ID, self.raiz))


class Servidor(Ambiente):
    def setUp(self):
        super().setUp()
        self.gravar(FICTICIO)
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
        dados = json.loads(r.read())
        c.close()
        return r.status, dados

    def conferir(self, **parametros):
        st, s = self.pedir("POST", "/api/sessoes", {"tipo": "comando", "disciplina": ID, "alvo": "conferir", "parametros": parametros})
        self.assertEqual(st, 201, s)
        sessao = self.srv.central._sessoes[s["id"]]
        for _ in range(100):
            if not sessao.viva:
                return sessao.codigo
            time.sleep(0.05)
        self.fail("o conferir nao terminou")

    def etapa(self, e="1"):
        st, n = self.pedir("GET", "/api/disciplinas/%s/narrativa" % ID)
        self.assertEqual(st, 200)
        return next(x for x in n["etapas"] if x["e"] == e)

    def passa(self, e="1"):
        (self.raiz / "feito").mkdir(exist_ok=True)
        (self.raiz / "feito" / e).write_text("ok", encoding="utf-8")

    def test_perguntas_so_depois_que_o_conferir_passa_sem_cadastro(self):
        um = self.etapa()
        self.assertEqual((um["roteiro"], um["total"], um["liberada"], um["perguntas"]), ("trilha/1/README.md", 2, False, []))
        self.assertNotEqual(self.conferir(e="1"), 0)
        self.assertFalse(self.etapa()["liberada"])
        self.passa()
        self.assertEqual(self.conferir(e="1"), 0)
        um = self.etapa()
        self.assertTrue(um["liberada"])
        self.assertEqual(len(um["perguntas"]), 2)
        self.assertFalse(self.etapa("2")["liberada"])

    def escolher(self, e, variacao):
        return self.pedir("POST", "/api/disciplinas/%s/narrativa" % ID, {"e": e, "variacao": variacao})[0]

    def guardadas(self):
        return estado.ler()["disciplinas"].get(ID, {}).get("variacoes")

    def test_escolha_so_na_etapa_feita_e_fica_guardada(self):
        um = self.etapa()
        self.assertEqual((um["tem_variacoes"], um["variacoes"], um["variacao"], um["pedaco"]), (True, {}, "", ""))
        self.assertEqual(self.escolher("1", "leitura"), 409)   # ainda nao esta feita
        self.passa()
        self.assertEqual(self.conferir(e="1"), 0)
        self.assertEqual(sorted(self.etapa()["variacoes"]), ["conceito", "leitura"])
        self.assertEqual(self.escolher("1", "outra"), 409)
        self.assertEqual(self.escolher("9", "leitura"), 409)
        self.assertIsNone(self.guardadas())
        self.assertEqual(self.escolher("1", "leitura"), 200)
        um = self.etapa()
        self.assertEqual((um["variacao"], um["pedaco"]), ("leitura", "O pato releu a placa."))
        self.assertEqual(self.escolher("1", "sequencia"), 200)   # muda a resposta; o arquivo nao tem esse pedaco
        um = self.etapa()
        self.assertEqual((um["variacao"], um["pedaco"]), ("sequencia", ""))
        self.assertEqual(self.guardadas(), {"1": "sequencia"})

    def test_etapa_sem_variacoes_nao_aceita_escolha(self):
        self.passa("2")
        self.assertEqual(self.conferir(e="2"), 0)   # sem perguntas nem variacoes: nem anota
        self.assertNotIn("certas", estado.ler()["disciplinas"].get(ID, {}))
        self.assertEqual(self.escolher("2", "leitura"), 409)

    def test_etapa_so_com_variacoes_tambem_abre(self):
        self.passa("3")
        self.assertEqual(self.conferir(e="3"), 0)
        self.assertEqual(self.escolher("3", "avancado"), 200)
        self.assertEqual(self.etapa("3")["pedaco"], "O pato subiu voando.")

    def test_o_pedaco_nao_some_com_o_cadastro(self):
        self.passa()
        self.assertEqual(self.conferir(e="1"), 0)
        self.assertEqual(self.escolher("1", "conceito"), 200)
        trabalho.cadastrar("Pato de Teste", "pato@teste.invalid")
        um = self.etapa()
        # a etapa volta a fechar (o Meu trabalho ainda nao a conta), mas o pedaco que ele recebeu continua dele
        self.assertEqual((um["liberada"], um["variacoes"], um["pedaco"]), (False, {}, "O pato entendeu a luz."))
        self.assertEqual(um["nome"], "A lanterna")
        self.assertEqual(self.etapa("3")["nome"], "A tabela de treino")   # sem titulo na historia, o da etapa

    def test_chamado_nao_libera_a_etapa(self):
        (self.raiz / "solucao").mkdir()
        (self.raiz / "solucao" / "j1").write_text("ok", encoding="utf-8")
        self.assertEqual(self.conferir(e="1", c="j1"), 0)
        self.assertFalse(self.etapa()["liberada"])

    def test_com_cadastro_vale_o_que_o_meu_trabalho_conta(self):
        self.passa()
        self.assertEqual(self.conferir(e="1"), 0)                 # sem cadastro: a anotacao da tela abre
        self.assertTrue(self.etapa()["liberada"])
        trabalho.cadastrar("Pato de Teste", "pato@teste.invalid")
        self.assertFalse(self.etapa()["liberada"])                # o Meu trabalho ainda nao conta a etapa
        self.assertFalse(trabalho.painel(self.d, self.raiz)["etapas"][0]["certo_em"])
        trabalho.registrar_conferencia(self.d, self.raiz, e="1", certo=True)   # conferido antes de a historia existir
        self.assertTrue(self.etapa()["liberada"])

    def test_com_cadastro_o_conferir_nao_cria_outro_registro(self):
        trabalho.cadastrar("Pato de Teste", "pato@teste.invalid")
        self.passa()
        self.assertEqual(self.conferir(e="1"), 0)
        self.assertTrue(self.etapa()["liberada"])
        self.assertNotIn("certas", estado.ler()["disciplinas"].get(ID, {}))

    def test_evento_do_fim_leva_o_roteiro_das_perguntas(self):
        trabalho.cadastrar("Pato de Teste", "pato@teste.invalid")
        self.passa()
        fila = self.srv.central.ouvir()
        self.assertEqual(self.conferir(e="1"), 0)
        while True:
            evento = fila.get(timeout=5)
            if evento["t"] == "fim":
                break
        self.assertEqual(evento["trabalho"]["perguntas"], "trilha/1/README.md")


class Site(Ambiente):
    def gerar(self):
        trabalho.cadastrar("Pato de Teste", "pato@teste.invalid")
        trabalho.registrar_conferencia(self.d, self.raiz, e="1", certo=True)
        estado.escolher_variacao(ID, "1", "leitura")
        saida = self.tmp / "site"
        site.gerar(saida, self.tmp / "casa")
        inicio = json.loads((saida / "dados" / "inicio.json").read_text(encoding="utf-8"))
        return saida, next(x for x in inicio["disciplinas"] if x["id"] == ID)

    def test_historia_vai_perguntas_nao(self):
        self.gravar(FICTICIO)
        saida, item = self.gerar()
        self.assertTrue(item["narrativa"])
        texto = (saida / "dados" / "narrativa" / (ID + ".json")).read_text(encoding="utf-8")
        self.assertIn("Era uma vez um farol", texto)
        self.assertNotIn("Quem morava", texto)
        self.assertEqual(list(saida.rglob("narrativa.json*")), [])
        self.assertNotIn("O pato", texto)   # nem as variacoes, nem a escolha de quem gerou o site
        etapas = json.loads(texto)["etapas"]
        self.assertEqual([(x["liberada"], x["tem_variacoes"], x["variacao"]) for x in etapas], [(False, False, "")] * 3)

    def test_arquivo_com_resposta_nao_vai_para_o_site(self):
        self.gravar(dict(FICTICIO, gabarito="um pato"))
        saida, item = self.gerar()
        self.assertNotIn("narrativa", item)
        self.assertFalse((saida / "dados" / "narrativa").exists())
        self.assertEqual(list(saida.rglob("narrativa.json*")), [])

    def test_o_clone_do_site_traz_o_arquivo(self):
        origem = self.tmp / "origem"
        (origem / "outra").mkdir(parents=True)
        (origem / "narrativa.json").write_text("{}", encoding="utf-8")
        (origem / "outra" / "dados.json").write_text("{}", encoding="utf-8")
        for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-qm", "c"]):
            subprocess.run(["git", "-C", str(origem)] + args, check=True, capture_output=True)
        site.baixar({"disciplinas": [{"id": "x", "repo": origem.as_uri()}]}, self.tmp / "fontes")
        self.assertTrue((self.tmp / "fontes" / "x" / "narrativa.json").is_file())


if __name__ == "__main__":
    unittest.main()
