"""As moedas do Mestre no site (tela #/moedas, modo site): a divisao por nivel sai da tabela do
trabalho.py (nao mais dos pesos da nota), e as perguntas do Cogno entram somadas no teto do nivel.

    python3 -m unittest tests.test_site_moedas_mestre

Numeros do dono (perguntas a 1 por nivel hoje): Modelagem 110/140/455/1.140 = 1.845 e
Machine Learning 230/140/455/1.140 = 1.965; a base das disciplinas com entrega soma 16.905 e os
os 23 cursos da Fase 3 foram liberados no catalogo (trancados pelo Cogno no app do aluno), entao o Mapa
nao tem mais "em breve" e o saldo sai so da lista fixa (mestre_cursos.json): 36 cursos, 67.940. O Mestre
fica sempre no maximo (todas as etapas que contam, os 9 chamados e a pergunta no teto) e com todas as
insignias ganhas, mesmo as de trilha cuja jornada tem disciplina trancada pelo Cogno (Fase 3).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jornada import disciplinas, site, trabalho

NIVEIS = (("iniciante", "Iniciante"), ("junior", "Júnior"), ("pleno", "Pleno"), ("senior", "Sênior"))


def _disc(id_, titulo, totais, maximo):
    # 'totais' sao os itens que contam por nivel; numa disciplina com etapas extra, o iniciante ja vem
    # liquido (o painel nao conta as extras). 'maximo' e o valor da base (sem perguntas), so para o
    # codigo antigo (pesos da nota) rodar no teste de regressao.
    niveis = [{"nivel": n, "nome": nome, "estado": "aberto", "feitos": 0, "total": t, "moedas": 0, "a_confirmar": 0}
              for (n, nome), t in zip(NIVEIS, totais)]
    return {"id": id_, "titulo": titulo, "saldo": 0, "a_confirmar": 0, "maximo": maximo,
            "atual": "senior", "niveis": niveis, "proximo": None}


def _base(totais):
    # a base (sem perguntas): iniciante x20 + 3 chamados de junior/pleno/senior pela tabela PADRAO
    return totais[0] * 20 + totais[1] * 40 + totais[2] * 140 + totais[3] * 360


def _mestre_com_tudo():
    # 9 disciplinas, cada uma com os 3 chamados de junior/pleno/senior; Machine Learning tem etapas extra
    # (13 no repo, 11 contam) e Modelagem tem 5 que contam. As 7 restantes somam a base que falta para 15.780.
    discs = [_disc("jornada_dados_ml", "Machine Learning", (11, 3, 3, 3), _base((11, 3, 3, 3))),
             _disc("jornada_dados_modelagem", "Modelagem", (5, 3, 3, 3), _base((5, 3, 3, 3)))]
    for k, inic in enumerate((6, 6, 6, 6, 6, 7, 7)):
        discs.append(_disc("outra_%d" % k, "Outra %d" % k, (inic, 3, 3, 3), _base((inic, 3, 3, 3))))
    return {"disciplinas": discs, "insignias": [], "missoes": {"feitas": [], "pontos": 0}, "resiliencia": 0}


class MoedasDoMestre(unittest.TestCase):
    def setUp(self):
        self.out = site._vitrine(_mestre_com_tudo(), {"nome": "Mestre"})
        self.por_id = {i["id"]: i for i in self.out["disciplinas"]}

    def _niveis(self, id_):
        return [n["moedas"] for n in self.por_id[id_]["niveis"]]

    def test_divisao_de_machine_learning_com_extras(self):
        # 11x20 + 3x40 + 3x140 + 3x360, mais 1 pergunta por nivel (10/20/35/60)
        self.assertEqual(self._niveis("jornada_dados_ml"), [230, 140, 455, 1140])
        self.assertEqual(self.por_id["jornada_dados_ml"]["saldo"], 1965)
        self.assertEqual(self.por_id["jornada_dados_ml"]["maximo"], 1965)

    def test_divisao_de_modelagem(self):
        self.assertEqual(self._niveis("jornada_dados_modelagem"), [110, 140, 455, 1140])
        self.assertEqual(self.por_id["jornada_dados_modelagem"]["saldo"], 1845)

    def test_cada_disciplina_fecha_no_proprio_total(self):
        for i in self.out["disciplinas"]:
            self.assertEqual(i["saldo"], i["maximo"])
            self.assertEqual(i["maximo"], sum(n["moedas"] for n in i["niveis"]))

    def test_total_do_mestre(self):
        # os 23 foram liberados no catalogo: nao ha mais "em breve" no Mapa; o total sai da lista fixa e nunca encolhe
        em_breve = sum(b["valor"] for b in self.out["em_breve_mestre"])
        self.assertEqual(em_breve, 0)
        self.assertEqual(self.out["total"], 67940)
        self.assertGreaterEqual(self.out["total"], 62105)

    def test_valor_de_um_curso_em_breve_sai_da_tabela(self):
        # etapas x20 (iniciante) + 3 chamados de carreira (1.620) + 1 pergunta por nivel (125)
        self.assertEqual(site._valor_curso_em_breve(0), 1745)
        self.assertEqual(site._valor_curso_em_breve(5), 1845)   # Linux do zero
        self.assertEqual(site._valor_curso_em_breve(6), 1865)   # cursos de 6 etapas que contam
        self.assertEqual(site._valor_curso_em_breve(8), 1905)

    def test_em_breve_do_mestre_vazio_apos_liberar(self):
        # os 23 cursos da Fase 3 foram liberados no catalogo: o Mapa nao tem mais nenhum "em breve"
        self.assertEqual(site._cartoes_em_breve(), [])
        self.assertEqual(site._em_breve_mestre(set()), [])

    def test_uma_pergunta_por_nivel_fica_numa_constante(self):
        self.assertEqual(trabalho.PERGUNTAS_POR_NIVEL, 1)
        self.assertEqual([trabalho.PADRAO[n]["pergunta"] for n, _ in NIVEIS], [10, 20, 35, 60])


class MestreSempreNoMaximo(unittest.TestCase):
    def test_todas_as_insignias_ganhas_inclusive_trilha_da_fase3(self):
        # uma jornada cuja disciplina ainda nao fechou (Fase 3): na conta normal a insignia nao e ganha...
        jornadas = {"data_engineer": ["jornada_dados", "jornada_dados_cloud"]}
        crua = trabalho.insignias([], [], None, jornadas, set())
        de = next(i for i in crua if i["id"] == "data_engineer")
        self.assertFalse(de["ganhou"])  # fora do site, a insignia de trilha nao estaria ganha
        # ...mas o Mestre do site fica com tudo ganho, sem ninguem mexer no mestre.json
        out = site._vitrine({"disciplinas": [], "insignias": crua, "missoes": {}, "resiliencia": 0}, {"nome": "Mestre"})
        # tudo ganho, menos a que ainda nao abriu (Bilingue: "em breve" enquanto trabalho.BILINGUE_ABERTA for False)
        self.assertEqual([i["id"] for i in out["insignias"] if not i["ganhou"]], ["bilingue"])
        self.assertTrue(next(i for i in out["insignias"] if i["id"] == "bilingue")["em_breve"])
        ids = {i["id"] for i in out["insignias"]}
        self.assertIn("data_engineer", ids)
        self.assertIn("mestre_dados", ids)  # o titulo mais alto (Mestre dos Dados)
        self.assertEqual(out["nivel_brasao"], 3)


class ListaDoMestreNaoEncolhe(unittest.TestCase):
    def test_lista_cobre_catalogo_e_em_breve(self):
        # toda disciplina com entrega e todo curso em breve do Mapa precisam estar na lista, com etapas >= as atuais
        pin = site._mestre_cursos()
        cat = disciplinas.carregar_catalogo()
        ids_cat = {d["id"] for d in cat["disciplinas"]}
        for d in cat["disciplinas"]:
            if d.get("avaliacao"):
                self.assertIn(d["id"], pin, "disciplina com entrega fora da lista do Mestre: " + d["id"])
                self.assertGreaterEqual(pin[d["id"]], trabalho.etapas_que_contam(d["avaliacao"]), d["id"])
        for c in site._cartoes_em_breve():
            if c["id"] not in ids_cat:
                self.assertIn(c["id"], pin, "curso em breve fora da lista do Mestre: " + c["id"])
                self.assertGreaterEqual(pin[c["id"]], c["etapas"], c["id"])

    def test_total_fixo(self):
        total = sum(trabalho.maximo_por_etapas(e) for e in site._mestre_cursos().values())
        self.assertEqual(total, 67940)                 # 36 cursos; o saldo do Mestre nunca encolhe (>= 62.105)
        self.assertGreaterEqual(total, 62105)
        self.assertEqual(len(site._mestre_cursos()), 36)


if __name__ == "__main__":
    unittest.main()
