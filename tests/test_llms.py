"""O llms.txt do site: o resumo da Jornada para as IAs que um aluno chama para ajudar."""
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


if __name__ == "__main__":
    unittest.main()
