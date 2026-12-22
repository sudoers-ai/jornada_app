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
if o_que == "outro_disco":  # o .git noutro disco, sem troca de nome nem segundo nome: tudo por copia
    renomear, trocar = os.rename, os.replace
    def rename(a, b):
        raise OSError(errno.EXDEV, "Invalid cross-device link")
    def replace(a, b):
        if os.path.basename(str(a)).isdigit():
            rename(a, b)
        trocar(a, b)
    def link(a, b):
        raise OSError(errno.EPERM, "Operation not permitted")
    os.rename, os.replace, os.link = rename, replace, link
    o_que = "cheio"
sys.exit(cli.main(["atualizar", sys.argv[4]]))
''' % str(APP)

ANTES_DE_MEXER = [("diario", 1), ("copiar", 1), ("copiar", 2), ("copiado", 1)]
MEXENDO = [("guardar", 1), ("guardar", 2), ("guardar", 4), ("indice", 1), ("juntar", 1), ("juntado", 1),
           ("devolver", 1), ("devolver", 2), ("devolver", 3), ("preparados", 1), ("conferir", 1)]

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
        for nome, no_curso in (("run.log", "run.log/x.txt"), ("saida/meu.csv", "saida")):
            with self.subTest(nome=nome):
                self.escrever(nome, "meu\n")
                self.publicar({no_curso: "x\n"})
                antes = self.estado()
                codigo, saida = self.rodar()
                self.assertNotEqual(codigo, 0)
                self.uma_frase(saida, "Não atualizei, e nada mudou: o curso novo precisa do lugar de %s," % nome)
                self.assertEqual(self.estado(), antes)
                (self.pasta / nome).unlink()
                self.assertEqual(self.rodar()[0], 0)

    def test_curso_troca_arquivo_por_pasta(self):
        self.escrever("resolucao.py", "meu\n")
        self.publicar({"resolucao.py": "# v2\n"}, tirar=["intocado.txt", "velho/some.py", "velho/muda.py"])
        self.publicar({"intocado.txt/x.txt": "x\n", "velho": "agora arquivo\n"})
        antes = self.estado()
        for etapa in ("juntado", "devolver"):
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
        self.assertNotEqual(self.rodar_com("devolver", 1, "cheio")[0], 0)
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

    def test_git_noutro_disco(self):
        antes = self.cenario()
        for etapa, vez in (("guardar", 3), ("devolver", 2), ("conferir", 1)):
            codigo, saida = self.rodar_com(etapa, vez, "outro_disco")
            self.assertEqual(codigo, 1, saida)
            self.assertEqual(self.estado(), antes)
            self.sem_restos()
        codigo, saida = self.rodar_com("nenhuma", 1, "outro_disco")
        self.assertEqual(codigo, 0, saida)
        self.conferir_cenario_atualizado()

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
        os.chmod(str(self.pasta / "respostas"), 0o555)
        try:
            codigo, saida = self.rodar()
        finally:
            os.chmod(str(self.pasta / "respostas"), 0o775)
        self.assertEqual(codigo, 1, saida)
        self.uma_frase(saida, "Não consegui atualizar (etapa 1 ação.txt está aberto em outro programa ou sem permissão), e deixei")
        self.assertEqual({k: v for k, v in self.estado().items() if k != "arquivos"}, {k: v for k, v in antes.items() if k != "arquivos"})
        self.assertEqual(self.ler("resolucao.py"), "print('meu')\n")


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

    def test_morte_ao_desfazer(self):
        antes = self.cenario()
        for etapa, vez in [("desfazer", v) for v in range(1, 8)] + [("desfazer_git", 1), ("desfazer_indice", 1), ("desfeito", 1)]:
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
        self.assertEqual(codigo, 1, saida)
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


class PeloBotao(Curso):
    def test_o_botao_usa_a_mesma_funcao(self):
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
