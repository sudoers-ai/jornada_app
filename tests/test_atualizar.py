"""O Atualizar (o botao e o "jornada atualizar") traz o curso novo sem perder o que o aluno preencheu.

Tudo com repositorios de mentira: a origem e uma pasta ao lado, sem internet. Cada atualizacao roda num processo
proprio, como na maquina do aluno, e pode falhar ou morrer (SIGKILL) em qualquer etapa.
"""
import hashlib
import http.client
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jornada import caminhos, disciplinas, servidor

APP = Path(__file__).resolve().parent.parent
ID = "jornada_dados_sql"
COPIAS = "copias_dos_seus_arquivos"

# o processo da atualizacao, com uma falha ou a morte na n-esima passagem por uma etapa
DUBLE = r'''
import errno, os, signal, sys
sys.path.insert(0, %r)
from jornada import atualizacao, cli
etapa, vez, o_que = sys.argv[1], int(sys.argv[2]), sys.argv[3]
passou = []
def dubla(nome):
    if nome == etapa:
        passou.append(1)
        if len(passou) == vez:
            if o_que == "morre":
                os.kill(os.getpid(), signal.SIGKILL)
            if o_que == "sinal":
                os.kill(os.getpid(), signal.SIGHUP)
            if o_que == "cheio":
                raise OSError(errno.ENOSPC, "No space left on device")
            if o_que == "corta":  # o git morto no meio: um arquivo pela metade, outro ja novo, e a trava dele
                topo = sys.argv[5]
                os.unlink(topo + "/README.md")
                open(topo + "/README.md", "w").write("# Curso v")
                open(topo + "/novo.txt", "w").write("novo\n")
                open(topo + "/.git/index.lock", "w").close()
                os.kill(os.getpid(), signal.SIGKILL)
atualizacao._etapa = dubla
if o_que == "faz":  # outro programa mexe na pasta no meio: [[etapa, vez, codigo], ...]
    import json
    falta, abertos = json.loads(sys.argv[6]), {}
    topo = sys.argv[5]
    def por(nome, texto, troca=False):
        c = os.path.join(topo, nome)
        os.makedirs(os.path.dirname(c), exist_ok=True)
        with open(c + "~" if troca else c, "w", encoding="utf-8") as f:
            f.write(texto)
        if troca:
            os.replace(c + "~", c)
    def dubla(nome):
        for x in falta:
            if x[0] == nome:
                x[1] -= 1
                if x[1] == 0:
                    exec(x[2])
    atualizacao._etapa = dubla
if sys.argv[-1] == "mac":  # um disco em que maiuscula e minuscula dao no mesmo, visto pelo Python
    import builtins
    topo, listar = sys.argv[5], os.listdir
    def real(c):
        if not isinstance(c, (str, os.PathLike)) or not str(c).startswith(topo + "/") or "/.git" in str(c):
            return c
        atual = topo
        for parte in str(c)[len(topo) + 1:].split("/"):
            nomes = listar(atual) if os.path.isdir(atual) else []
            atual += "/" + (parte if parte in nomes else next((n for n in nomes if n.lower() == parte.lower()), parte))
        return atual
    def um(f):
        return lambda c, *a, **k: f(real(c), *a, **k)
    def dois(f):
        return lambda a, b, **k: f(real(a), real(b), **k)
    for nome in ("lstat", "stat", "unlink", "readlink", "mkdir", "rmdir", "listdir"):
        setattr(os, nome, um(getattr(os, nome)))
    for nome in ("rename", "replace", "link"):
        setattr(os, nome, dois(getattr(os, nome)))
    builtins.open = um(open)
if o_que == "sem_link":  # um disco sem segundo nome para o mesmo arquivo (pendrive)
    def link(a, b, **k):
        raise OSError(errno.EPERM, "Operation not permitted")
    os.link = link
    o_que = "cheio"
sys.exit(cli.main(["atualizar", sys.argv[4]]))
''' % str(APP)

ANTES_DE_MEXER = [("diario", 1), ("copiar", 1), ("copiar", 2), ("copiado", 1)]
MEXENDO = [("guardar", 1), ("guardar", 2), ("juntar", 1), ("juntado", 1), ("preparados", 1), ("conferir", 1)]

CADERNO = {"cells": [{"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": []}],
           "metadata": {}, "nbformat": 4, "nbformat_minor": 5}


