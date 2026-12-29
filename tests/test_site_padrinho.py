"""O codigo do padrinho no cadastro do site: a forma AFIL-XXXX-XXXX do Cogno (22/12/2026), normalizada antes de copiar."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "jornada" / "web" / "app.js"


def _trecho() -> str:
    js = APP.read_text(encoding="utf-8")
    ini = js.index("  const PADRINHO_RE =")
    fim = js.index("\n  }\n", js.index("function normalizarPadrinho")) + 4
    return js[ini:fim]


@unittest.skipUnless(shutil.which("node"), "sem node nesta maquina")
class CodigoDoPadrinho(unittest.TestCase):
    def normalizar(self, *textos):
        prog = _trecho() + "\nconsole.log(JSON.stringify(%s.map(normalizarPadrinho)));" % json.dumps(list(textos))
        return json.loads(subprocess.run(["node", "-e", prog], check=True, capture_output=True, text=True).stdout)

    def test_aceita_e_regrava_na_forma_do_cogno(self):
        self.assertEqual(self.normalizar("AFIL-7K2M-9QXA", "afil 7k2m 9qxa", "afil7k2m9qxa", " AFIL-7K2M9QXA "),
                         ["AFIL-7K2M-9QXA"] * 4)

    def test_troca_as_letras_ambiguas(self):
        self.assertEqual(self.normalizar("afil-7k2m-9qlo", "AFIL-I0O1-2345"), ["AFIL-7K2M-9Q10", "AFIL-1001-2345"])

    def test_vazio_segue_e_codigo_de_heroi_antigo_passa(self):
        self.assertEqual(self.normalizar("", "   ", "LIGA-K7Q2M9"), ["", "", "LIGA-K7Q2M9"])

    def test_recusa_o_que_nao_tem_a_forma(self):
        self.assertEqual(self.normalizar("AFIL-123", "AFIL-7K2M-9QXU", "PADRINHO", "AFIL-7K2M-9QXA-1"), [None] * 4)


if __name__ == "__main__":
    unittest.main()
