"""A prova «aluno no Windows sem Docker» (.github/workflows/aluno-windows.yml): o que dá para conferir sem runner."""
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PROVA = RAIZ / "tests" / "aluno_windows"


def ler(*partes):
    return RAIZ.joinpath(*partes).read_text(encoding="utf-8")


class AlunoNoWindows(unittest.TestCase):
    def test_um_curso_por_familia_publico_e_do_catalogo(self):
        familias = re.search(r'^FAMILIAS="([^"]+)"$', (PROVA / "aluno.sh").read_text(encoding="utf-8"), re.M)
        cursos = {d["id"]: d for d in json.loads(ler("catalogo.json"))["disciplinas"]}
        self.assertEqual(len(familias.group(1).split()), 5)
        for c in familias.group(1).split():
            self.assertEqual(cursos[c]["repo"], "https://github.com/sudoers-ai/%s.git" % c)
            self.assertIsNot(cursos[c].get("docker"), False, c)

    def test_nao_usa_solucao(self):
        for arq in sorted(PROVA.iterdir()):
            self.assertIsNone(re.search(r"SOLUCOES|solucoes/|testar-com-solucao|testar-cenarios|gabarito",
                                        arq.read_text(encoding="utf-8")), arq.name)

    def test_roda_quando_a_prova_ou_o_catalogo_mudam(self):
        texto = ler(".github", "workflows", "aluno-windows.yml")
        self.assertIn("workflow_dispatch:", texto)
        for caminho in ("catalogo.json", "tests/aluno_windows/**", ".github/actions/ubuntu-wsl/**",
                        ".github/workflows/aluno-windows.yml"):
            self.assertEqual(texto.count("      - %s\n" % caminho), 2, caminho)  # pull_request e push

    def test_o_caminho_do_wsl_e_um_so(self):
        for wf in ("testes.yml", "aluno-windows.yml"):
            texto = ler(".github", "workflows", wf)
            self.assertIn("uses: ./.github/actions/ubuntu-wsl", texto, wf)
            self.assertNotIn("Vampire/setup-wsl", texto, wf)


if __name__ == "__main__":
    unittest.main()
