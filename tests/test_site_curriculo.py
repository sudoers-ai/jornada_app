"""O resumo do currículo (LinkedIn) na vitrine do Mestre: campo opcional "curriculo" do mestre.json.

    python3 -m unittest tests.test_site_curriculo

Com o campo, ele vai para dados/trabalho.json (o app o desenha na tela de certificados do site do Mestre);
sem o campo, nada aparece. É uma leitura do currículo, não uma medição da Jornada.
"""
import json
import tempfile
import unittest
from pathlib import Path

from jornada import site

MESTRE = {
    "aluno": {"nome": "Mestre de Teste", "brasao": {"emblema": 0, "cor": 0},
              "desde": "2026-02-01T10:00:00", "codigo": "LIGA-BBD501"},
    "certificados": [{"disciplina": "mestre_dos_dados", "titulo": "Mestre dos Dados", "etapas": 0,
                      "feitas": 0, "estado": "emitido", "dia": "2026-12-16", "mestre": True,
                      "token": "CERT-BBD501-7ZZZ-W2QB-26W"}],
    "resiliencia": 0,
}

CURRICULO = {
    "fonte": "LinkedIn",
    "link": "https://www.linkedin.com/in/aquinovale/",
    "nota": "Leitura do currículo no LinkedIn, não medição da Jornada.",
    "jornadas": [
        {"perfil": "Fundamentos (SQL, Python e Git)", "nivel": "Sênior", "evidencias": ""},
        {"perfil": "DBRE", "nivel": "Sênior", "evidencias": "DBA PostgreSQL desde 2011."},
    ],
    "alem": [{"tema": "Ensino e liderança", "evidencias": "mais de 4.000 alunos."}],
}


def _gerar(mestre):
    with tempfile.TemporaryDirectory(prefix="curriculo-") as d:
        saida = Path(d) / "site"
        fontes = Path(d) / "fontes"
        fontes.mkdir()
        site.gerar(saida, fontes, mestre, None)
        return json.loads((saida / "dados" / "trabalho.json").read_text(encoding="utf-8"))


class CurriculoTest(unittest.TestCase):
    def test_com_o_campo_aparece(self):
        mestre = dict(MESTRE, curriculo=CURRICULO)
        trab = _gerar(mestre)
        self.assertIn("curriculo", trab)
        self.assertEqual(trab["curriculo"]["link"], "https://www.linkedin.com/in/aquinovale/")
        perfis = {j["perfil"]: j["nivel"] for j in trab["curriculo"]["jornadas"]}
        self.assertEqual(perfis["DBRE"], "Sênior")
        self.assertEqual(trab["curriculo"]["alem"][0]["tema"], "Ensino e liderança")

    def test_sem_o_campo_nao_aparece(self):
        trab = _gerar(dict(MESTRE))
        self.assertNotIn("curriculo", trab)

    def test_fork_de_heroi_nao_leva_curriculo(self):
        # a página de um fork (Herói) nunca publica o currículo do Mestre
        heroi = {"nome": "Capitão Manza", "titulo": "Guardião Sênior", "frase": "oi",
                 "brasao": {"emblema": 5, "cor": 1}, "codigo": "LIGA-BBD501", "selo": "ABCD1234"}
        mestre = dict(MESTRE, curriculo=CURRICULO)
        with tempfile.TemporaryDirectory(prefix="curriculo-fork-") as d:
            saida = Path(d) / "site"
            fontes = Path(d) / "fontes"
            fontes.mkdir()
            site.gerar(saida, fontes, mestre, heroi)
            texto = (saida / "dados" / "trabalho.json").read_text(encoding="utf-8")
        self.assertNotIn("curriculo", json.loads(texto))
        self.assertNotIn("aquinovale", texto)


if __name__ == "__main__":
    unittest.main()