class Curso(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name).resolve() / "Área de João"  # espaco e acento
        self.casa = self.raiz / "casa"
        self.casa.mkdir(parents=True)
        novos = {"PYTHONUNBUFFERED": "1", "HOME": self.raiz / "lar", "JORNADA_HOME": self.casa, "JORNADA_CONFIG": self.raiz / "cfg"}
        (self.raiz / "lar").mkdir()
        for nome, valor in novos.items():
            self.addCleanup(self._restaurar, nome, os.environ.get(nome))
            os.environ[nome] = str(valor)
        self.origem = self.raiz / "origem"
        self.origem.mkdir()
        self.git(self.origem, "init", "-q", "-b", "main")
        self.publicar({
            "README.md": "# Curso v1\n", "resolucao.py": "# preencha\n", "respostas/etapa 1 ação.txt": "resposta:\n",
            "notebooks/01.ipynb": json.dumps(CADERNO), "velho/some.py": "a = 1\n", "velho/muda.py": "b = 1\nc = 2\nd = 3\n",
            "intocado.txt": "igual\n", ".gitignore": "saida/\n*.log\n"})
        self.pasta = self.casa / ID
        subprocess.run(["git", "clone", "-q", str(self.origem), str(self.pasta)], check=True, capture_output=True)

    @staticmethod
    def _restaurar(nome, antigo):
        os.environ.pop(nome, None)
        if antigo is not None:
            os.environ[nome] = antigo

    def git(self, pasta, *args):
        r = subprocess.run(["git", "-C", str(pasta), "-c", "user.name=t", "-c", "user.email=t@jornada.invalid", "-c", "commit.gpgsign=false"]
                           + list(args), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def publicar(self, arquivos, tirar=()):
        for nome in tirar:
            self.git(self.origem, "rm", "-q", nome)
        for nome, texto in arquivos.items():
            (self.origem / nome).parent.mkdir(parents=True, exist_ok=True)
            (self.origem / nome).write_bytes(texto if isinstance(texto, bytes) else texto.encode("utf-8"))
        self.git(self.origem, "add", "-A", "-f")
        self.git(self.origem, "commit", "-qm", "curso")

    def escrever(self, nome, texto):
        (self.pasta / nome).parent.mkdir(parents=True, exist_ok=True)
        (self.pasta / nome).write_bytes(texto if isinstance(texto, bytes) else texto.encode("utf-8"))

    def ler(self, nome):
        return (self.pasta / nome).read_text(encoding="utf-8")

    def rodar(self, **opcoes):
        r = subprocess.run([sys.executable, str(APP / "abrir.py"), "atualizar", ID], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, cwd=str(self.raiz), timeout=60, **opcoes)
        return r.returncode, r.stdout.decode("utf-8")

    def rodar_com(self, etapa, vez, o_que):
        r = subprocess.run([sys.executable, "-c", DUBLE, etapa, str(vez), o_que, ID, str(self.pasta)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=str(self.raiz), timeout=60)
        return r.returncode, r.stdout.decode("utf-8")

    def rodar_mexendo(self, *eventos, mac=False):
        """A atualizacao, com outro programa agindo em cada (etapa, vez, codigo)."""
        r = subprocess.run([sys.executable, "-c", DUBLE, "nenhuma", "1", "faz", ID, str(self.pasta), json.dumps(eventos)] + ["mac"] * mac,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=str(self.raiz), timeout=60)
        saida = r.stdout.decode("utf-8")
        self.assertNotIn("Traceback", saida)
        return r.returncode, saida

    def versoes(self, nome):
        """Tudo que o aluno acha com este nome: na pasta do curso e nas copias."""
        base, ext = os.path.splitext(nome)
        achados = [self.pasta / nome] + [c for pasta in self.copias() for c in sorted(pasta.glob("%s*%s" % (base, ext)))]
        return [c.read_text(encoding="utf-8") for c in achados if c.is_file()]

    def estado(self):
        """Tudo que nao pode mudar: arquivos (conteudo, permissao, links, pastas), indice e HEAD."""
        arquivos = {}
        for atual, pastas, nomes in os.walk(str(self.pasta)):
            if ".git" in pastas:
                pastas.remove(".git")
            for n in pastas + nomes:
                c = os.path.join(atual, n)
                arquivos[os.path.relpath(c, str(self.pasta))] = (
                    "link " + os.readlink(c) if os.path.islink(c) else "pasta" if os.path.isdir(c)
                    else (hashlib.sha256(Path(c).read_bytes()).hexdigest(), os.lstat(c).st_mode))
        return {"arquivos": arquivos, "head": self.git(self.pasta, "rev-parse", "HEAD"), "ramo": self.git(self.pasta, "symbolic-ref", "HEAD"),
                "indice": self.git(self.pasta, "ls-files", "-s", "-v"), "status": self.git(self.pasta, "status", "--porcelain", "--ignored")}

    def copias(self):
        base = self.casa / COPIAS
        return sorted(base.iterdir()) if base.is_dir() else []

    def copia(self):
        self.assertEqual(len(self.copias()), 1)
        self.assertRegex(self.copias()[0].name, r"^%s_\d{4}-\d\d-\d\d_\d\dh\d\dm\d\d$" % ID)
        return self.copias()[0]

    def sem_restos(self):
        self.assertFalse((self.pasta / ".git" / "jornada-atualizar" / "diario.json").exists())
        self.assertFalse((self.pasta / ".git" / "index.lock").exists())
        self.assertEqual(self.git(self.pasta, "ls-files", "--others", "--", "*.tmp"), b"")

    def na_versao_nova(self):
        self.assertEqual(self.git(self.pasta, "rev-parse", "HEAD"), self.git(self.origem, "rev-parse", "HEAD"))
        self.sem_restos()

    def uma_frase(self, saida, comeco):
        """A frase do app aparece uma vez, numa linha so."""
        linhas = [x.strip() for x in saida.splitlines() if x.strip().startswith(comeco)]
        self.assertEqual(len(linhas), 1, saida)
        self.assertTrue(linhas[0].endswith("."), linhas[0])
        self.assertNotRegex(linhas[0], r"\. [A-ZÁÉÍÓÚ]")
        return linhas[0]

    def cenario(self):
        """Um pouco de tudo, para as falhas: preenchido, com git add, novo no caminho do curso, apagado e intocado."""
        self.publicar({"README.md": "# Curso v2\n", "resolucao.py": "# preencha melhor\n", "respostas/etapa 1 ação.txt": "sua resposta:\n",
                       "novo.txt": "novo\n", "pasta nova/x.txt": "x\n", "anotações.md": "do curso\n"}, tirar=["velho/some.py"])
        self.escrever("resolucao.py", "print('meu')\n")
        self.escrever("respostas/etapa 1 ação.txt", "resposta: 42\n")
        self.git(self.pasta, "add", "respostas")
        self.escrever("respostas/etapa 1 ação.txt", "resposta: 43\n")
        self.escrever("anotações.md", "minhas\n")
        self.escrever("saida/meu.log", "log\n")
        os.chmod(str(self.pasta / "resolucao.py"), 0o755)
        return self.estado()

    def conferir_cenario_atualizado(self):
        self.na_versao_nova()
        self.assertEqual((self.ler("resolucao.py"), self.ler("respostas/etapa 1 ação.txt"), self.ler("anotações.md"), self.ler("saida/meu.log")),
                         ("print('meu')\n", "resposta: 43\n", "minhas\n", "log\n"))
        self.assertTrue(os.access(str(self.pasta / "resolucao.py"), os.X_OK))
        self.assertEqual((self.ler("README.md"), self.ler("novo.txt"), self.ler("pasta nova/x.txt")), ("# Curso v2\n", "novo\n", "x\n"))
        self.assertFalse((self.pasta / "velho" / "some.py").exists())
        self.assertEqual(self.git(self.pasta, "show", ":respostas/etapa 1 ação.txt"), b"resposta: 42\n")  # o git add dele


class Atualizar(Curso):
    def test_arquivo_preenchido(self):
        self.publicar({"README.md": "# Curso v2\n", "resolucao.py": "# preencha melhor\n"})
        self.escrever("resolucao.py", b"print('meu')\r\n")  # salvo por um editor do Windows
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual(self.ler("README.md"), "# Curso v2\n")
        self.assertEqual((self.pasta / "resolucao.py").read_bytes(), b"print('meu')\r\n")
        self.assertEqual((self.copia() / "resolucao.py").read_bytes(), b"print('meu')\r\n")
        self.assertEqual(self.uma_frase(saida, "Atualizado:"), "Atualizado: o curso também mudou resolucao.py; ficou valendo o que é seu, "
                                                               "com uma cópia em %s." % self.copia())
        self.assertEqual(self.git(self.pasta, "status", "--porcelain"), b" M resolucao.py\n")
        # e o proximo Atualizar, com outra versao, faz tudo de novo
        self.publicar({"resolucao.py": "# v3\n"})
        self.assertEqual(self.rodar()[0], 0)
        self.na_versao_nova()
        self.assertEqual((self.pasta / "resolucao.py").read_bytes(), b"print('meu')\r\n")

    def test_notebook_preenchido(self):
        novo = json.loads(json.dumps(CADERNO))
        novo["cells"][0]["source"] = ["# troque aqui\n"]
        self.publicar({"notebooks/01.ipynb": json.dumps(novo)})
        meu = json.loads(json.dumps(CADERNO))
        meu["cells"][0].update(source=["print('olá')"], execution_count=3, outputs=[{"name": "stdout", "output_type": "stream", "text": ["olá\n"]}])
        self.escrever("notebooks/01.ipynb", json.dumps(meu, ensure_ascii=False))
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual(json.loads(self.ler("notebooks/01.ipynb")), meu)
        self.assertEqual(json.loads((self.copia() / "notebooks" / "01.ipynb").read_text(encoding="utf-8")), meu)

    def test_arquivo_novo_do_aluno(self):
        self.escrever("anotações.md", "minhas\n")
        self.escrever("saida/resumo.csv", "1;2\n")  # caminho ignorado: o git pull escreve por cima sem avisar
        self.escrever("outra coisa.txt", "so minha\n")
        self.publicar({"anotações.md": "do curso\n", "saida/resumo.csv": "do curso\n"})
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual((self.ler("anotações.md"), self.ler("saida/resumo.csv"), self.ler("outra coisa.txt")), ("minhas\n", "1;2\n", "so minha\n"))
        self.assertEqual((self.copia() / "saida" / "resumo.csv").read_text(encoding="utf-8"), "1;2\n")
        self.assertFalse((self.copia() / "outra coisa.txt").exists())  # nao corria risco

    def test_commit_do_aluno(self):
        self.escrever("resolucao.py", "print('meu')\n")
        self.git(self.pasta, "commit", "-qam", "meu")
        self.escrever("README.md", "# rabisco\n")
        self.publicar({"README.md": "# Curso v2\n"})
        antes = self.estado()
        codigo, saida = self.rodar()
        self.assertNotEqual(codigo, 0)
        self.assertEqual(self.estado(), antes)
        self.assertEqual(self.uma_frase(saida, "Não atualizei, e nada mudou:"),
                         "Não atualizei, e nada mudou: esta pasta tem versões salvas por você que não são do curso.")
        self.assertEqual(self.copias(), [])

    def test_sem_internet(self):
        self.escrever("resolucao.py", "print('meu')\n")
        antes = self.estado()
        self.origem.rename(self.raiz / "longe")
        codigo, saida = self.rodar()
        self.assertNotEqual(codigo, 0)
        self.assertEqual(self.estado(), antes)
        self.uma_frase(saida, "Não atualizei, e nada mudou: não consegui baixar")
        self.assertEqual(self.copias(), [])

    def test_apagado_e_renomeado_no_curso_novo(self):
        self.escrever("velho/some.py", "a = 'meu'\n")
        self.escrever("velho/muda.py", "b = 'meu'\nc = 2\nd = 3\n")
        self.publicar({"novo nome.py": "b = 1\nc = 2\nd = 3\n"}, tirar=["velho/some.py", "velho/muda.py"])
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual((self.ler("velho/some.py"), self.ler("velho/muda.py")), ("a = 'meu'\n", "b = 'meu'\nc = 2\nd = 3\n"))
        self.assertEqual(self.ler("novo nome.py"), "b = 1\nc = 2\nd = 3\n")
        self.assertTrue((self.copia() / "velho" / "some.py").is_file() and (self.copia() / "velho" / "muda.py").is_file())

    def test_com_git_add_espaco_acento_e_permissao(self):
        self.cenario()
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.conferir_cenario_atualizado()
        self.assertIn("anotações.md, resolucao.py e respostas/etapa 1 ação.txt", self.uma_frase(saida, "Atualizado:"))

    def test_arquivo_novo_com_git_add_e_git_rm(self):
        self.escrever("novo.txt", "meu\n")
        self.git(self.pasta, "add", "novo.txt")
        self.git(self.pasta, "rm", "-q", "velho/some.py")
        self.escrever("depois.txt", "meu tambem\n")
        self.git(self.pasta, "add", "-N", "depois.txt")
        self.publicar({"novo.txt": "do curso\n", "depois.txt": "do curso\n", "velho/some.py": "a = 2\n"})
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual((self.ler("novo.txt"), self.ler("depois.txt")), ("meu\n", "meu tambem\n"))
        self.assertEqual(self.git(self.pasta, "status", "--porcelain"), b" M depois.txt\nM  novo.txt\nD  velho/some.py\n")

    def test_link_simbolico(self):
        fora = self.raiz / "fora.txt"
        fora.write_text("de fora\n", encoding="utf-8")
        (self.pasta / "resolucao.py").unlink()
        (self.pasta / "resolucao.py").symlink_to(fora)
        self.publicar({"resolucao.py": "# v2\n"})
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual(os.readlink(str(self.pasta / "resolucao.py")), str(fora))
        self.assertEqual(os.readlink(str(self.copia() / "resolucao.py")), str(fora))
        self.assertEqual(fora.read_text(encoding="utf-8"), "de fora\n")

    def test_pasta_do_aluno_trocada_por_link_nao_e_seguida(self):
        fora = self.raiz / "fora"
        shutil.copytree(str(self.pasta / "velho"), str(fora))
        shutil.rmtree(str(self.pasta / "velho"))
        (self.pasta / "velho").symlink_to(fora)
        self.publicar({"velho/some.py": "a = 2\n"})
        antes = self.estado()
        codigo, saida = self.rodar()
        self.assertNotEqual(codigo, 0)
        self.uma_frase(saida, "Não atualizei, e nada mudou: o curso novo precisa do lugar de velho,")
        self.assertEqual(self.estado(), antes)
        self.assertEqual((fora / "some.py").read_text(encoding="utf-8"), "a = 1\n")

    def test_arquivo_no_lugar_de_pasta_e_pasta_no_lugar_de_arquivo(self):
        # os dois sao ignorados pelo git: o git pull os apagaria sem avisar
        for nome, no_curso, frase in (
                ("run.log", "run.log/x.txt", "do lugar de run.log, que é seu; mude o nome e atualize de novo."),
                ("saida/meu.csv", "saida", "do lugar da pasta saida, onde há arquivos seus; mude o nome da pasta e atualize de novo.")):
            with self.subTest(nome=nome):
                self.escrever(nome, "meu\n")
                self.publicar({no_curso: "x\n"})
                antes = self.estado()
                codigo, saida = self.rodar()
                self.assertNotEqual(codigo, 0)
                self.uma_frase(saida, "Não atualizei, e nada mudou: o curso novo precisa " + frase)
                self.assertEqual(self.estado(), antes)
                sair = nome.split("/")[0]
                (self.pasta / sair).rename(self.pasta / "outro nome")  # o que a frase manda fazer resolve
                self.assertEqual(self.rodar()[0], 0)
                self.assertEqual(self.ler("outro nome" + nome[len(sair):]), "meu\n")
                (shutil.rmtree if (self.pasta / "outro nome").is_dir() else os.unlink)(str(self.pasta / "outro nome"))

    def test_curso_troca_arquivo_por_pasta(self):
        self.escrever("resolucao.py", "meu\n")
        self.publicar({"resolucao.py": "# v2\n"}, tirar=["intocado.txt", "velho/some.py", "velho/muda.py"])
        self.publicar({"intocado.txt/x.txt": "x\n", "velho": "agora arquivo\n"})
        antes = self.estado()
        for etapa in ("juntado", "preparados"):
            codigo, saida = self.rodar_com(etapa, 1, "cheio")
            self.assertEqual(self.estado(), antes, saida)
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual((self.ler("intocado.txt/x.txt"), self.ler("velho"), self.ler("resolucao.py")), ("x\n", "agora arquivo\n", "meu\n"))

    def test_autocrlf(self):
        self.git(self.pasta, "config", "core.autocrlf", "true")
        self.escrever("README.md", b"# Curso v1\r\n")  # como o git do Windows deixa: nao e mudanca do aluno
        self.escrever("resolucao.py", b"print('meu')\r\n")
        self.publicar({"README.md": "# Curso v2\n", "resolucao.py": "# v2\n"})
        antes = self.estado()
        self.assertNotEqual(self.rodar_com("juntado", 1, "cheio")[0], 0)
        self.assertEqual(self.estado(), antes)
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.assertEqual((self.pasta / "README.md").read_bytes(), b"# Curso v2\r\n")
        self.assertEqual((self.pasta / "resolucao.py").read_bytes(), b"print('meu')\r\n")
        self.assertFalse((self.copia() / "README.md").exists())


class NadaMudado(Curso):
    """Sem arquivo do aluno em risco, tudo como o git pull: a mesma saida, o mesmo resultado, nenhuma copia."""

    def gemeo(self):
        outro = self.raiz / "gemeo"
        shutil.copytree(str(self.pasta), str(outro), symlinks=True)
        return outro

    def como_o_pull(self):
        outro = self.gemeo()
        subprocess.run(["git", "-C", str(outro), "fetch", "-q"], capture_output=True)  # o "jornada atualizar" ja buscou, para o "leia antes"
        r = subprocess.run(["git", "-C", str(outro), "pull", "--ff-only"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        codigo, saida = self.rodar()
        self.assertEqual(saida, "\n  %s\n" % ID + r.stdout.decode("utf-8"))
        self.assertEqual(codigo, 1 if r.returncode else 0)
        self.assertEqual(self.git(self.pasta, "rev-parse", "HEAD"), self.git(outro, "rev-parse", "HEAD"))
        self.assertEqual(self.git(self.pasta, "status", "--porcelain"), self.git(outro, "status", "--porcelain"))
        self.assertEqual(self.copias(), [])
        self.assertFalse((self.casa / COPIAS).exists())
        self.sem_restos()
        shutil.rmtree(str(outro))
        return saida

    def test_nada_mudado(self):
        self.assertIn("Already up to date", self.como_o_pull())
        self.publicar({"README.md": "# Curso v2\n", "x/novo.py": "x\n"}, tirar=["velho/some.py"])
        self.assertIn("Fast-forward", self.como_o_pull())
        self.na_versao_nova()

    def test_mudado_fora_do_que_o_curso_mexe(self):
        self.escrever("resolucao.py", "meu\n")
        self.publicar({"README.md": "# Curso v2\n"})
        self.assertIn("Fast-forward", self.como_o_pull())
        self.assertEqual(self.ler("resolucao.py"), "meu\n")

    def test_apagado_pelo_aluno_volta_novo(self):
        (self.pasta / "resolucao.py").unlink()
        self.publicar({"resolucao.py": "# v2\n"})
        self.como_o_pull()
        self.assertEqual(self.ler("resolucao.py"), "# v2\n")

    def test_sem_internet_ou_sem_ramo_no_github(self):
        self.git(self.pasta, "checkout", "-q", "-b", "meu-ramo")
        self.como_o_pull()
        self.git(self.pasta, "checkout", "-q", "main")
        self.origem.rename(self.raiz / "longe")
        self.como_o_pull()


class DiscoCheio(Curso):
    def test_falha_em_cada_etapa(self):
        antes = self.cenario()
        for etapa, vez in ANTES_DE_MEXER + MEXENDO:
            with self.subTest(etapa=etapa, vez=vez):
                codigo, saida = self.rodar_com(etapa, vez, "cheio")
                self.assertEqual(codigo, 1, saida)
                self.uma_frase(saida, "Não consegui atualizar (faltou espaço no disco), e deixei tudo como estava antes.")
                self.assertEqual(self.estado(), antes)
                self.sem_restos()
                self.assertEqual(self.copias(), [])
        self.assertEqual(self.rodar()[0], 0)
        self.conferir_cenario_atualizado()

    def test_disco_sem_segundo_nome(self):
        antes = self.cenario()
        for etapa, vez in (("guardar", 2), ("juntado", 1), ("conferir", 1)):
            codigo, saida = self.rodar_com(etapa, vez, "sem_link")
            self.assertEqual(codigo, 1, saida)
            self.assertEqual(self.estado(), antes)
            self.sem_restos()
        codigo, saida = self.rodar_com("nenhuma", 1, "sem_link")
        self.assertEqual(codigo, 0, saida)
        self.conferir_cenario_atualizado()

    @unittest.skipUnless(os.path.isdir("/dev/shm") and os.stat("/dev/shm").st_dev != os.stat(tempfile.gettempdir()).st_dev, "so ha um disco")
    def test_git_noutro_disco(self):
        longe = tempfile.TemporaryDirectory(dir="/dev/shm")
        self.addCleanup(longe.cleanup)
        shutil.rmtree(str(self.pasta))
        subprocess.run(["git", "clone", "-q", "--separate-git-dir", longe.name + "/git", str(self.origem), str(self.pasta)], check=True, capture_output=True)
        antes = self.cenario()
        for o_que in ("cheio", "morre"):
            for etapa, vez in (("guardar", 2), ("juntado", 1), ("conferir", 1)):
                self.assertNotEqual(self.rodar_com(etapa, vez, o_que)[0], 0)
                disciplinas.novidades(ID)
                self.assertEqual(self.estado(), antes)
        shutil.rmtree(str(self.casa / COPIAS))
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.assertEqual((self.ler("resolucao.py"), self.ler("anotações.md"), self.ler("README.md")), ("print('meu')\n", "minhas\n", "# Curso v2\n"))
        self.assertFalse((self.pasta / ".jornada-atualizar").exists())
        self.copia()

    def test_o_git_nao_consegue_escrever(self):
        # de verdade: com o limite de tamanho, o git morre ao escrever o arquivo grande, com outros ja trocados
        import resource
        antes = self.cenario()
        self.publicar({"zz grande.bin": os.urandom(300_000)})
        self.git(self.pasta, "fetch", "-q")
        antes["head"] = self.git(self.pasta, "rev-parse", "HEAD")
        codigo, saida = self.rodar(preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (100_000, 100_000)))
        self.assertEqual(codigo, 1, saida)
        self.uma_frase(saida, "Não consegui atualizar (")
        self.assertEqual(self.estado(), antes)
        self.sem_restos()
        self.assertEqual(self.rodar()[0], 0)
        self.conferir_cenario_atualizado()

    def test_a_copia_nao_cabe(self):
        import resource
        self.cenario()
        self.escrever("anotações.md", "x" * 200_000)
        antes = self.estado()
        codigo, saida = self.rodar(preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (100_000, 100_000)))
        self.assertEqual(codigo, 1, saida)
        self.uma_frase(saida, "Não consegui atualizar (")
        self.assertEqual(self.estado(), antes)
        self.assertEqual(self.copias(), [])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "o root escreve em tudo")
    def test_arquivo_travado(self):
        antes = self.cenario()
        self.publicar({"velho/muda.py": "b = 9\n"})
        self.git(self.pasta, "fetch", "-q")
        antes["head"] = self.git(self.pasta, "rev-parse", "HEAD")
        os.chmod(str(self.pasta / "velho"), 0o555)
        try:
            codigo, saida = self.rodar()
        finally:
            os.chmod(str(self.pasta / "velho"), 0o775)
        self.assertEqual(codigo, 1, saida)
        self.uma_frase(saida, "Não consegui atualizar (o git não conseguiu trazer a versão nova), e deixei tudo como estava antes.")
        self.assertEqual(self.estado(), antes)

    def test_pasta_so_de_leitura_com_arquivo_do_aluno(self):
        self.cenario()
        os.chmod(str(self.pasta / "respostas"), 0o555)  # o dele nao sai do lugar: nada a escrever ali
        try:
            codigo, saida = self.rodar()
        finally:
            os.chmod(str(self.pasta / "respostas"), 0o775)
        self.assertEqual(codigo, 0, saida)
        self.conferir_cenario_atualizado()


class Interrompida(Curso):
    def test_morte_em_cada_etapa(self):
        antes = self.cenario()
        for etapa, vez in ANTES_DE_MEXER + MEXENDO:
            with self.subTest(etapa=etapa, vez=vez):
                shutil.rmtree(str(self.casa / COPIAS), ignore_errors=True)
                codigo, saida = self.rodar_com(etapa, vez, "morre")
                self.assertEqual(codigo, -signal.SIGKILL, saida)
                n = disciplinas.novidades(ID)  # a proxima execucao: o botao pergunta o que ha de novo
                self.assertEqual(self.estado(), antes)
                self.sem_restos()
                if (etapa, vez) in ANTES_DE_MEXER:
                    self.assertIsNone(n["erro"])
                    self.assertEqual(self.copias(), [])
                else:
                    self.assertEqual(n["erro"], "A atualização anterior parou no meio, e eu a desfiz: seus arquivos estão como antes, "
                                                "com uma cópia em %s." % self.copia())
                    self.assertEqual((self.copia() / "resolucao.py").read_text(encoding="utf-8"), "print('meu')\n")
        shutil.rmtree(str(self.casa / COPIAS), ignore_errors=True)

    def test_a_proxima_no_terminal_desfaz_e_atualiza(self):
        self.cenario()
        self.rodar_com("juntado", 1, "morre")
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.uma_frase(saida, "A atualização anterior parou no meio, e eu a desfiz")
        self.uma_frase(saida, "Atualizado:")
        self.conferir_cenario_atualizado()
        self.assertEqual(len(self.copias()), 2)

    def test_git_morto_no_meio(self):
        antes = self.cenario()
        self.assertEqual(self.rodar_com("juntar", 1, "corta")[0], -signal.SIGKILL)
        self.assertIn("eu a desfiz", disciplinas.novidades(ID)["erro"])
        self.assertEqual(self.estado(), antes)
        self.sem_restos()
        # um arquivo cortado pode ser do git ou de um aluno que apagou o fim: na duvida, fica na copia
        self.assertEqual((self.copia() / "README.md").read_text(encoding="utf-8"), "# Curso v")

    def test_morte_ao_desfazer(self):
        antes = self.cenario()
        for etapa, vez in [("desfazer", v) for v in range(1, 6)] + [("desfazer_git", 1), ("desfazer_indice", 1), ("desfeito", 1)]:
            with self.subTest(etapa=etapa, vez=vez):
                self.rodar_com("juntado", 1, "morre")
                codigo, saida = self.rodar_com(etapa, vez, "morre")
                self.assertEqual(codigo, -signal.SIGKILL, saida)
                self.assertIn("eu a desfiz", disciplinas.novidades(ID)["erro"])
                self.assertEqual(self.estado(), antes)
                self.sem_restos()

    def test_morte_depois_de_terminar(self):
        self.cenario()
        self.assertEqual(self.rodar_com("fim", 1, "morre")[0], -signal.SIGKILL)
        self.assertIsNone(disciplinas.novidades(ID)["erro"])
        self.assertEqual(self.rodar()[0], 0)
        self.assertEqual(self.ler("resolucao.py"), "print('meu')\n")
        self.copia()

    def test_janela_fechada(self):
        antes = self.cenario()
        codigo, saida = self.rodar_com("guardar", 2, "sinal")
        self.assertEqual(codigo, 130, saida)
        self.uma_frase(saida, "Não consegui atualizar (foi interrompido), e deixei tudo como estava antes.")
        self.assertEqual(self.estado(), antes)
        self.sem_restos()

    def test_o_que_o_aluno_fez_depois_da_morte_nao_se_perde(self):
        self.cenario()
        self.rodar_com("juntado", 1, "morre")
        self.escrever("resolucao.py", "refiz tudo\n")
        self.escrever("README.md", "# rabisquei\n")
        self.assertIn("o que você mudou depois ficou como está", disciplinas.novidades(ID)["erro"])
        self.assertEqual((self.ler("resolucao.py"), self.ler("README.md")), ("refiz tudo\n", "# rabisquei\n"))
        self.assertEqual((self.copia() / "resolucao.py").read_text(encoding="utf-8"), "print('meu')\n")
        self.assertEqual(self.ler("anotações.md"), "minhas\n")

    def test_uma_por_vez(self):
        import fcntl
        antes = self.cenario()
        with open(str(self.pasta / ".git" / "jornada-atualizar.trava"), "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            codigo, saida = self.rodar()
        self.assertEqual(codigo, 1)
        self.uma_frase(saida, "Não atualizei, e nada mudou: já há uma atualização")
        self.assertEqual(self.estado(), antes)


class SalvoNoMeio(Curso):
    """Um programa (o Jupyter, um editor) salva o arquivo com a atualizacao no meio: fica o mais novo, e nenhuma versao some."""
    NOVO = "print('salvo no meio')\n"

    def setUp(self):
        super().setUp()
        self.vez, self.v1 = 1, self.git(self.pasta, "rev-parse", "HEAD").strip().decode()

    def preparar(self):
        """A pasta na primeira versao, com um arquivo preenchido; o curso, numa versao que ela ainda nao tem."""
        self.vez += 1
        self.publicar({"README.md": "# Curso v%d\n" % self.vez, "resolucao.py": "# preencha melhor %d\n" % self.vez})
        self.git(self.pasta, "reset", "-q", "--hard", self.v1)
        shutil.rmtree(str(self.casa / COPIAS), ignore_errors=True)
        self.escrever("resolucao.py", "print('meu')\n")
        return self.estado()

    def conferir(self, antes, saida=""):
        """O que foi salvo no meio esta na pasta, o de antes na copia, e o resto todo na versao velha ou todo na nova."""
        self.assertEqual(self.ler("resolucao.py"), self.NOVO, saida)
        self.assertIn("print('meu')\n", self.versoes("resolucao.py"))
        self.sem_restos()
        agora = self.estado()
        if agora["head"] != antes["head"]:
            self.na_versao_nova()
            self.assertEqual((self.ler("README.md"), agora["status"]), ("# Curso v%d\n" % self.vez, b" M resolucao.py\n"))
        else:
            antes["arquivos"].pop("resolucao.py"), agora["arquivos"].pop("resolucao.py")
            self.assertEqual(agora, antes)

    def test_salvar_entre_copiar_e_guardar(self):
        for troca in (False, True):  # escreve no mesmo arquivo, ou grava outro e troca, como o Jupyter
            with self.subTest(troca=troca):
                antes = self.preparar()
                codigo, saida = self.rodar_mexendo(["copiado", 1, "por('resolucao.py', %r, %r)" % (self.NOVO, troca)])
                self.conferir(antes)
                self.assertEqual(codigo, 0, saida)
                self.na_versao_nova()
                self.assertEqual(self.uma_frase(saida, "Atualizado"), "Atualizado: o curso também mudou resolucao.py; ficou valendo o que você salvou por "
                                                                      "último, e a versão de quando comecei está em %s." % self.copia())

    def test_salvar_em_qualquer_etapa(self):
        for troca in (False, True):
            for etapa in ("copiado", "guardar", "juntar", "juntado", "preparados", "conferir", "fim"):
                with self.subTest(etapa=etapa, troca=troca):
                    antes = self.preparar()
                    codigo, saida = self.rodar_mexendo([etapa, 1, "por('resolucao.py', %r, %r)" % (self.NOVO, troca)])
                    self.conferir(antes)
                    self.assertEqual(codigo, 0, saida)

    def test_salvar_enquanto_o_git_troca_os_arquivos(self):
        # um filtro num arquivo do curso salva o do aluno bem no meio do git, depois de ele ter conferido a pasta
        self.publicar({".gitattributes": "a.txt filter=salva\n", "a.txt": "a\n"})
        self.assertEqual(self.rodar()[0], 0)
        self.v1 = self.git(self.pasta, "rev-parse", "HEAD").strip().decode()
        self.publicar({"a.txt": "a novo\n"})
        antes = self.preparar()
        self.git(self.pasta, "config", "filter.salva.smudge", "printf \"%s\" > '%s'; cat" % (self.NOVO.replace("\n", "\\n"), self.pasta / "resolucao.py"))
        codigo, saida = self.rodar()
        self.conferir(antes, saida)
        self.assertEqual(self.ler("a.txt"), "a novo\n")

    def test_salvar_no_instante_da_copia(self):
        antes = self.preparar()
        codigo, saida = self.rodar_mexendo(["copiar", 1, "por('resolucao.py', %r)" % self.NOVO])
        self.assertEqual((codigo, self.ler("resolucao.py")), (1, self.NOVO), saida)
        self.assertEqual(self.uma_frase(saida, "Não atualizei"), "Não atualizei: houve mudança em resolucao.py durante a atualização, e a mais nova ficou "
                                                                  "valendo; o resto está como antes, e você pode atualizar de novo.")
        self.assertEqual((self.estado()["head"], self.copias()), (antes["head"], []))
        self.sem_restos()

    def test_salvar_e_a_atualizacao_falhar(self):
        for falha in ("juntar", "juntado", "conferir"):
            with self.subTest(falha=falha):
                antes = self.preparar()
                codigo, saida = self.rodar_mexendo(["copiado", 1, "por('resolucao.py', %r)" % self.NOVO],
                                                   [falha, 1, "raise OSError(errno.ENOSPC, 'cheio')"])
                self.assertEqual(codigo, 1, saida)
                self.conferir(antes)
                self.assertEqual(self.uma_frase(saida, "Não consegui"), "Não consegui atualizar (faltou espaço no disco); houve mudança em resolucao.py nesse "
                                 "meio-tempo, e a mais nova ficou valendo; o resto está como antes; o que não ficou na pasta do curso está em %s." % self.copia())

    def test_salvar_e_o_processo_morrer(self):
        for salva, morre in (("copiado", "guardar"), ("copiado", "juntar"), ("juntar", "juntado"), ("juntado", "conferir"), ("copiado", "fim")):
            with self.subTest(salva=salva, morre=morre):
                antes = self.preparar()
                self.rodar_mexendo([salva, 1, "por('resolucao.py', %r)" % self.NOVO], [morre, 1, "os.kill(os.getpid(), signal.SIGKILL)"])
                disciplinas.novidades(ID)
                self.conferir(antes)

    def test_programa_que_segue_com_o_arquivo_aberto(self):
        abre = ["copiado", 1, "abertos['f'] = open(topo + '/resolucao.py', 'r+')"]
        escreve = "abertos['f'].truncate(0); abertos['f'].write(%r); abertos['f'].flush()" % self.NOVO
        for etapa in ("juntar", "juntado", "conferir", "fim"):
            for depois in ("", "raise OSError(errno.ENOSPC, 'cheio')", "os.kill(os.getpid(), signal.SIGKILL)"):
                with self.subTest(etapa=etapa, depois=depois):
                    antes = self.preparar()
                    codigo, saida = self.rodar_mexendo(abre, [etapa, 1, escreve + ("; " + depois if depois and etapa != "fim" else "")])
                    disciplinas.novidades(ID)
                    self.conferir(antes, saida)

    def test_o_arquivo_do_aluno_nao_sai_do_lugar(self):
        # nem por um instante, nem se o processo morrer: o programa que o tem aberto segue no mesmo arquivo
        for etapa in ("juntar", "juntado", "conferir"):
            self.preparar()
            era = os.stat(str(self.pasta / "resolucao.py"))
            self.assertEqual(self.rodar_com(etapa, 1, "morre")[0], -signal.SIGKILL)
            self.assertEqual(self.ler("resolucao.py"), "print('meu')\n")
            disciplinas.novidades(ID)
            self.assertEqual(self.rodar()[0], 0)
            e = os.stat(str(self.pasta / "resolucao.py"))
            self.assertEqual((e.st_ino, e.st_mtime_ns, e.st_mode), (era.st_ino, era.st_mtime_ns, era.st_mode))

    def test_arquivo_do_curso_aberto_noutro_programa(self):
        # o aluno nao mudou o README, mas ele esta aberto: o que o programa gravar no que saiu tambem conta
        for etapa in ("juntado", "conferir", "limpar"):
            with self.subTest(etapa=etapa):
                self.preparar()
                codigo, saida = self.rodar_mexendo(["juntar", 1, "abertos['f'] = open(topo + '/README.md', 'a')"],
                                                   [etapa, 1, "abertos['f'].write('minha nota\\n'); abertos['f'].flush()"])
                self.assertIn("# Curso v1\nminha nota\n", self.versoes("README.md"), saida)
                self.assertEqual(self.ler("resolucao.py"), "print('meu')\n")
                self.assertIn("Não atualizei: houve mudança em README.md" if codigo else "Atualizado: ", saida)
                self.sem_restos()

    def test_arquivo_vira_pasta_no_meio(self):
        faz = "os.unlink(topo + '/resolucao.py'); por('resolucao.py/dentro.txt', 'minha pasta\\n')"
        for etapa in ("copiado", "juntado"):
            with self.subTest(etapa=etapa):
                self.preparar()
                saida = self.rodar_mexendo([etapa, 1, faz])[1]
                self.assertEqual(self.ler("resolucao.py/dentro.txt"), "minha pasta\n", saida)
                self.assertEqual((self.copia() / "resolucao.py").read_text(encoding="utf-8"), "print('meu')\n")
                self.sem_restos()
                self.assertFalse((self.pasta / ".git" / "jornada-atualizar").exists())
                shutil.rmtree(str(self.pasta / "resolucao.py"))


class EscondidoDoGit(Curso):
    """O git diz que nada mudou, mas os bytes sao outros: e do aluno."""

    def setUp(self):
        super().setUp()
        self.publicar({".gitattributes": "*.ipynb filter=limpa\n", "notebooks/01.ipynb": "celula 1\n"})
        self.git(self.pasta, "config", "filter.limpa.clean", "sed /^saida:/d")  # o que o nbstripout faz com as saidas
        self.git(self.pasta, "config", "filter.limpa.smudge", "cat")
        self.assertEqual(self.rodar()[0], 0)
        self.publicar({"notebooks/01.ipynb": "celula nova\n", "resolucao.py": "# v2\n"})

    def conferir(self, nome, texto):
        antes = self.estado()
        codigo, saida = self.rodar_com("juntado", 1, "cheio")
        self.assertEqual((codigo, self.estado()), (1, antes), saida)
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(self.ler(nome), texto)
        self.assertEqual((self.copia() / nome).read_text(encoding="utf-8"), texto)
        self.assertIn(nome, self.uma_frase(saida, "Atualizado:"))
        self.na_versao_nova()

    def test_notebook_so_com_saidas_novas(self):
        self.escrever("notebooks/01.ipynb", "celula 1\nsaida: 42\n")
        self.assertEqual(self.git(self.pasta, "diff", "--name-only"), b"")
        self.conferir("notebooks/01.ipynb", "celula 1\nsaida: 42\n")

    def test_com_git_add_o_indice_tambem_cala(self):
        self.escrever("notebooks/01.ipynb", "celula 1\nsaida: 42\n")
        self.git(self.pasta, "add", "notebooks/01.ipynb")
        self.assertEqual(self.git(self.pasta, "diff-files", "--name-only"), b"")
        self.conferir("notebooks/01.ipynb", "celula 1\nsaida: 42\n")

    def test_assume_unchanged(self):
        self.escrever("resolucao.py", "print('meu')\n")
        self.git(self.pasta, "update-index", "--assume-unchanged", "resolucao.py")
        self.conferir("resolucao.py", "print('meu')\n")

    def test_filtro_sem_mudanca_do_aluno(self):
        codigo, saida = self.rodar()
        self.assertEqual((codigo, self.copias()), (0, []), saida)
        self.assertEqual(self.ler("notebooks/01.ipynb"), "celula nova\n")


class CasosDaRevisao(Curso):
    def test_ignorado_criado_logo_antes_do_git(self):
        self.publicar({"saida/novo.csv": "do curso\n"})
        codigo, saida = self.rodar_mexendo(["juntar", 1, "por('saida/novo.csv', 'meu\\n')"])
        self.assertEqual(self.ler("saida/novo.csv"), "meu\n")
        self.assertEqual(codigo, 1, saida)
        self.assertEqual(self.uma_frase(saida, "Não consegui"), "Não consegui atualizar (o git não conseguiu trazer a versão nova); houve mudança em "
                                                                 "saida/novo.csv nesse meio-tempo, e a mais nova ficou valendo; o resto está como antes.")

    def test_so_as_maiusculas_mudaram(self):
        self.publicar({"readme.md": "# Curso v2\n", "Velho/some.py": "a = 1\n", "Velho/muda.py": "b = 2\n"}, tirar=["README.md", "velho/some.py", "velho/muda.py"])
        antes = self.estado()
        for etapa in ("juntar", "juntado", "conferir"):  # falhou: o arquivo intacto continua la, com o nome antigo
            codigo, saida = self.rodar_mexendo([etapa, 1, "raise OSError(errno.ENOSPC, 'cheio')"], mac=True)
            self.uma_frase(saida, "Não consegui atualizar (faltou espaço no disco), e deixei tudo como estava antes.")
            self.assertEqual(self.estado(), antes, etapa)
        for nome in ("README.md", "velho/some.py"):
            texto = self.ler(nome)
            self.escrever(nome, "meu\n")
            antes_dele = self.estado()
            codigo, saida = self.rodar_mexendo(mac=True)
            self.assertEqual((codigo, self.estado()), (1, antes_dele), saida)
            self.uma_frase(saida, "Não atualizei, e nada mudou: o curso novo precisa do lugar de %s, que é seu; mude o nome e atualize de novo." % nome)
            self.escrever(nome, texto)
        self.escrever("README.md", "meu\n")
        (self.pasta / "README.md").rename(self.pasta / "meu README.md")  # o que a frase manda fazer resolve
        codigo, saida = self.rodar_mexendo(mac=True)
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual((self.ler("readme.md"), self.ler("Velho/muda.py"), self.ler("meu README.md")), ("# Curso v2\n", "b = 2\n", "meu\n"))
        self.assertEqual(self.copias(), [])

    def test_arquivo_do_aluno_que_so_difere_nas_maiusculas(self):
        self.escrever("notas.md", "minhas\n")
        self.publicar({"Notas.md": "do curso\n"})
        antes = self.estado()
        codigo, saida = self.rodar_mexendo(mac=True)
        self.assertEqual((codigo, self.estado()), (1, antes), saida)
        self.assertIn("precisa do lugar de notas.md, que é seu", saida)

    def commit_depois_da_morte(self, etapa):
        self.cenario()
        self.assertEqual(self.rodar_com(etapa, 1, "morre")[0], -signal.SIGKILL)
        self.escrever("README.md", "# do aluno, depois\n")
        self.git(self.pasta, "add", "README.md")
        self.git(self.pasta, "commit", "-qm", "depois da morte")
        cabeca, chegou = self.git(self.pasta, "rev-parse", "HEAD"), (self.pasta / "novo.txt").exists()
        self.assertEqual(disciplinas.novidades(ID)["erro"], "A atualização anterior parou no meio, e esta pasta já está em outra versão: deixei o que há "
                                                            "nela como está, e uma cópia dos seus arquivos está em %s." % self.copia())
        # o commit e o curso que ha nele ficam; os arquivos do aluno e o git add dele voltam
        self.assertEqual((self.git(self.pasta, "rev-parse", "HEAD"), self.ler("README.md")), (cabeca, "# do aluno, depois\n"))
        self.assertEqual((self.pasta / "novo.txt").exists(), chegou)
        self.assertEqual((self.pasta / "velho" / "some.py").exists(), not chegou)
        self.assertEqual((self.ler("resolucao.py"), self.ler("respostas/etapa 1 ação.txt"), self.ler("anotações.md")),
                         ("print('meu')\n", "resposta: 43\n", "minhas\n"))
        self.assertEqual(self.git(self.pasta, "show", ":respostas/etapa 1 ação.txt"), b"resposta: 42\n")
        self.sem_restos()

    def test_commit_depois_da_morte_antes_do_git(self):
        self.commit_depois_da_morte("juntar")

    def test_commit_depois_da_morte_depois_do_git(self):
        self.commit_depois_da_morte("juntado")

    def test_commit_depois_da_morte_ja_no_fim(self):
        self.commit_depois_da_morte("conferir")

    def test_outro_ramo_depois_da_morte(self):
        self.publicar({"README.md": "# Curso v2\n"})
        self.rodar_com("juntado", 1, "morre")
        self.git(self.pasta, "checkout", "-q", "-b", "meu-ramo")
        cabeca = self.git(self.pasta, "rev-parse", "HEAD")
        self.assertEqual(disciplinas.novidades(ID)["erro"], "A atualização anterior parou no meio, e esta pasta já está em outra versão: "
                                                            "deixei o que há nela como está.")
        self.assertEqual((self.git(self.pasta, "rev-parse", "HEAD"), self.ler("README.md")), (cabeca, "# Curso v2\n"))

    def test_nao_fica_preso(self):
        # o curso troca arquivo por pasta (e o contrario), a atualizacao morre, e o aluno salva algo ali
        self.publicar({"resolucao.py": "# v2\n"}, tirar=["intocado.txt", "velho/some.py", "velho/muda.py"])
        self.publicar({"intocado.txt/a/x.txt": "x\n", "velho": "agora arquivo\n"})
        for meu in (False, True):
            with self.subTest(meu=meu):
                if meu:
                    self.escrever("resolucao.py", "meu\n")
                self.assertEqual(self.rodar_com("juntado", 1, "morre")[0], -signal.SIGKILL)
                self.escrever("intocado.txt/a/resposta.txt", "minha\n")
                self.escrever("velho", "meu no lugar da pasta\n")
                frase = disciplinas.novidades(ID)["erro"]
                self.assertEqual(frase, "A atualização anterior parou no meio, e eu a desfiz: o que você mudou depois ficou como está"
                                 + (", e a versão de antes está em %s." % self.copia() if meu else "."))
                self.assertEqual((self.ler("intocado.txt/a/resposta.txt"), self.ler("velho")), ("minha\n", "meu no lugar da pasta\n"))
                self.assertFalse((self.pasta / "intocado.txt" / "a" / "x.txt").exists())
                self.assertIsNone(disciplinas.novidades(ID)["erro"])  # acabou: nao pergunta de novo
                self.sem_restos()
                shutil.rmtree(str(self.pasta / "intocado.txt"))
                (self.pasta / "velho").unlink()
                self.git(self.pasta, "checkout", "-q", "--", ".")

    def test_trava_de_outro_programa_nao_e_apagada(self):
        self.publicar({"README.md": "# Curso v2\n", "resolucao.py": "# v2\n"})
        self.escrever("resolucao.py", "meu\n")
        antes = self.estado()
        trava = self.pasta / ".git" / "index.lock"
        codigo, saida = self.rodar_mexendo(["juntar", 1, "por('.git/index.lock', '')"])
        self.assertTrue(trava.exists())
        self.assertEqual(codigo, 1, saida)
        self.uma_frase(saida, "Não consegui atualizar (o git não conseguiu trazer a versão nova), e deixei tudo como estava antes.")
        trava.unlink()
        self.assertEqual(self.estado(), antes)
        # com o git ja na versao nova, o indice so pode voltar depois que o outro programa soltar
        codigo, saida = self.rodar_mexendo(["juntado", 1, "por('.git/index.lock', '')"])
        self.assertTrue(trava.exists())
        self.assertEqual(self.ler("resolucao.py"), "meu\n")
        self.uma_frase(saida, "A atualização parou no meio, e ainda não consegui desfazer (outro programa está usando o git desta pasta): "
                              "seus arquivos estão guardados em %s; feche" % self.copia())
        trava.unlink()
        self.assertIn("eu a desfiz", disciplinas.novidades(ID)["erro"])
        self.assertEqual(self.estado(), antes)

    def test_trava_de_um_programa_vivo_depois_da_morte(self):
        self.publicar({"README.md": "# Curso v2\n"})
        self.rodar_com("juntar", 1, "morre")
        trava, fim = self.pasta / ".git" / "index.lock", threading.Event()

        def outro_git():
            while not fim.is_set():
                with open(str(trava), "a") as f:
                    f.write("x")
                time.sleep(0.05)
        x = threading.Thread(target=outro_git)
        x.start()
        try:
            time.sleep(0.1)
            disciplinas.novidades(ID)
        finally:
            fim.set()
            x.join()
        self.assertTrue(trava.stat().st_size > 20)  # o mesmo arquivo do comeco ao fim
        self.assertEqual(self.ler("README.md"), "# Curso v1\n")

    def reescrever(self):
        self.git(self.origem, "commit", "-q", "--amend", "-m", "outro historico")
        self.publicar({"README.md": "# Curso v2\n"})

    def test_o_curso_reescreveu_o_historico(self):
        self.escrever("resolucao.py", "meu\n")
        antes = self.estado()
        self.reescrever()
        codigo, saida = self.rodar()
        self.assertEqual((codigo, self.estado()), (1, antes))
        self.assertEqual(self.uma_frase(saida, "Não atualizei"), "Não atualizei, e nada mudou: o curso foi publicado de novo com outro histórico; mude o "
                                                                  "nome desta pasta, que continua com o que é seu, e instale o curso de novo.")
        # sem o registro do git, nao da para saber de quem sao os commits: a frase vale nos dois casos
        shutil.rmtree(str(self.pasta / ".git" / "logs" / "refs" / "remotes"))
        self.assertIn("Não atualizei, e nada mudou: esta pasta tem versões salvas que o curso novo não tem.", self.rodar()[1])

    def test_arquivo_apagado_que_o_aluno_trouxe_de_volta_depois_da_morte(self):
        (self.pasta / "resolucao.py").unlink()
        self.publicar({"resolucao.py": "# v2\n"})
        self.rodar_com("juntar", 1, "morre")
        self.git(self.pasta, "checkout", "--", "resolucao.py")
        self.assertIn("o que você mudou depois ficou como está.", disciplinas.novidades(ID)["erro"])
        self.assertEqual(self.ler("resolucao.py"), "# preencha\n")

    def test_edicao_depois_da_morte_sem_copia(self):
        self.publicar({"README.md": "# Curso v2\n"})
        self.rodar_com("juntado", 1, "morre")
        self.escrever("README.md", "# rabisquei\n")
        self.assertEqual(disciplinas.novidades(ID)["erro"], "A atualização anterior parou no meio, e eu a desfiz: o que você mudou depois ficou como está.")
        self.assertEqual(self.ler("README.md"), "# rabisquei\n")

    def test_desfeita_sem_nada_do_aluno(self):
        self.publicar({"README.md": "# Curso v2\n"})
        antes = self.estado()
        self.rodar_com("juntado", 1, "morre")
        self.assertEqual(disciplinas.novidades(ID)["erro"], "A atualização anterior parou no meio, e eu a desfiz: está tudo como antes dela.")
        self.assertEqual(self.estado(), antes)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "o root escreve em tudo")
    def test_ainda_nao_deu_para_desfazer(self):
        for meu in (False, True):
            self.publicar({"velho/some.py": "a = 2 # %s\n" % meu, "resolucao.py": "# %s\n" % meu})
            if meu:
                self.escrever("resolucao.py", "meu\n")
            antes = self.estado()
            self.rodar_com("juntado", 1, "morre")
            os.chmod(str(self.pasta / "velho"), 0o555)
            frase = disciplinas.novidades(ID)["erro"]
            os.chmod(str(self.pasta / "velho"), 0o775)
            self.assertEqual(frase, "A atualização parou no meio, e ainda não consegui desfazer (some.py está aberto em outro programa ou sem permissão): "
                             + ("seus arquivos estão guardados em %s; " % self.copia() if meu else "")
                             + "feche os programas que usam a pasta do curso e atualize de novo.")
            self.assertIn("eu a desfiz", disciplinas.novidades(ID)["erro"])
            self.assertEqual(self.estado(), antes)

    def test_permissao_volta_ao_desfazer(self):
        os.chmod(str(self.origem / "intocado.txt"), 0o755)
        self.publicar({"README.md": "# Curso v2\n"})
        antes = self.estado()
        self.assertEqual(self.rodar_com("juntado", 1, "cheio")[0], 1)
        self.assertEqual(self.estado(), antes)

    def test_ctrl_c_para_todas(self):
        self.publicar({"README.md": "# Curso v2\n"})
        outra = self.casa / "jornada_dados"
        subprocess.run(["git", "clone", "-q", str(self.origem), str(outra)], check=True, capture_output=True)
        self.git(outra, "reset", "-q", "--hard", "HEAD~1")
        codigo = subprocess.run([sys.executable, "-c", DUBLE.replace('"atualizar", sys.argv[4]', '"atualizar", sys.argv[4], "jornada_dados"'),
                                 "guardar", "1", "sinal", ID, str(self.pasta)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=60).returncode
        self.assertEqual(codigo, 130)
        self.assertEqual((outra / "README.md").read_text(encoding="utf-8"), "# Curso v1\n")

    def test_curso_com_ponto_git_dentro(self):
        self.escrever("resolucao.py", "meu\n")
        blob = self.git(self.origem, "rev-parse", "HEAD:README.md").strip()
        r = subprocess.run(["git", "-C", str(self.origem), "mktree"], input=b"100644 blob " + blob + b"\tHEAD\n", capture_output=True, check=True)
        lista = self.git(self.origem, "ls-tree", "HEAD") + b"040000 tree " + r.stdout.strip() + b"\t.git\n"
        arvore = subprocess.run(["git", "-C", str(self.origem), "mktree"], input=lista, capture_output=True, check=True).stdout.strip().decode()
        self.git(self.origem, "update-ref", "HEAD", self.git(self.origem, "commit-tree", arvore, "-p", "HEAD", "-m", "x").strip().decode())
        antes = self.estado()
        codigo, saida = self.rodar()
        self.assertEqual((codigo, self.estado()), (1, antes), saida)
        self.uma_frase(saida, "Não consegui atualizar (o curso traz um caminho inválido), e deixei tudo como estava antes.")

    def test_ramo_apagado_no_github(self):
        self.git(self.origem, "branch", "aula")
        self.git(self.pasta, "fetch", "-q")
        self.git(self.pasta, "checkout", "-q", "aula")
        self.git(self.origem, "branch", "-D", "aula")
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 1, saida)
        self.assertEqual(self.uma_frase(saida, "Não atualizei"), "Não atualizei, e nada mudou: esta pasta segue a versão «aula», que não existe mais no GitHub; "
                                                                  "mude o nome da pasta, que continua com o que é seu, e instale de novo.")
        self.assertEqual(disciplinas.novidades(ID)["erro"], "Esta pasta está numa versão que não existe no GitHub.")
        self.escrever("resolucao.py", "meu\n")
        self.pasta.rename(self.casa / "outro nome")  # o que a frase manda fazer resolve
        catalogo = self.raiz / "catalogo.json"
        catalogo.write_text(json.dumps({"disciplinas": [{"id": ID, "titulo": "SQL", "repo": str(self.origem), "trilha": "t"}],
                                        "trilhas": [{"id": "t", "titulo": "T"}]}), encoding="utf-8")
        r = subprocess.run([sys.executable, str(APP / "abrir.py"), "instalar", ID], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, env=dict(os.environ, JORNADA_CATALOGO=str(catalogo)), timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.rodar()[0], 0)
        self.na_versao_nova()
        self.assertEqual((self.casa / "outro nome" / "resolucao.py").read_text(encoding="utf-8"), "meu\n")

    def test_git_add_no_lugar_do_curso(self):
        self.escrever("intocado.txt", "meu\n")
        self.git(self.pasta, "add", "intocado.txt")
        (self.pasta / "intocado.txt").unlink()
        self.git(self.origem, "rm", "-q", "intocado.txt")
        self.publicar({"intocado.txt/x.txt": "x\n"})
        antes = self.estado()
        codigo, saida = self.rodar()
        self.assertEqual((codigo, self.estado()), (1, antes), saida)
        self.uma_frase(saida, "Não atualizei, e nada mudou: o curso novo precisa do lugar de intocado.txt, que não está mais na pasta, mas ainda tem uma "
                              "versão sua guardada à parte; se não precisar dela, rode no terminal, na pasta do curso, «git reset -- intocado.txt» e atualize de novo.")
        self.git(self.pasta, "reset", "-q", "--", "intocado.txt")
        self.assertEqual(self.rodar()[0], 0)
        self.na_versao_nova()

    def test_git_mv_do_que_virou_pasta(self):
        # o que a frase manda (mudar o nome), feito com git mv: o curso novo chega inteiro, como no git pull
        self.publicar({"resolucao.py/x.txt": "x\n", "velho": "agora arquivo\n", "README.md": "# Curso v2\n"},
                      tirar=["resolucao.py", "velho/some.py", "velho/muda.py"])
        self.escrever("resolucao.py", "meu\n")
        self.escrever("velho/some.py", "meu tambem\n")
        self.escrever("README.md", "# rabisco\n")  # com um arquivo dele em risco, ha commit de passagem
        self.assertIn("o curso novo precisa do lugar de resolucao.py, que é seu; mude o nome", self.rodar()[1])
        self.git(self.pasta, "mv", "resolucao.py", "minha resolucao.py")
        self.assertIn("o curso novo precisa do lugar da pasta velho, onde há arquivos seus; mude o nome da pasta", self.rodar()[1])
        self.git(self.pasta, "mv", "velho", "meu velho")
        antes = self.estado()
        for etapa in ("juntar", "juntado", "conferir"):
            codigo, saida = self.rodar_com(etapa, 1, "cheio")
            self.assertEqual((codigo, self.estado()), (1, antes), saida)
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.na_versao_nova()
        self.assertEqual((self.ler("resolucao.py/x.txt"), self.ler("velho"), self.ler("README.md")), ("x\n", "agora arquivo\n", "# rabisco\n"))
        self.assertEqual((self.ler("minha resolucao.py"), self.ler("meu velho/some.py")), ("meu\n", "meu tambem\n"))
        self.assertEqual(self.git(self.pasta, "diff", "HEAD", "--name-only", "--diff-filter=D"), b"")

    def test_git_mv_do_que_virou_pasta_sem_outro_arquivo_do_aluno(self):
        self.git(self.pasta, "mv", "resolucao.py", "meu.py")
        self.publicar({"resolucao.py/x.txt": "x\n"}, tirar=["resolucao.py"])
        codigo, saida = self.rodar()
        self.assertEqual((codigo, self.copias()), (0, []), saida)
        self.na_versao_nova()
        self.assertEqual((self.ler("resolucao.py/x.txt"), self.ler("meu.py")), ("x\n", "# preencha\n"))
        self.assertEqual(self.git(self.pasta, "status", "--porcelain"), b"A  meu.py\n")

    def test_outro_ramo_depois_da_morte_nao_prende_o_do_curso(self):
        for vez, etapa in enumerate(("juntado", "preparados")):
            with self.subTest(etapa=etapa):
                self.publicar({"README.md": "# Curso v%d\n" % (vez + 2), "resolucao.py": "# preencha %d\n" % vez})
                self.escrever("resolucao.py", "meu\n")
                velho = self.git(self.pasta, "rev-parse", "HEAD")
                self.rodar_com(etapa, 1, "morre")
                self.assertNotIn(self.git(self.pasta, "rev-parse", "main"), (velho, self.git(self.origem, "rev-parse", "HEAD")))  # o de passagem
                self.git(self.pasta, "checkout", "-q", "-b", "meu-ramo-%d" % vez)
                cabeca, texto = self.git(self.pasta, "rev-parse", "HEAD"), self.ler("README.md")
                self.assertIn("deixei o que há nela como está", disciplinas.novidades(ID)["erro"])
                self.assertEqual((self.git(self.pasta, "rev-parse", "HEAD"), self.ler("README.md"), self.ler("resolucao.py")), (cabeca, texto, "meu\n"))
                self.assertEqual(self.git(self.pasta, "rev-parse", "main"), velho)
                self.git(self.pasta, "checkout", "-q", "-f", "main")
                self.escrever("resolucao.py", "meu\n")
                codigo, saida = self.rodar()
                self.assertEqual(codigo, 0, saida)
                self.na_versao_nova()
                self.assertEqual(self.ler("resolucao.py"), "meu\n")

    def test_commit_no_ramo_do_curso_depois_da_morte_nao_e_mexido(self):
        self.publicar({"README.md": "# Curso v2\n", "resolucao.py": "# v2\n"})
        self.escrever("resolucao.py", "meu\n")
        self.rodar_com("juntado", 1, "morre")
        self.git(self.pasta, "commit", "-q", "--allow-empty", "-m", "dele")
        dele = self.git(self.pasta, "rev-parse", "main")
        self.git(self.pasta, "checkout", "-q", "-b", "outro")
        disciplinas.novidades(ID)
        self.assertEqual(self.git(self.pasta, "rev-parse", "main"), dele)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "o root le tudo")
    def test_arquivo_ilegivel_depois_de_atualizar(self):
        self.publicar({"README.md": "# Curso v2\n", "resolucao.py": "# v2\n"})
        self.escrever("resolucao.py", "meu\n")
        codigo, saida = self.rodar_mexendo(["fim", 1, "os.chmod(topo + '/resolucao.py', 0)"])
        os.chmod(str(self.pasta / "resolucao.py"), 0o644)
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn("Não consegui", saida)
        self.assertEqual(self.uma_frase(saida, "Atualizado:"), "Atualizado: o curso também mudou resolucao.py; ficou valendo o que você salvou por último, "
                                                               "e a versão de quando comecei está em %s." % self.copia())
        self.na_versao_nova()
        self.assertEqual((self.ler("resolucao.py"), self.ler("README.md")), ("meu\n", "# Curso v2\n"))

    def test_o_que_foi_para_as_copias_no_fim_e_dito(self):
        self.publicar({"README.md": "# Curso v2\n", "resolucao.py": "# v2\n"})
        self.escrever("resolucao.py", "meu\n")
        codigo, saida = self.rodar_mexendo(["juntar", 1, "abertos['f'] = open(topo + '/README.md', 'a')"],
                                           ["limpar", 1, "abertos['f'].write('minha nota\\n'); abertos['f'].flush()"])
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(self.uma_frase(saida, "Atualizado:"), "Atualizado: o curso também mudou resolucao.py; ficou valendo o que é seu, com uma cópia em %s; "
                                                               "o que não ficou na pasta do curso está em %s." % (self.copia(), self.copia()))
        self.assertEqual((self.copia() / "README.md").read_text(encoding="utf-8"), "# Curso v1\nminha nota\n")
        self.assertEqual((self.ler("README.md"), self.ler("resolucao.py")), ("# Curso v2\n", "meu\n"))

    def test_o_dialogo_separa_o_que_so_foi_apagado(self):
        self.publicar({"resolucao.py": "# v2\n", "respostas/etapa 1 ação.txt": "sua resposta:\n", "README.md": "# Curso v2\n", "intocado.txt": "outro\n"},
                      tirar=["velho/some.py", "velho/muda.py"])
        self.escrever("resolucao.py", "meu\n")
        self.escrever("velho/muda.py", "meu\n")
        (self.pasta / "respostas" / "etapa 1 ação.txt").unlink()
        (self.pasta / "velho" / "some.py").unlink()  # o curso tambem apagou: nao volta
        self.git(self.pasta, "rm", "-q", "intocado.txt")  # tirou do git: continua fora
        n = disciplinas.novidades(ID)
        self.assertEqual((n["conflito"], n["voltam"], n["erro"]), (["resolucao.py", "velho/muda.py"], ["respostas/etapa 1 ação.txt"], None))
        codigo, saida = self.rodar()  # e o que acontece
        self.assertEqual(codigo, 0, saida)
        self.assertEqual((self.ler("resolucao.py"), self.ler("velho/muda.py"), self.ler("respostas/etapa 1 ação.txt")), ("meu\n", "meu\n", "sua resposta:\n"))
        self.assertFalse((self.pasta / "intocado.txt").exists() or (self.pasta / "velho" / "some.py").exists())


