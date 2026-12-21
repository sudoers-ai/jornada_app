"""O site publicado: todo arquivo que o index puxa e todo JSON que o app.js busca leva ?v=<carimbo da geracao>."""
import re
import tempfile
import unittest
from pathlib import Path

from jornada import caminhos, site


class Versao(unittest.TestCase):
    def test_index_do_site_versiona_o_que_puxa(self):
        with tempfile.TemporaryDirectory() as t:
            site._pagina(Path(t))
            html = (Path(t) / "index.html").read_text(encoding="utf-8")
        v = re.search(r'"v": "(\d{14})"', html).group(1)
        for ref in ("logo.jpg", "vendor/xterm.css", "app.css", "vendor/marked.umd.js", "vendor/purify.min.js",
                    "vendor/xterm.js", "vendor/addon-fit.js", "app.js"):
            self.assertIn('"%s?v=%s"' % (ref, v), html, ref)
        # nada local escapou sem versao
        soltos = [m for m in re.findall(r'(?:href|src)="([^"]+)"', html) if not m.startswith(("#", "http")) and "?v=" not in m and m != "llms.txt"]
        self.assertEqual(soltos, [])

    def test_appjs_do_site_busca_os_json_com_a_versao(self):
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("const versao = (arq) => (SITE && SITE.v ?", js)
        self.assertIn("fetch(versao(arq))", js)
        self.assertIn("versao('mapa_em_breve.json')", js)
        self.assertIn("versao('como_funciona.md')", js)

    def test_app_local_nao_muda(self):
        html = (caminhos.WEB / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("?v=", html)


if __name__ == "__main__":
    unittest.main()
