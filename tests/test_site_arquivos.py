"""Os arquivos que os roteiros citam (dados, configuração, scripts de banco) vão para o site.

    python3 -m unittest tests.test_site_arquivos

Sem eles, o link do roteiro abre «Este arquivo não existe na disciplina» no site.
"""
import fnmatch
import tempfile
import unittest
from pathlib import Path

from jornada import site

MESTRE = {
    "aluno": {"nome": "Mestre de Teste", "brasao": {"emblema": 0, "cor": 0},
              "desde": "2026-02-01T10:00:00", "codigo": "LIGA-BBD501"},
    "certificados": [], "resiliencia": 0,
}

# um arquivo de cada tipo que algum roteiro liga
CITADOS = ["liga.versao", "infra/inputrc", "precos/precos.csv", "mongodb/consultas.js",
           "neo4j/consultas.cypher", "debezium/clientes.json", "diagramas/mapa.drawio"]


class ArquivosCitadosTest(unittest.TestCase):
    def test_o_clone_do_site_traz_os_arquivos_citados(self):
        faltam = [c for c in CITADOS
                  if not any(fnmatch.fnmatch(c.rsplit("/", 1)[-1], p) for p in site.PADROES)]
        self.assertEqual(faltam, [])

    def test_o_site_grava_a_pagina_de_cada_arquivo_citado(self):
        with tempfile.TemporaryDirectory(prefix="citados-") as d:
            saida, fontes = Path(d) / "site", Path(d) / "fontes"
            curso = fontes / "jornada_sql_do_zero"
            for rel in ["README.md"] + CITADOS:
                (curso / rel).parent.mkdir(parents=True, exist_ok=True)
                (curso / rel).write_text("x=1\n", encoding="utf-8")
            site.gerar(saida, fontes, MESTRE, None)
            docs = saida / "dados" / "doc" / "jornada_sql_do_zero"
            self.assertEqual([c for c in CITADOS if not (docs / (c + ".json")).is_file()], [])


if __name__ == "__main__":
    unittest.main()