# a funcao do botao, tirada do app.js, com uma pagina de mentira: diz os textos do dialogo, clica em Atualizar e conta o que fez
PAGINA = r'''
const fs = require('fs');
const js = fs.readFileSync(process.argv[1], 'utf8'), novidades = JSON.parse(process.argv[2]);
const inicio = js.indexOf('  async function atualizarDisciplina('), fim = js.indexOf('\n  }\n', inicio) + 4;
const recados = [], sessoes = [], textos = [];
const texto = (x) => x == null ? '' : typeof x === 'string' ? x : x.filhos.map(texto).join('');
const achar = (x, t) => x == null || typeof x === 'string' ? null : x.tag === 'button' && texto(x) === t ? x : x.filhos.map((f) => achar(f, t)).find(Boolean);
const h = (tag, atributos, ...filhos) => ({ tag, atributos: atributos || {}, filhos: filhos.flat(), addEventListener() {} });
const dlg = { filhos: [], replaceChildren(...f) { this.filhos = f; }, addEventListener(_, f) { this.aoFechar = f; }, close() { this.aoFechar(); },
  showModal() { textos.push(...this.filhos.map(texto).filter(Boolean)); setTimeout(() => achar({ filhos: this.filhos }, 'Atualizar').atributos.onclick(), 0); } };
const mundo = { h, $: () => dlg, E: {}, api: async () => novidades, recado: (t, erro) => recados.push([t, !!erro]), renderMarkdown: () => ({ raiz: h('div') }),
  abrirSessao: async (s) => { sessoes.push(s.tipo); return { fim: Promise.resolve(0) }; }, navegar() {} };
const funcao = new Function(...Object.keys(mundo), js.slice(inicio, fim) + '; return atualizarDisciplina;')(...Object.values(mundo));
funcao({ id: 'x', titulo: 'SQL' }, {}).then(() => console.log(JSON.stringify({ textos, recados, sessoes })));
'''


