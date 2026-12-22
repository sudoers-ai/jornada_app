"""Os 3 cursos próprios da Jornada DBRE têm entrega no catálogo, como os demais, e contam no saldo do Mestre.

    python3 -m unittest tests.test_catalogo_dbre
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jornada import disciplinas, site, trabalho

# curso: (etapas que contam, teto em tokens)
DBRE = {
    "database_engineer": (9, 1925),
    "database_engineer_banco": (10, 1945),
    "system_design_banco": (9, 1925),
}

NOMES = {
    "database_engineer": "O banco que não pode cair",
    "database_engineer_banco": "O extrato que sumiu",
    "system_design_banco": "A transferência que precisa aguentar",
}


class CatalogoDBRE(unittest.TestCase):
    def setUp(self):
        self.cat = disciplinas.carregar_catalogo()
        self.disc = {d["id"]: d for d in self.cat["disciplinas"]}

    def test_toda_disciplina_da_trilha_dbre_tem_entrega(self):
        dbre = next(t for t in self.cat["trilhas"] if t["id"] == "dbre")
        self.assertTrue(set(DBRE) <= set(dbre["disciplinas"]))
        for cid in dbre["disciplinas"]:
            self.assertTrue((self.disc[cid].get("avaliacao") or {}).get("etapas"), cid)

    def test_etapas_que_contam_e_teto(self):
        situacao = {d["id"]: d for d in disciplinas.situacao(self.cat)}
        for cid, (etapas, teto) in DBRE.items():
            self.assertIn("avaliacao", self.disc[cid], cid)
            lista = self.disc[cid]["avaliacao"]["etapas"]
            self.assertEqual([e["e"] for e in lista], [str(n) for n in range(1, etapas + 1)], cid)
            self.assertEqual(trabalho.etapas_que_contam(self.disc[cid]["avaliacao"]), etapas, cid)
            self.assertEqual(situacao[cid]["tokens"], teto, cid)

    def test_vitrine_com_nome_sem_sigla_nem_modulo(self):
        # a sigla e o modulo destes cursos ainda nao foram decididos: nada inventado
        for cid in DBRE:
            d = self.disc[cid]
            self.assertTrue(d.get("jornada", {}).get("obstaculo"), cid)
            self.assertTrue(d["jornada"].get("promessa"), cid)
            self.assertEqual(d["jornada"].get("nome"), NOMES[cid], cid)
            self.assertNotIn("sigla", d, cid)
            self.assertNotIn("modulo", d, cid)

    def test_entram_na_lista_do_mestre(self):
        pin = site._mestre_cursos()
        for cid, (etapas, _) in DBRE.items():
            self.assertEqual(pin.get(cid), etapas, cid)


if __name__ == "__main__":
    unittest.main()
