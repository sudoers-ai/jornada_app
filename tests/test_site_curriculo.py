"""O resumo do currículo (LinkedIn) na vitrine do Mestre: campo opcional "curriculo" do mestre.json.

    python3 -m unittest tests.test_site_curriculo

Com o campo, ele vai para dados/trabalho.json (o app o desenha na tela de certificados do site do Mestre);
sem o campo, nada aparece. É uma leitura do currículo, não uma medição da Jornada.
"""
import json
import os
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
        heroi = {"nome": "Capitão Manza", "titulo": "Aspirante Sênior", "frase": "oi",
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


class CurriculoFiltroTest(unittest.TestCase):
    """O site só publica as chaves conhecidas do currículo, nunca e-mail nem telefone, e o link só se for https://."""

    def test_so_as_chaves_conhecidas(self):
        cur = dict(CURRICULO, telefone="11 90000-0000", email="x@y.com",
                   jornadas=[{"perfil": "DBRE", "nivel": "Sênior", "evidencias": "ok", "interno": "não publicar"}])
        pub = site._curriculo_publico(cur)
        self.assertEqual(set(pub), {"fonte", "link", "nota", "jornadas", "alem"})
        self.assertEqual(set(pub["jornadas"][0]), {"perfil", "nivel", "evidencias"})

    def test_link_so_https(self):
        self.assertNotIn("link", site._curriculo_publico(dict(CURRICULO, link="javascript:alert(1)")))
        self.assertNotIn("link", site._curriculo_publico(dict(CURRICULO, link="http://sem-tls.example")))
        self.assertIn("link", site._curriculo_publico(dict(CURRICULO, link="https://exemplo.test/perfil")))

    def test_recusa_email(self):
        cur = dict(CURRICULO, nota="Fale comigo em contato@exemplo.com.")
        with self.assertRaises(SystemExit):
            site._curriculo_publico(cur)

    def test_recusa_telefone(self):
        cur = dict(CURRICULO, alem=[{"tema": "Contato", "evidencias": "ligue para +55 11 98888-7777."}])
        with self.assertRaises(SystemExit):
            site._curriculo_publico(cur)

    def test_datas_e_numeros_curtos_passam(self):
        # anos e numeros pequenos (ex.: "desde 2011", "4.000 alunos") nao sao telefone
        self.assertFalse(site._parece_contato("DBA PostgreSQL desde 2011, mais de 4.000 alunos."))

    def test_gerar_recusa_curriculo_com_contato(self):
        mestre = dict(MESTRE, curriculo=dict(CURRICULO, nota="meu zap: 11 98888-7777"))
        with self.assertRaises(SystemExit):
            _gerar(mestre)


class ExportarMestreTest(unittest.TestCase):
    """--exportar-mestre preserva o campo curriculo que já existe no destino, sem nunca inventá-lo."""

    def setUp(self):
        from jornada import trabalho
        self._antes_cfg = os.environ.get("JORNADA_CONFIG")
        self._dir = tempfile.mkdtemp(prefix="exportar-mestre-")
        os.environ["JORNADA_CONFIG"] = str(Path(self._dir) / "cfg")
        trabalho.cadastrar("Mestre de Teste", "mestre.teste@email.com")

    def tearDown(self):
        if self._antes_cfg is None:
            os.environ.pop("JORNADA_CONFIG", None)
        else:
            os.environ["JORNADA_CONFIG"] = self._antes_cfg

    def test_preserva_curriculo_do_destino(self):
        destino = Path(self._dir) / "mestre.json"
        destino.write_text(json.dumps({"aluno": {}, "curriculo": CURRICULO}, ensure_ascii=False), encoding="utf-8")
        dados = site.exportar_mestre(destino=str(destino))
        self.assertEqual(dados.get("curriculo"), CURRICULO)
        self.assertLessEqual({"aluno", "certificados", "resiliencia", "pergaminho"}, set(dados))

    def test_sem_destino_nao_inventa(self):
        self.assertNotIn("curriculo", site.exportar_mestre())
        destino = Path(self._dir) / "novo.json"   # destino que ainda nao existe
        self.assertNotIn("curriculo", site.exportar_mestre(destino=str(destino)))

    def test_destino_sem_curriculo_nao_inventa(self):
        destino = Path(self._dir) / "sem.json"
        destino.write_text(json.dumps({"aluno": {}, "certificados": []}), encoding="utf-8")
        self.assertNotIn("curriculo", site.exportar_mestre(destino=str(destino)))

    def test_exportacao_de_heroi_nao_leva_curriculo(self):
        destino = Path(self._dir) / "heroi.json"
        destino.write_text(json.dumps({"curriculo": CURRICULO}, ensure_ascii=False), encoding="utf-8")
        self.assertNotIn("curriculo", site.exportar_mestre(sem_identidade=True, destino=str(destino)))


if __name__ == "__main__":
    unittest.main()
