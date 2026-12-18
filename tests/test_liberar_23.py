"""Os 23 cursos da Fase 3 liberados no site e trancados pelo Cogno no app.

    python3 -m unittest tests.test_liberar_23

Decisao do dono (18/12/2026): liberar JA no site estatico os 23 cursos novos que apareciam "em breve"
(as entradas da Fase 3). No site, cada um mostra o roteiro, a trilha e o cartao como os cursos de hoje,
e o Mestre os conta como concluidos. No app que o aluno instala (fora do modo SITE), os 23 ficam com
cadeado e o texto "Liberado com o codigo do Cogno", sem botao de instalar (campo "liberacao": "cogno").
O saldo do Mestre nunca encolhe: com os 23 no catalogo, o total e 62.145 (antes 62.105).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jornada import disciplinas, site, trabalho

# os 23 cursos da Fase 3 liberados agora (a 24a entrada do plano, o Linux do zero, ja era disciplina)
LIBERADOS_23 = [
    "jornada_dados_governanca", "jornada_dados_cloud", "jornada_dados_python", "jornada_dados_spark",
    "jornada_dados_lakehouse", "jornada_dados_ingestao", "jornada_dados_microsservicos",
    "jornada_dados_streaming", "jornada_dados_dataops", "jornada_dados_rag", "jornada_dados_capstone",
    "jornada_dados_ds_fundamentos", "jornada_dados_ds_escala", "jornada_dados_ds_cloud",
    "jornada_dados_ds_estatistica", "jornada_dados_ds_eda", "jornada_dados_ds_plataformas",
    "jornada_dados_ds_python", "jornada_dados_ds_deep_learning", "jornada_dados_ds_series_temporais",
    "jornada_dados_ds_ia_analytics", "jornada_dados_ds_storytelling", "jornada_dados_ds_capstone",
]


class Liberar23(unittest.TestCase):
    def setUp(self):
        self.cat = disciplinas.carregar_catalogo()
        self.disc = {d["id"]: d for d in self.cat["disciplinas"]}

    def test_os_23_sao_disciplinas_trancadas_pelo_cogno(self):
        self.assertEqual(len(LIBERADOS_23), 23)
        for cid in LIBERADOS_23:
            self.assertIn(cid, self.disc, cid)                       # virou disciplina de verdade no catalogo
            d = self.disc[cid]
            self.assertEqual(d.get("liberacao"), "cogno", cid)       # trancada pelo Cogno no app do aluno
            self.assertTrue(d.get("repo"), cid)                      # o repositorio publico ja existe
            self.assertTrue(d.get("avaliacao", {}).get("etapas"), cid)   # tem roteiro/trilha para o site
            self.assertTrue((d.get("jornada") or {}).get("nome"), cid)   # tem o cartao da jornada

    def test_nenhum_dos_23_fica_em_breve(self):
        em_breve = {e["id"] for e in self.cat.get("em_breve", [])}
        for cid in LIBERADOS_23:
            self.assertNotIn(cid, em_breve, cid)
        # e o Mapa (mapa_em_breve.json) nao tem mais nenhum "em breve"
        self.assertEqual(site._cartoes_em_breve(), [])

    def test_os_15_cursos_de_hoje_nao_mudam(self):
        # as 15 disciplinas de hoje nao ganham o cadeado do Cogno
        for d in self.cat["disciplinas"]:
            if d["id"] not in LIBERADOS_23:
                self.assertNotEqual(d.get("liberacao"), "cogno", d["id"])

    def test_total_do_mestre_62145_nunca_encolhe(self):
        # o total do Mestre pela regra do site (_total_mestre): por curso da lista fixa, o maior numero de
        # etapas entre a lista (mestre_cursos.json) e o catalogo atual, pela formula do trabalho.py
        pin = site._mestre_cursos()
        self.assertEqual(len(pin), 33)
        contam = {d["id"]: trabalho.etapas_que_contam(d["avaliacao"])
                  for d in self.cat["disciplinas"] if d.get("avaliacao")}
        total = sum(trabalho.maximo_por_etapas(max(pin[c], contam.get(c, 0))) for c in pin)
        self.assertEqual(total, 62145)
        self.assertGreaterEqual(total, 62105)                        # a regra do dono: nunca encolhe
        # o piso da lista fixa sozinho (sem o catalogo) tambem nao encolhe
        self.assertGreaterEqual(sum(trabalho.maximo_por_etapas(e) for e in pin.values()), 62105)

    def test_a_formula_do_catalogo(self):
        # 20 por etapa que conta + 1.620 dos 9 chamados + 125 das perguntas (1 por nivel)
        self.assertEqual(trabalho.maximo_por_etapas(0), 1745)        # 1.620 + 125
        self.assertEqual(trabalho.maximo_por_etapas(6), 1865)        # 6x20 + 1.745
        self.assertEqual(trabalho.maximo_por_etapas(8), 1905)        # capstone (8 etapas)


if __name__ == "__main__":
    unittest.main()
