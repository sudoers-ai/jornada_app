"""O modo Herói do gerador do site: o heroi.json de um fork vira a identidade na página inicial.

    python3 -m unittest tests.test_site_heroi

Confere a leitura e a validação do heroi.json (título da lista fechada, frase até 80, brasão, código e
selo) e que a página gerada injeta window.JORNADA_HEROI só quando há um Herói.
"""
import json
import tempfile
import unittest
from pathlib import Path

from jornada import disciplinas, site


def _arquivo(dados):
    f = Path(tempfile.mkdtemp(prefix="heroi-")) / "heroi.json"
    f.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return f


class HeroiTest(unittest.TestCase):
    def setUp(self):
        self.cat = disciplinas.carregar_catalogo()
        self.disciplina_titulo = self.cat["disciplinas"][0].get("titulo") or self.cat["disciplinas"][0]["id"]

    def test_carrega_e_normaliza(self):
        h = site.carregar_heroi(_arquivo({
            "nome": "A Fera", "titulo": "Mestre dos Dados", "frase": "a" * 80,
            "brasao": {"emblema": 4, "cor": 5}, "codigo": "liga-bbd501", "selo": "abcd1234"}), self.cat)
        self.assertEqual(h["nome"], "A Fera")
        self.assertEqual(h["titulo"], "Mestre dos Dados")
        self.assertEqual(h["brasao"], {"emblema": 4, "cor": 5})
        self.assertEqual(h["codigo"], "LIGA-BBD501")   # normaliza para maiúsculas
        self.assertEqual(h["selo"], "ABCD1234")

    def test_titulo_da_lista_fechada(self):
        # os títulos da Liga valem (não os nomes de disciplina)
        h = site.carregar_heroi(_arquivo({"nome": "Thalyra", "titulo": "Aspirante Sênior",
                                           "brasao": {"emblema": 0, "cor": 0}}), self.cat)
        self.assertEqual(h["titulo"], "Aspirante Sênior")
        self.assertIsNone(h["codigo"])
        self.assertIsNone(h["selo"])

    def test_titulo_com_o_nome_antigo_vira_aspirante(self):
        # um fork com o heroi.json de antes continua gerando, já com o nome atual
        for nivel in ("Iniciante", "Júnior", "Pleno", "Sênior"):
            h = site.carregar_heroi(_arquivo({"nome": "Thalyra", "titulo": "Guardião " + nivel,
                                               "brasao": {"emblema": 0, "cor": 0}}), self.cat)
            self.assertEqual(h["titulo"], "Aspirante " + nivel)

    def test_nome_de_disciplina_nao_e_titulo(self):
        # um nome de disciplina do catálogo NÃO é um título da Liga
        with self.assertRaises(SystemExit):
            site.carregar_heroi(_arquivo({"nome": "X Y", "titulo": self.disciplina_titulo,
                                          "brasao": {"emblema": 0, "cor": 0}}), self.cat)

    def test_frase_longa(self):
        with self.assertRaises(SystemExit):
            site.carregar_heroi(_arquivo({"nome": "X Y", "titulo": "Mestre dos Dados", "frase": "a" * 81,
                                          "brasao": {"emblema": 0, "cor": 0}}), self.cat)

    def test_codigo_invalido(self):
        with self.assertRaises(SystemExit):
            site.carregar_heroi(_arquivo({"nome": "X Y", "titulo": "Mestre dos Dados", "codigo": "LIGA-123",
                                          "brasao": {"emblema": 0, "cor": 0}}), self.cat)

    def test_brasao_fora_da_faixa(self):
        with self.assertRaises(SystemExit):
            site.carregar_heroi(_arquivo({"nome": "X Y", "titulo": "Mestre dos Dados",
                                          "brasao": {"emblema": 9, "cor": 0}}), self.cat)

    def test_pagina_injeta_heroi(self):
        heroi = {"nome": "Capitão Manza", "titulo": "Mestre dos Dados", "frase": "Prevê o bug antes dele nascer.",
                 "brasao": {"emblema": 5, "cor": 1}, "codigo": "LIGA-BBD501", "selo": "ABCD1234"}
        with tempfile.TemporaryDirectory(prefix="site-heroi-") as d:
            saida = Path(d) / "site"
            saida.mkdir()
            site._pagina(saida, heroi)
            html = (saida / "index.html").read_text(encoding="utf-8")
        self.assertIn("window.JORNADA_HEROI", html)
        self.assertIn("window.JORNADA_SITE", html)
        self.assertIn("Capitão Manza", html)

    def test_gerar_fork_nao_vaza_token_nem_nome(self):
        # a página de um fork não publica o token CERT- dos certificados do Mestre nem o nome do cadastro
        heroi = {"nome": "Capitão Manza", "titulo": "Aspirante Sênior", "frase": "oi",
                 "brasao": {"emblema": 5, "cor": 1}, "codigo": "LIGA-BBD501", "selo": "ABCD1234"}
        mestre = {"aluno": {"nome": "Nome Do Cadastro", "brasao": {"emblema": 0, "cor": 0},
                            "desde": "2026-02-01T10:00:00", "codigo": "LIGA-BBD501"},
                  "certificados": [{"disciplina": "mestre_dos_dados", "titulo": "Mestre dos Dados", "etapas": 0,
                                    "feitas": 0, "estado": "emitido", "dia": "2026-12-16", "mestre": True,
                                    "token": "CERT-BBD501-7ZZZ-W2QB-26W"}],
                  "resiliencia": 0}
        with tempfile.TemporaryDirectory(prefix="fork-") as d:
            saida = Path(d) / "site"
            fontes = Path(d) / "fontes"
            fontes.mkdir()
            site.gerar(saida, fontes, mestre, heroi)
            trab = (saida / "dados" / "trabalho.json").read_text(encoding="utf-8")
            inicio = (saida / "dados" / "inicio.json").read_text(encoding="utf-8")
        self.assertNotIn("CERT-", trab)              # o token do Mestre não vai para o fork
        self.assertNotIn("Nome Do Cadastro", trab)   # nem o nome do cadastro
        self.assertNotIn("Nome Do Cadastro", inicio)
        self.assertIn("Capitão Manza", inicio)       # a página mostra o nome de herói

    def test_pagina_sem_heroi(self):
        with tempfile.TemporaryDirectory(prefix="site-mestre-") as d:
            saida = Path(d) / "site"
            saida.mkdir()
            site._pagina(saida)
            html = (saida / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("JORNADA_HEROI", html)
        self.assertIn("window.JORNADA_SITE", html)


if __name__ == "__main__":
    unittest.main()
