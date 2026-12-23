"""A prova dos cursos como aluno (tests/curso_aluno.py e .github/workflows/cursos.yml), com um curso de mentira."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import curso_aluno as C  # noqa: E402
import disciplina_teste as D  # noqa: E402

CERCA = chr(96) * 3
RAIZ = Path(__file__).resolve().parent.parent


def _git(pasta, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@jornada.invalid"] + list(args), cwd=str(pasta), check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class CursoDeMentira(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="curso_aluno_teste_"))
        self.addCleanup(shutil.rmtree, str(self.t), True)

    def provar(self, readme="{c}bash\ngit clone {url}\ncd liga_teste\nmake ajuda\nmake subir\n{c}\n", muda=None, docker=False, abre=lambda u: C.OK):
        raiz = D.criar(self.t / "origem")
        (raiz / "README.md").write_text(readme.format(c=CERCA, url=raiz) + "[etapa](trilha/1/README.md) [site](https://a.b/c)\n", encoding="utf-8")
        mk = raiz / "Makefile"
        mk.write_text(mk.read_text(encoding="utf-8") + "subir: ## sobe\n\t@touch .no_ar\n", encoding="utf-8")
        if muda:
            muda(raiz)
        _git(raiz, "init", "-q")
        _git(raiz, "add", "-A")
        _git(raiz, "commit", "-q", "-m", "curso")
        d = {"id": D.ID, "repo": str(raiz), "docker": docker,
             "avaliacao": {"etapas": [{"e": e, "roteiro": "trilha/%s/README.md" % e} for e, _ in D.ETAPAS]}}
        casa = self.t / "casa"
        casa.mkdir()
        p = C.Prova(d, casa, abre_link=abre)
        return p.tudo(), p

    def situacao(self, p, item):
        return [s for i, s, _ in p.itens if i == item]

    def test_curso_bom(self):
        certo, p = self.provar()
        self.assertTrue(certo, p.tabela())
        self.assertEqual({s for _, s, _ in p.itens}, {C.OK}, p.tabela())
        self.assertEqual(len([i for i, _, _ in p.itens if "reprova sem trabalho" in i]), 3 + 9)
        self.assertEqual(p.passos, ["make subir"])
        self.assertTrue((p.pasta / ".no_ar").is_file())

    def test_etapa_que_passa_sem_trabalho_derruba(self):
        certo, p = self.provar(muda=lambda r: ((r / "feito").mkdir(), (r / "feito" / "2").write_text("6")))
        self.assertFalse(certo)
        self.assertEqual(self.situacao(p, "etapa 2 reprova sem trabalho"), [C.FALHOU])
        self.assertEqual(self.situacao(p, "etapa 1 reprova sem trabalho"), [C.OK])

    def test_conferencia_quebrada_nao_vale_como_reprovacao(self):
        def quebra(r):
            mk = r / "Makefile"
            mk.write_text(mk.read_text(encoding="utf-8").replace("Falta a etapa", "uso: make conferir e=N. Falta a etapa"), encoding="utf-8")
        certo, p = self.provar(muda=quebra)
        self.assertFalse(certo)  # «não provado» também derruba o job
        self.assertEqual({s for _, s, _ in p.itens}, {C.OK, C.NAO_PROVADO})
        self.assertEqual(self.situacao(p, "etapa 1 reprova sem trabalho"), [C.NAO_PROVADO])

    def test_site_que_barra_robo_avisa_e_nao_derruba(self):
        certo, p = self.provar(abre=lambda u: "aviso")
        self.assertTrue(certo, p.tabela())
        self.assertIn(("links da internet", "aviso", "barram robô, abra à mão: https://a.b/c"), p.itens)

    def test_bloqueio_que_vai_e_volta(self):
        def abre(*codigos):
            pedidos, esperas = [], []

            def abrir(pedido, timeout):
                pedidos.append(pedido)
                codigo = codigos[min(len(pedidos), len(codigos)) - 1]
                if codigo != 200:
                    raise C.urllib.error.HTTPError(pedido.full_url, codigo, "", {}, None)
                return mock.MagicMock()
            return C.abre("https://a.b/c", abrir, esperas.append), esperas
        self.assertEqual(abre(403, 429, 200), (C.OK, [5, 5]))
        self.assertEqual(abre(403), (C.AVISO, [5] * 5))
        self.assertEqual(abre(403, 404), (C.FALHOU, [5]))
        self.assertEqual([abre(c) for c in (404, 410, 500)], [(C.FALHOU, []), (C.FALHOU, []), (C.NAO_PROVADO, [])])

    def test_sem_passo_de_instalacao_nao_diz_que_instalou(self):
        certo, p = self.provar(readme="{c}bash\ngit clone {url}\nmake ajuda\n{c}\n")
        self.assertFalse(certo)
        self.assertEqual(self.situacao(p, "instala pelo README"), [C.NAO_PROVADO])
        self.assertEqual(self.situacao(p, "etapa 1 reprova sem trabalho"), [C.OK])

    def jornada(self, versao):
        app = self.t / "de" / "jornada_app"
        app.mkdir(parents=True)
        (app / "install.sh").write_text("mkdir -p ~/.local/bin && printf '#!/bin/sh\\n%s\\n' > ~/.local/bin/jornada && chmod +x ~/.local/bin/jornada\n" % versao)
        _git(app, "init", "-q")
        _git(app, "add", "-A")
        _git(app, "commit", "-q", "-m", "app")
        return self.provar(readme="{c}bash\ngit clone %s ~/.local/share/jornada\nbash ~/.local/share/jornada/install.sh\n{c}\n"
                                  "{c}bash\ngit clone {url}\n{c}\n" % app)

    def test_curso_que_ensina_a_instalar_a_jornada_instala_de_verdade(self):
        certo, p = self.jornada("echo 1.2")
        self.assertTrue(certo, p.tabela())
        self.assertEqual(self.situacao(p, "instala a Jornada pelo README"), [C.OK])
        self.assertTrue((p.casa / ".local" / "bin" / "jornada").is_file())

    def test_jornada_que_nao_responde_falha(self):
        certo, p = self.jornada("exit 1")
        self.assertFalse(certo)
        self.assertEqual(self.situacao(p, "instala a Jornada pelo README"), [C.FALHOU])

    def test_link_quebrado_e_readme_sem_clone(self):
        certo, p = self.provar(readme="1. {c}\n[x](nao/existe.md)\n".replace("{c}", chr(96) + "make subir" + chr(96)))
        self.assertFalse(certo)
        self.assertEqual(self.situacao(p, "links entre os arquivos"), [C.FALHOU])
        self.assertEqual(self.situacao(p, "git clone do README"), [C.NAO_PROVADO])
        self.assertEqual(p.passos, ["make subir"])

    def test_links_so_das_paginas_que_o_aluno_alcanca(self):
        (self.t / "docs").mkdir()
        (self.t / "README.md").write_text("[faq](docs/faq.md#a) [fora](https://a.b/c#d) `[x](nada.md)`\n", encoding="utf-8")
        (self.t / "docs" / "faq.md").write_text("[volta](../README.md) [some](some.md) [local](http://localhost:8080)\n", encoding="utf-8")
        (self.t / "terceiros.md").write_text("[y](tambem_some.md)\n", encoding="utf-8")
        self.assertEqual(C.links(self.t), (["docs/faq.md: some.md"], ["https://a.b/c"]))

    def test_curso_com_docker_que_nao_ensina_a_subir(self):
        certo, p = self.provar(readme="{c}bash\ngit clone {url}\nmake ajuda\n{c}\n", docker=True)
        self.assertFalse(certo)
        self.assertEqual(self.situacao(p, "instala pelo README"), [C.FALHOU])
        self.assertEqual(self.situacao(p, "reprova sem trabalho"), [C.NAO_PROVADO])


class Imagens(unittest.TestCase):
    """O Docker é de mentira: responde o que cada caso pede."""

    AQUI, OUTRO = "sha256:" + "a" * 64, "sha256:" + "b" * 64

    def situacao(self, imagens, instalacao=""):
        """imagens: {nome: (digest daqui, código e texto do registro)}"""
        p = C.Prova({"id": "x", "repo": "https://a.b/x"}, "/nao/existe")

        def rodar(comando, pasta=None, tempo=900):
            if " compose ps " in comando:
                return 0, "\n".join(imagens)
            aqui, registro = imagens[comando.split()[-1]]
            return (0, '["x@%s"]' % aqui) if "image inspect" in comando else registro
        with mock.patch.object(p, "rodar", rodar), mock.patch.object(C, "print", create=True):
            p.imagens(instalacao)
        return p.itens[0][1]

    def test_so_conta_a_que_veio_do_registro(self):
        liga, naotem, mudo = "ghcr.io/sudoers-ai/liga-x:1", (1, "ERROR: x: not found"), (1, "ERROR: i/o timeout")
        self.assertEqual(self.situacao({"postgres:16": (self.AQUI, (0, self.AQUI))}), C.OK)
        self.assertEqual(self.situacao({liga: (self.AQUI, (0, self.OUTRO))}), C.FALHOU)
        self.assertEqual(self.situacao({liga: (self.AQUI, naotem)}), C.FALHOU)
        self.assertEqual(self.situacao({liga: (self.AQUI, (0, self.OUTRO))}, "pull: toomanyrequests"), C.NAO_PROVADO)
        self.assertEqual(self.situacao({"postgres:16": (self.AQUI, mudo)}), C.NAO_PROVADO)
        self.assertEqual(self.situacao({"curso-app": (self.AQUI, naotem)}), C.NAO_PROVADO)
        self.assertEqual(self.situacao({"curso-app": (self.AQUI, naotem), "postgres:16": (self.AQUI, (0, self.AQUI))}), C.OK)
        self.assertEqual(self.situacao({}), C.NAO_PROVADO)


class Matriz(unittest.TestCase):
    def test_fora_do_github_actions_nao_mexe_no_docker_de_ninguem(self):
        t = tempfile.mkdtemp(prefix="curso_aluno_teste_")
        self.addCleanup(shutil.rmtree, t, True)
        for amb in ({"CI": "true"}, {"CI": "true", "RUNNER_TEMP": t}, {"CI": "true", "GITHUB_ACTIONS": "true"},
                    {"GITHUB_ACTIONS": "true", "RUNNER_TEMP": "/nao/existe"}):
            limpo = {k: v for k, v in os.environ.items() if k not in ("CI", "GITHUB_ACTIONS", "RUNNER_TEMP", "GITHUB_STEP_SUMMARY")}
            with mock.patch.dict(os.environ, dict(limpo, **amb), clear=True), mock.patch.object(C.Prova, "rodar", return_value=(1, "")) as rodar, \
                    mock.patch.object(C, "print", create=True):
                self.assertEqual(C.main(["provar", "jornada_dados_ml"]), 2, amb)
            rodar.assert_not_called()

    def test_down_v_so_na_pasta_temporaria_do_github(self):
        t = tempfile.mkdtemp(prefix="curso_aluno_teste_")
        self.addCleanup(shutil.rmtree, t, True)
        for troca, desce in ({}, True), ({"GITHUB_ACTIONS": ""}, False), ({"RUNNER_TEMP": "/outra"}, False):
            def tudo(p):
                p.pasta.mkdir()
                os.environ.update(troca)  # mesmo se o ambiente mudar no meio, o down -v confere de novo
                return True
            amb = {"GITHUB_ACTIONS": "true", "RUNNER_TEMP": t, "GITHUB_STEP_SUMMARY": ""}
            with mock.patch.dict(os.environ, amb), mock.patch.object(C.Prova, "tudo", tudo), mock.patch.object(C.Prova, "rodar") as rodar:
                self.assertEqual(C.main(["provar", "jornada_dados_ml"]), 0)
            self.assertEqual(any("down -v" in str(c) for c in rodar.call_args_list), desce, troca)

    def test_lista_do_catalogo(self):
        cat = json.loads((RAIZ / "catalogo.json").read_text(encoding="utf-8"))
        self.assertEqual(C.lista([""]), [d["id"] for d in cat["disciplinas"] if d.get("repo")])
        self.assertEqual(C.lista(["liga_sudoers, jornada_dados_ml"]), ["liga_sudoers", "jornada_dados_ml"])
        with self.assertRaises(SystemExit):
            C.lista(["x; rm -rf /"])

    def test_workflow_so_a_pedido_e_sem_segredo(self):
        t = (RAIZ / ".github" / "workflows" / "cursos.yml").read_text(encoding="utf-8")
        gatilhos = t.split("\non:")[1].split("\npermissions:")[0]
        self.assertEqual(re.findall(r"^  (\w+):", gatilhos, re.M), ["workflow_dispatch"])
        self.assertIn("permissions:\n  contents: read\n", t)
        for proibido in ("secrets.", "GITHUB_TOKEN", "github.token", "pull_request"):
            self.assertNotIn(proibido, t)
        # a entrada do usuário e o nome do curso só chegam ao shell por variável
        for linha in t.splitlines():
            if re.match(r"\s+(run: \S|python3|echo|cursos=\$\()", linha):
                self.assertNotIn("$" + "{{", linha)


if __name__ == "__main__":
    unittest.main()
