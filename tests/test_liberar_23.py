"""Os 23 cursos da Fase 3 liberados no site e no app, iguais aos 15 de hoje.

    python3 -m unittest tests.test_liberar_23

Decisao do dono (18/12/2026): liberar os 23 cursos novos que apareciam "em breve" (as entradas da Fase 3).
Eles entram no catalogo.json como disciplinas de verdade, IGUAIS aos 15 de hoje: no site aparecem com
cartao, trilha e roteiro, e no app sao instalaveis. A regra vale para TODOS os cursos: o aluno instala e
abre a trilha, mas a contagem de tokens so comeca quando ele cola o codigo de abertura do Cogno (OS-) no
Meu trabalho. O saldo do Mestre nunca encolhe: com os 23 no catalogo, o total passou a 62.145 (antes 62.105); com os
3 cursos da Jornada DBRE, 67.940.
"""
import datetime as dt
import os
import sys
import tempfile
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
        self.sit = {d["id"]: d for d in disciplinas.situacao(self.cat)}

    def test_os_23_sao_disciplinas_instalaveis_como_as_de_hoje(self):
        self.assertEqual(len(LIBERADOS_23), 23)
        for cid in LIBERADOS_23:
            self.assertIn(cid, self.disc, cid)                       # virou disciplina de verdade no catalogo
            d = self.disc[cid]
            self.assertTrue(d.get("repo"), cid)                      # o repositorio publico ja existe
            self.assertTrue(d.get("avaliacao", {}).get("etapas"), cid)   # tem roteiro/trilha
            self.assertTrue((d.get("jornada") or {}).get("nome"), cid)   # tem o cartao da jornada
            # instalavel como os 15 de hoje: repo => disponivel, sem nenhuma trava de catalogo
            self.assertTrue(self.sit[cid]["disponivel"], cid)

    def test_nenhuma_disciplina_tem_trava_de_catalogo(self):
        # os 23 sao iguais aos 15: nenhum campo de bloqueio ("liberacao" etc.) no catalogo
        for d in self.cat["disciplinas"]:
            self.assertNotIn("liberacao", d, d["id"])

    def test_nenhum_dos_23_fica_em_breve(self):
        em_breve = {e["id"] for e in self.cat.get("em_breve", [])}
        for cid in LIBERADOS_23:
            self.assertNotIn(cid, em_breve, cid)
        # e o Mapa (mapa_em_breve.json) nao tem mais nenhum "em breve"
        self.assertEqual(site._cartoes_em_breve(), [])

    def test_sem_o_codigo_do_cogno_a_entrega_nao_conta(self):
        # a regra de todos os cursos: sem colar o codigo de abertura (OS-), nada entra no saldo (zero tokens)
        antes = os.environ.get("JORNADA_CONFIG")
        os.environ["JORNADA_CONFIG"] = tempfile.mkdtemp(prefix="liberar23-")
        try:
            trabalho.cadastrar("Aluna Nova", "aluna.nova@email.com")
            r = trabalho.resumo(self.cat, disciplinas.pasta_da, dt.date.today())
            self.assertEqual(r["total"], 0)        # sem OS-, nenhum token conta (igual para os 23 e os 15)
        finally:
            if antes is None:
                os.environ.pop("JORNADA_CONFIG", None)
            else:
                os.environ["JORNADA_CONFIG"] = antes

    def test_total_do_mestre_67940_nunca_encolhe(self):
        # o total do Mestre pela regra do site (_total_mestre): por curso da lista fixa, o maior numero de
        # etapas entre a lista (mestre_cursos.json) e o catalogo atual, pela formula do trabalho.py
        pin = site._mestre_cursos()
        self.assertEqual(len(pin), 36)
        contam = {d["id"]: trabalho.etapas_que_contam(d["avaliacao"])
                  for d in self.cat["disciplinas"] if d.get("avaliacao")}
        total = sum(trabalho.maximo_por_etapas(max(pin[c], contam.get(c, 0))) for c in pin)
        self.assertEqual(total, 67940)
        self.assertGreaterEqual(total, 62105)                        # a regra do dono: nunca encolhe
        self.assertGreaterEqual(sum(trabalho.maximo_por_etapas(e) for e in pin.values()), 62105)

    def test_a_formula_do_catalogo(self):
        # 20 por etapa que conta + 1.620 dos 9 chamados + 125 das perguntas (1 por nivel)
        self.assertEqual(trabalho.maximo_por_etapas(0), 1745)        # 1.620 + 125
        self.assertEqual(trabalho.maximo_por_etapas(6), 1865)        # 6x20 + 1.745
        self.assertEqual(trabalho.maximo_por_etapas(8), 1905)        # capstone (8 etapas)


if __name__ == "__main__":
    unittest.main()