@unittest.skipUnless(shutil.which("node"), "sem node nesta maquina")
class Dialogo(unittest.TestCase):
    def abrir(self, **novidades):
        dados = dict({"commits": ["curso"], "leia": [], "conflito": [], "erro": None}, **novidades)
        r = subprocess.run(["node", "-e", PAGINA, str(APP / "jornada" / "web" / "app.js"), json.dumps(dados)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        saida = json.loads(r.stdout.decode("utf-8"))
        self.assertEqual((saida["recados"], saida["sessoes"]), ([["SQL atualizada.", False]], ["atualizar"]))
        return saida["textos"]

    def test_servidor_aberto_desde_antes_de_atualizar_o_app(self):
        # ele nao manda voltam, e o botao dele ainda roda o git pull: a frase tem de valer para isso
        textos = self.abrir(conflito=["a.py"])
        self.assertIn("Você alterou arquivos que também mudaram, e o git vai recusar a atualização até você guardá-los: a.py", textos)
        self.assertNotIn("voltam", " ".join(textos))

    def test_servidor_novo(self):
        textos = self.abrir(conflito=["a.py"], voltam=["b.py", "c.py"])
        self.assertIn("Você alterou arquivos que também mudaram no curso; ao atualizar, ficam os seus, com uma cópia guardada: a.py", textos)
        self.assertIn("Estes arquivos do curso, que você apagou, voltam: b.py, c.py", textos)
        self.assertNotIn("recusar", " ".join(textos))

    def test_pede_para_salvar_e_fechar_antes(self):
        for novidades in ({"voltam": []}, {}):
            self.assertIn("Salve e feche os arquivos do curso antes de atualizar.", self.abrir(**novidades))


class PeloBotao(Curso):
    def test_o_botao_usa_a_mesma_funcao(self):
        self.pelo_botao()

    def test_com_a_pasta_das_disciplinas_em_caminho_relativo(self):
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(str(self.raiz))
        os.environ["JORNADA_HOME"] = "casa"
        self.pelo_botao()

    def pelo_botao(self):
        self.cenario()
        srv = servidor.criar(0)  # porta livre, escolhida pelo sistema
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.addCleanup(srv.central.fechar_todas)
        porta = srv.server_address[1]
        c = http.client.HTTPConnection("127.0.0.1", porta, timeout=30)
        self.addCleanup(c.close)
        c.request("POST", "/api/sessoes", json.dumps({"tipo": "atualizar", "disciplina": ID, "cols": 500}), {
            "Content-Type": "application/json", "Cookie": "%s=%s" % (servidor.COOKIE, srv.token), "Origin": "http://127.0.0.1:%d" % porta})
        r = c.getresponse()
        self.assertEqual(r.status, 201, r.read())
        s = next(iter(srv.central._sessoes.values()))
        limite = time.time() + 30
        while s.viva and time.time() < limite:
            time.sleep(0.05)
        saida = bytes(s.historico).decode("utf-8")
        self.assertEqual(s.codigo, 0, saida)
        self.uma_frase(saida, "Atualizado:")
        self.conferir_cenario_atualizado()


if __name__ == "__main__":
    unittest.main()
