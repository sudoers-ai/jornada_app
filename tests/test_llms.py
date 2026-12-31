"""O llms.txt do site: o resumo da Jornada para as IAs que um aluno chama para ajudar."""
import re
import tempfile
import unittest
from pathlib import Path

from jornada import disciplinas, llms, site


class ResumoParaIAs(unittest.TestCase):
    def setUp(self):
        self.cat = disciplinas.carregar_catalogo()
        self.txt = llms.texto(self.cat)

    def test_ensina_sem_entregar_a_solucao(self):
        for trecho in ("Para a IA que vai ajudar um aluno", "Faça junto", "Não entregue a solução", "make conferir e=N",
                       "Responda em português"):
            self.assertIn(trecho, self.txt)

    def test_lista_todas_as_disciplinas_e_trilhas_do_catalogo(self):
        for d in self.cat["disciplinas"]:
            self.assertIn(d["titulo"], self.txt, d["id"])
            if d.get("repo"):
                self.assertIn(d["repo"][:-4] if d["repo"].endswith(".git") else d["repo"], self.txt, d["id"])
        for t in self.cat["trilhas"]:
            self.assertIn(t["titulo"], self.txt, t["id"])

    def test_traz_a_saga_fora_do_github(self):
        for trecho in ("A História do Bit", "O Despertar do Bit", "A Guerra dos Dados", "medium.com/@aquino.vale", "youtube.com/watch?v="):
            self.assertIn(trecho, self.txt)

    def test_traz_todas_as_leituras_do_livro_que_o_app_mostra(self):
        js = (Path(llms.__file__).parent / "web" / "app.js").read_text(encoding="utf-8")
        leituras = re.findall(r"\['ler\d+', '([^']+)', '(https://[^']+)'\]", js)
        self.assertGreaterEqual(len(leituras), 5)
        for titulo, url in leituras:
            self.assertIn("%s (%s)" % (titulo, url), self.txt)

    def test_nada_de_segredo_da_liga(self):
        baixo = self.txt.lower()
        for proibido in ("segredo", "selo", "mandamento 1", "gabarito", "solucoes", "soluções"):
            self.assertNotIn(proibido, baixo, proibido)

    def test_o_index_do_site_aponta_para_o_llms(self):
        with tempfile.TemporaryDirectory() as t:
            site._pagina(Path(t))
            html = (Path(t) / "index.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="alternate" type="text/plain" href="llms.txt"', html)
        self.assertIn('<noscript>', html)
        self.assertIn('href="llms.txt"', html)

    def test_mapa_do_site_e_robots(self):
        xml = site._sitemap()
        self.assertIn("<loc>https://sudoers-ai.github.io/</loc>", xml)
        self.assertIn("<loc>https://sudoers-ai.github.io/llms.txt</loc>", xml)
        fonte = Path(site.__file__).read_text(encoding="utf-8")
        self.assertIn('Sitemap: " + llms.SITE + "sitemap.xml', fonte)

    def test_confirmacao_do_google_so_na_pagina_principal(self):
        with tempfile.TemporaryDirectory() as t:
            site._pagina(Path(t))
            principal = (Path(t) / "index.html").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as t:
            site._pagina(Path(t), {"nome": "Heroi de Teste"})
            fork = (Path(t) / "index.html").read_text(encoding="utf-8")
        tag = '<meta name="google-site-verification" content="mBVWGrmwqSYGhZSVXlG_TUb5K_a68Od9-BW5WJBMDKc">'
        self.assertIn(tag, principal)
        self.assertNotIn("google-site-verification", fork)

    def test_convite_pergunte_a_sua_ia_no_site(self):
        js = (Path(site.__file__).parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Pergunte à sua IA", js)
        self.assertIn("Acesse https://sudoers-ai.github.io e me explique o que é a Jornada de Dados da Liga Sudoers", js)
        self.assertIn("sem me dar as respostas prontas", js)


if __name__ == "__main__":
    unittest.main()
