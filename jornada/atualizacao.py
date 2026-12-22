"""Atualiza uma pasta do git (um curso ou o proprio app) sem perder o que o aluno preencheu.

E o "git pull --ff-only" de sempre, com tres cuidados. O arquivo do aluno que o curso novo tambem mexe e copiado
para uma pasta visivel, sai do caminho e volta por cima depois. Antes de mexer em qualquer coisa, um diario diz como
tudo estava; se algo falha, tudo volta. Se o processo morre, a proxima execucao le o diario e desfaz.

  .git/jornada-atualizar/diario.json   so existe durante uma atualizacao (ou depois de uma interrompida)
  .git/jornada-atualizar/indice        o indice do git como estava
  .git/jornada-atualizar/N             o arquivo N da lista do diario, como estava

Os arquivos vao e voltam por troca de nome: devolver nao gasta disco e mantem permissao e data. So biblioteca padrao,
e tudo importado aqui em cima: ao atualizar o proprio app, estes arquivos mudam com o processo no ar.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import caminhos

try:
    import fcntl
except ImportError:  # Windows sem WSL
    fcntl = None  # type: ignore[assignment]
try:
    import msvcrt
except ImportError:
    msvcrt = None  # type: ignore[assignment]

PASTA_COPIAS = "copias_dos_seus_arquivos"
_VAZIOS = ("e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "473a0f4c3be8a93681a267e3b1e9a7dcda1185436fe141f7749120a303721813")
_SUBMODULO = "160000"
_LINK = "120000"

# o que o aluno le: sempre uma frase so
ATUALIZADO = "Atualizado: o curso também mudou %s; ficou valendo o que é seu, com uma cópia em %s."
COM_COMMIT = "Não atualizei, e nada mudou: esta pasta tem versões salvas por você que não são do curso."
NO_LUGAR = "Não atualizei, e nada mudou: o curso novo precisa do lugar de %s, que é seu; mude o nome e atualize de novo."
SEM_REDE = "Não atualizei, e nada mudou: não consegui baixar a versão nova."
FALHOU = "Não consegui atualizar (%s), e deixei tudo como estava antes."
DESFIZ = "A atualização anterior parou no meio, e eu a desfiz: está tudo como antes dela."
DESFIZ_COPIA = "A atualização anterior parou no meio, e eu a desfiz: seus arquivos estão como antes, com uma cópia em %s."
DESFIZ_MUDOU = "A atualização anterior parou no meio, e eu a desfiz: o que você mudou depois ficou como está, e a versão de antes está em %s."
PRESO = ("A atualização parou no meio, e ainda não consegui desfazer (%s): seus arquivos estão guardados em %s; "
         "feche os programas que usam a pasta do curso e atualize de novo.")
OCUPADA = "Não atualizei, e nada mudou: já há uma atualização desta pasta em andamento."


class _Falha(Exception):
    """Nao deu para atualizar; a mensagem e o motivo, para a tela."""


class _NaoAtualiza(Exception):
    """Nem comecou; a mensagem e a frase inteira."""


def _etapa(nome: str) -> None:
    """Marca cada passo. Nao faz nada: os testes trocam por uma falha ou pela morte do processo."""


# ------------------------------------------------------------------------ git
class _Repo:
    def __init__(self, pasta: Path):
        self.trava: Optional[int] = None
        self.topo = str(pasta)
        self.topo = self._linha("rev-parse", "--show-toplevel")
        self.git = self._linha("rev-parse", "--absolute-git-dir")
        self.comum = os.path.join(self.topo, self._linha("rev-parse", "--git-common-dir"))
        self.area = os.path.join(self.git, "jornada-atualizar")
        self.diario = os.path.join(self.area, "diario.json")
        self.indice = os.path.join(self.git, "index")

    def rodar(self, *args: str, entrada: bytes = b"", mostrar: bool = False, indice: Optional[str] = None) -> "subprocess.CompletedProcess[bytes]":
        """Roda o git longe do Ctrl+C e da janela fechada: quem decide parar e este processo, entre um passo e outro.

        A trava vai junto: se este processo morrer, ela so se solta quando o git terminar.
        """
        extra: Dict[str, Any] = {}
        if os.name == "nt":
            extra["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            extra["start_new_session"] = True
            if self.trava is not None:
                extra["pass_fds"] = (self.trava,)
        ambiente = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
        if indice:
            ambiente["GIT_INDEX_FILE"] = indice
        saida = None if mostrar else subprocess.PIPE
        return subprocess.run(["git", "-C", self.topo, "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "core.fsmonitor=false",
                               "-c", "merge.autoStash=false"] + list(args), input=entrada, stdout=saida, stderr=saida, env=ambiente, **extra)

    def ler(self, *args: str, entrada: bytes = b"", indice: Optional[str] = None) -> bytes:
        r = self.rodar(*args, entrada=entrada, indice=indice)
        if r.returncode != 0:
            linhas = r.stderr.decode("utf-8", "replace").strip().splitlines()
            raise _Falha("o git respondeu: " + (linhas[-1] if linhas else "erro %d" % r.returncode))
        return r.stdout

    def _linha(self, *args: str) -> str:
        return os.fsdecode(self.ler(*args)).rstrip("\r\n")

    def commit(self, nome: str) -> Optional[str]:
        r = self.rodar("rev-parse", "--verify", "-q", nome + "^{commit}")
        return r.stdout.decode("ascii").strip() if r.returncode == 0 else None

    def arvore(self, commit: str) -> Dict[str, Tuple[str, str]]:
        """Os arquivos de um commit: caminho -> (modo, id do conteudo)."""
        saida = {}
        for item in self.ler("ls-tree", "-r", "-z", commit).split(b"\0"):
            if item:
                info, nome = item.split(b"\t", 1)
                modo, _, id_ = info.decode("ascii").split()
                saida[os.fsdecode(nome)] = (modo, id_)
        return saida

    def no_indice(self, indice: Optional[str] = None) -> Dict[str, Tuple[str, str]]:
        """O mesmo, do indice. Arquivo em conflito (um merge do aluno no meio) aparece com o modo "conflito"."""
        saida = {}
        for item in self.ler("ls-files", "-s", "-z", indice=indice).split(b"\0"):
            if item:
                info, nome = item.split(b"\t", 1)
                modo, id_, lado = info.decode("ascii").split()
                saida[os.fsdecode(nome)] = (modo, id_) if lado == "0" else ("conflito", id_)
        return saida

    def por_no_indice(self, entradas: Dict[str, Optional[Tuple[str, str]]], zero: str) -> None:
        """Troca (ou tira, com None) entradas do indice, sem tocar nos arquivos."""
        if entradas:
            linhas = [("%s %s\t" % (e or ("0", zero))).encode("ascii") + os.fsencode(p) + b"\0" for p, e in entradas.items()]
            self.ler("update-index", "-z", "--index-info", entrada=b"".join(linhas))

    def mudados(self) -> set:
        """O que o aluno mudou nos arquivos do curso, com ou sem git add."""
        saida = set()
        for args in ((), ("--cached",)):
            lista = self.ler("diff", *args, "--name-only", "--no-renames", "--no-ext-diff", "-z", "HEAD", "--")
            saida |= {os.fsdecode(n) for n in lista.split(b"\0") if n}
        return saida

    def caminho(self, p: str) -> str:
        return os.path.join(self.topo, *p.split("/"))


def _travar(repo: _Repo, espera: float) -> bool:
    """Uma atualizacao por vez em cada pasta. O sistema solta a trava sozinho quando o processo morre."""
    fd = os.open(os.path.join(repo.git, "jornada-atualizar.trava"), os.O_RDWR | os.O_CREAT, 0o600)
    limite = time.time() + espera
    while True:
        try:
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            elif msvcrt is not None:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            break
        except OSError as e:
            if e.errno not in (errno.EAGAIN, errno.EACCES, errno.EDEADLK):
                break  # este disco nao tem trava: segue sem ela
            if time.time() >= limite:
                os.close(fd)
                return False
            time.sleep(0.1)
    repo.trava = fd
    return True


def _soltar(repo: _Repo) -> None:
    if repo.trava is not None:
        os.close(repo.trava)
        repo.trava = None


# ------------------------------------------------------------------- arquivos
def _retrato(caminho: str) -> Optional[Dict[str, str]]:
    """O que ha neste caminho: tipo e, para arquivo e link, a impressao digital do conteudo. None: nada."""
    try:
        st = os.lstat(caminho)
    except (FileNotFoundError, NotADirectoryError):
        return None
    if stat.S_ISLNK(st.st_mode):
        return {"t": "link", "h": hashlib.sha256(os.fsencode(os.readlink(caminho))).hexdigest()}
    if stat.S_ISREG(st.st_mode):
        h = hashlib.sha256()
        with open(caminho, "rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                h.update(bloco)
        return {"t": "arquivo", "h": h.hexdigest()}
    return {"t": "pasta" if stat.S_ISDIR(st.st_mode) else "outro"}


def _teimar(acao: Any, *args: Any) -> None:
    """No Windows, antivirus e indexador seguram um arquivo por um instante: tenta de novo antes de desistir."""
    for vez in range(10 if os.name == "nt" else 1, 0, -1):
        try:
            acao(*args)
            return
        except PermissionError:
            if vez == 1:
                raise
            time.sleep(0.1)


def _apagar(caminho: str) -> None:
    try:
        _teimar(os.unlink, caminho)
    except FileNotFoundError:
        pass
    except PermissionError:
        if os.name != "nt" or os.path.islink(caminho):
            raise
        os.chmod(caminho, stat.S_IWRITE)  # "somente leitura"
        os.unlink(caminho)


def _copiar(origem: str, destino: str, antes: Dict[str, str]) -> None:
    """Copia e confere, lendo de volta. O destino nao pode existir."""
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if antes["t"] == "link":
        alvo = os.readlink(origem)
        try:
            os.symlink(alvo, destino)
            return
        except OSError as e:
            if e.errno == errno.ENOSPC:
                raise
        with open(destino, "xb") as g:  # Windows sem permissao para criar link: guarda para onde ele aponta
            g.write(os.fsencode(alvo))
        return
    with open(origem, "rb") as f, open(destino, "xb") as g:
        shutil.copyfileobj(f, g, 1 << 20)
        g.flush()
        os.fsync(g.fileno())
    try:
        shutil.copystat(origem, destino)
    except OSError:
        pass  # a data e a permissao; o conteudo e o que se confere
    if _retrato(destino) != antes:
        raise _Falha("%s mudou durante a cópia" % os.path.basename(origem))


def _tirar_pastas_vazias(pastas: List[str]) -> None:
    for p in sorted(set(pastas), key=len, reverse=True):
        try:
            os.rmdir(p)
        except OSError:
            pass  # nao existe, ou tem algo dentro


def _gravar_diario(repo: _Repo, d: Dict[str, Any]) -> None:
    tmp = repo.diario + ".tmp"
    with open(tmp, "w", encoding="ascii") as f:
        json.dump(d, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, repo.diario)


def _fechar_diario(repo: _Repo) -> None:
    """Daqui em diante nao ha mais o que desfazer."""
    _apagar(repo.diario)
    _etapa("fim")
    shutil.rmtree(repo.area, ignore_errors=True)


# --------------------------------------------------------------- o que e do aluno
def _pais(p: str) -> List[str]:
    partes = p.split("/")
    return ["/".join(partes[:i]) for i in range(1, len(partes))]


def _mesmo_arquivo_do_curso(repo: _Repo, p: str, velha: Dict[str, Any]) -> bool:
    """Mac e Windows: o curso so trocou maiusculas do nome, e o que esta no disco e o arquivo antigo dele."""
    pasta, nome = os.path.split(repo.caminho(p))
    igual = lambda x: unicodedata.normalize("NFC", x)  # noqa: E731
    nomes = [igual(n) for n in os.listdir(pasta)]
    if igual(nome) in nomes:
        return False
    prefixo = p[: -len(p.rsplit("/", 1)[-1])]
    return any(n.lower() == igual(nome).lower() and prefixo + n in velha for n in nomes)


def _planejar(repo: _Repo, velho: str, novo: str) -> Dict[str, Any]:
    """Olha, sem mexer: cada caminho que o curso novo muda, como ele esta agora e se e do aluno."""
    velha, nova, indice = repo.arvore(velho), repo.arvore(novo), repo.no_indice()
    mudados = repo.mudados()
    # so a data ou o fim de linha mudou (um editor salvou de novo): o conteudo e o do curso, mas o git recusaria
    regravados = {os.fsdecode(n) for n in repo.ler("diff-files", "--name-only", "-z").split(b"\0") if n}
    itens: List[Dict[str, Any]] = []
    limpar: Dict[str, Any] = {}     # entradas do indice que o git recusaria
    preparados: Dict[str, Any] = {}  # e o que o aluno tinha nelas (git add, git rm), para devolver
    pastas_novas = set()
    pastas_do_curso = {q for p in nova for q in _pais(p)}
    for p in sorted(p for p in set(velha) | set(nova) if velha.get(p) != nova.get(p)):
        if ".." in p.split("/"):
            raise _Falha("o curso traz um caminho inválido")
        if _SUBMODULO in (velha.get(p, ("",))[0], nova.get(p, ("",))[0]):
            continue
        antes: Optional[Dict[str, str]] = None
        for q in _pais(p):
            no_pai = _tipo(repo.caminho(q))
            if no_pai is None:
                pastas_novas.add(q)
            elif no_pai != "pasta":
                if q not in velha or q in mudados:
                    raise _NaoAtualiza(NO_LUGAR % q)
                pastas_novas.add(q)  # era arquivo do curso e vira pasta
                break
        else:
            antes = _retrato(repo.caminho(p))
        if antes and antes["t"] == "outro":
            raise _NaoAtualiza(NO_LUGAR % p)
        if antes and antes["t"] == "pasta":
            _conferir_pasta(repo, p, velha, mudados)
            antes = None
        if antes and p not in velha and p not in indice and _mesmo_arquivo_do_curso(repo, p, velha):
            antes = None
        mexeu_indice = indice.get(p) != velha.get(p)
        if p in velha:
            # so apagou o arquivo, sem git rm: nao ha o que guardar, e o curso novo o traz de volta, como sempre
            meu = mexeu_indice or (p in mudados and antes is not None)
        else:
            meu = antes is not None or mexeu_indice
        if meu and p not in nova and (p in pastas_do_curso or any(q in nova for q in _pais(p))):
            raise _NaoAtualiza(NO_LUGAR % p)
        if mexeu_indice:
            limpar[p] = velha.get(p)
            # git add -N: o indice so anota o nome, com conteudo vazio; nao e uma versao do aluno
            if p in velha or p not in indice or indice[p][1] not in _VAZIOS:
                preparados[p] = indice.get(p)
        itens.append({"p": p, "antes": antes, "meu": meu, "sai": meu or p in regravados})
    return {"velho": velho, "novo": novo, "itens": itens, "pastas_novas": sorted(pastas_novas),
            "limpar": limpar, "preparados": preparados, "copia": None}


def _tipo(caminho: str) -> Optional[str]:
    try:
        return "pasta" if stat.S_ISDIR(os.lstat(caminho).st_mode) else "outro"
    except (FileNotFoundError, NotADirectoryError):
        return None


def _conferir_pasta(repo: _Repo, p: str, velha: Dict[str, Any], mudados: set) -> None:
    """O curso quer um arquivo onde ha uma pasta: so passa se dentro dela tudo for do curso, sem mudanca."""
    if p in velha:
        raise _NaoAtualiza(NO_LUGAR % p)
    raiz = repo.caminho(p)
    for atual, pastas, arquivos in os.walk(raiz):
        for n in arquivos + [x for x in pastas if os.path.islink(os.path.join(atual, x))]:
            r = os.path.relpath(os.path.join(atual, n), repo.topo).replace(os.sep, "/")
            if r not in velha or r in mudados:
                raise _NaoAtualiza(NO_LUGAR % r)


# ------------------------------------------------------------------ atualizar
def _guardar(repo: _Repo, d: Dict[str, Any], nome: str) -> None:
    """A copia visivel, conferida, e o diario. Ate o fim daqui, nada do aluno nem do curso foi tocado."""
    shutil.rmtree(repo.area, ignore_errors=True)  # sobra de uma que ja terminou: sem diario, nada ali faz falta
    os.makedirs(repo.area)
    meus = [i for i in d["itens"] if i["meu"] and i["antes"]]
    d["fase"] = "copiando"
    if meus:
        base = caminhos.pasta() / PASTA_COPIAS
        topo = Path(repo.topo).resolve()
        if topo == base or topo in base.parents:
            base = topo.parent / PASTA_COPIAS  # fora do repositorio: o git nao pode ve-la
        base.mkdir(parents=True, exist_ok=True)
        marca = str(base / ("%s_%s" % (nome, time.strftime("%Y-%m-%d_%Hh%Mm%S"))))
        vez, d["copia"] = 1, marca
        while os.path.lexists(d["copia"]):
            vez += 1
            d["copia"] = "%s_%d" % (marca, vez)
    _etapa("diario")
    _gravar_diario(repo, d)
    for i in meus:
        _etapa("copiar")
        _copiar(repo.caminho(i["p"]), os.path.join(d["copia"], *i["p"].split("/")), i["antes"])
    _etapa("copiado")
    d["tem_indice"] = os.path.exists(repo.indice)
    if d["tem_indice"]:
        _copiar(repo.indice, os.path.join(repo.area, "indice"), _retrato(repo.indice) or {})
    d["fase"] = "mexendo"
    _gravar_diario(repo, d)


def _aplicar(repo: _Repo, d: Dict[str, Any], parar: List[int]) -> None:
    """Tira do caminho, avanca e devolve. Qualquer excecao aqui leva ao _desfazer."""
    for n, i in enumerate(d["itens"]):
        if not i["antes"]:
            continue
        _etapa("guardar")
        origem, guardado = repo.caminho(i["p"]), os.path.join(repo.area, str(n))
        if i["sai"]:
            try:
                _teimar(os.rename, origem, guardado)
            except OSError as e:
                if e.errno != errno.EXDEV:
                    raise
                _copiar(origem, guardado, i["antes"])
                _apagar(origem)
        else:
            # o do curso fica no lugar ate o git troca-lo; um segundo nome para o mesmo arquivo basta para voltar
            try:
                if i["antes"]["t"] == "link":
                    raise OSError(errno.EPERM, "link")
                os.link(origem, guardado)
            except OSError:
                _copiar(origem, guardado, i["antes"])
    _etapa("indice")
    repo.por_no_indice(d["limpar"], "0" * len(d["velho"]))
    _etapa("juntar")
    if parar:
        raise _Falha("foi interrompido")
    codigo = repo.rodar("merge", "--ff-only", d["novo"], mostrar=True).returncode
    _etapa("juntado")
    if codigo != 0 or repo.commit("HEAD") != d["novo"]:
        raise _Falha("o git não conseguiu trazer a versão nova")
    velha, nova = repo.arvore(d["velho"]), repo.arvore(d["novo"])
    for n, i in enumerate(d["itens"]):
        if not i["meu"]:
            continue
        _etapa("devolver")
        destino, agora = repo.caminho(i["p"]), _retrato(repo.caminho(i["p"]))
        if agora and not _do_curso(repo, d, i["p"], agora, velha, nova):
            continue  # um programa salvou de novo neste meio-tempo: vale o mais novo, e o de antes esta na copia
        if i["antes"]:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            _mover_de_volta(repo, d, n, i)
        elif agora and d["preparados"].get(i["p"], "") is None:
            _apagar(destino)  # o aluno tinha tirado do git (git rm)
    _etapa("preparados")
    repo.por_no_indice(d["preparados"], "0" * len(d["velho"]))
    _etapa("conferir")


def _mover_de_volta(repo: _Repo, d: Dict[str, Any], n: int, i: Dict[str, Any]) -> None:
    """Poe no lugar o arquivo como era: o guardado; na falta dele, a copia visivel; e o do curso, tambem do git."""
    destino, guardado = repo.caminho(i["p"]), os.path.join(repo.area, str(n))
    if _retrato(guardado) == i["antes"]:
        try:
            _teimar(os.replace, guardado, destino)
            return
        except OSError as e:
            if e.errno != errno.EXDEV:
                raise
        fonte = guardado
    else:
        fonte = os.path.join(d["copia"], *i["p"].split("/")) if d["copia"] and i["meu"] else ""
    tmp = _provisorio(repo, n, i)
    _apagar(tmp)
    if fonte and _retrato(fonte) == i["antes"]:
        _copiar(fonte, tmp, i["antes"])
    elif not i["meu"]:
        with open(tmp, "xb") as g:
            g.write(repo.ler("cat-file", "--filters", d["velho"] + ":" + i["p"]))
    else:
        raise _Falha("não achei a cópia de " + i["p"])
    _teimar(os.replace, tmp, destino)


def _provisorio(repo: _Repo, n: int, i: Dict[str, Any]) -> str:
    return os.path.join(os.path.dirname(repo.caminho(i["p"])), ".jornada-%d.tmp" % n)


def _do_curso(repo: _Repo, d: Dict[str, Any], p: str, agora: Dict[str, str], velha: Dict[str, Any], nova: Dict[str, Any]) -> bool:
    """O que esta no disco e do curso (versao velha ou nova, inteira ou cortada no meio pelo git)?

    O que nao for e trabalho do aluno, e nunca se escreve por cima dele.
    """
    if agora["t"] not in ("arquivo", "link"):
        return False
    caminho = repo.caminho(p)
    if agora["t"] == "link":
        tem = os.fsencode(os.readlink(caminho))
    else:
        with open(caminho, "rb") as f:
            tem = f.read()
    for commit, arvore in ((d["novo"], nova), (d["velho"], velha)):
        if p not in arvore or (agora["t"] == "link" and arvore[p][0] != _LINK):
            continue
        texto = repo.ler("cat-file", "blob", arvore[p][1])
        if agora["t"] == "link":
            if texto == tem:
                return True
            continue
        no_disco = texto if arvore[p][0] == _LINK else repo.ler("cat-file", "--filters", commit + ":" + p)
        if no_disco.startswith(tem) or _sem_cr(texto).startswith(_sem_cr(tem)):
            return True
    return False


def _sem_cr(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n").rstrip(b"\r")


# ------------------------------------------------------------------- desfazer
def _desfazer(repo: _Repo, d: Dict[str, Any]) -> bool:
    """Volta arquivos, indice e HEAD ao que eram. Pode rodar de novo se parar no meio.

    Devolve True se algum arquivo tinha trabalho mais novo do aluno e por isso ficou como esta.
    """
    if d["fase"] == "copiando":
        _descartar_copia(repo, d)
        _fechar_diario(repo)
        return False
    _tirar_travas_velhas(repo)
    velha, nova = repo.arvore(d["velho"]), repo.arvore(d["novo"])
    ficou, erros = False, []
    voltar = []
    for n, i in enumerate(d["itens"]):  # primeiro sai o que chegou: libera disco e abre lugar
        try:
            _apagar(_provisorio(repo, n, i))
            agora = _retrato(repo.caminho(i["p"]))
            if agora == i["antes"] or (agora and agora["t"] == "pasta" and not i["antes"]):
                continue
            if agora and agora["t"] == "pasta":
                voltar.append((n, i))
                continue
            if agora and not _do_curso(repo, d, i["p"], agora, velha, nova):
                ficou = True
                continue
            if i["antes"]:
                voltar.append((n, i))
            else:
                _etapa("desfazer")
                _apagar(repo.caminho(i["p"]))
        except (OSError, _Falha) as e:
            erros.append(e)
    _tirar_pastas_vazias([repo.caminho(p) for p in d["pastas_novas"]])
    for n, i in voltar:
        try:
            _etapa("desfazer")
            os.makedirs(os.path.dirname(repo.caminho(i["p"])), exist_ok=True)
            _mover_de_volta(repo, d, n, i)
        except (OSError, _Falha) as e:
            erros.append(e)
    if erros:
        raise erros[0]
    _etapa("desfazer_git")
    cabeca = repo.commit("HEAD")
    if cabeca in (d["velho"], d["novo"]):  # outro commit: o aluno seguiu a vida depois; o git fica como ele deixou
        if cabeca == d["novo"]:
            repo.ler("update-ref", "-m", "jornada: atualizacao desfeita", "HEAD", d["velho"], d["novo"])
        _etapa("desfazer_indice")
        _voltar_indice(repo, d, velha, nova)
    _etapa("desfeito")
    return ficou


def _voltar_indice(repo: _Repo, d: Dict[str, Any], velha: Dict[str, Any], nova: Dict[str, Any]) -> None:
    guardado = os.path.join(repo.area, "indice")
    if not d["tem_indice"]:
        _apagar(repo.indice)
        return
    if not os.path.exists(guardado):
        return  # ja voltou, numa tentativa que parou depois disto
    era = repo.no_indice(guardado)
    try:
        esta = repo.no_indice()
    except _Falha:
        esta = {}
    chegou = {i["p"] for i in d["itens"]}
    diferente = {p for p in set(era) | set(esta) if era.get(p) != esta.get(p)}
    nosso = {p for p in diferente if p in chegou and esta.get(p) in (None, velha.get(p), nova.get(p))}
    if diferente == nosso or not esta:
        _teimar(os.replace, guardado, repo.indice)
    else:  # o aluno usou git add depois: so voltam as entradas que esta atualizacao trocou
        repo.por_no_indice({p: era.get(p) for p in nosso}, "0" * len(d["velho"]))


def _tirar_travas_velhas(repo: _Repo) -> None:
    """O git morto no meio deixa *.lock, e ai nenhum git roda mais. Antes do diario nao havia index.lock: este e nosso."""
    inicio = os.stat(repo.diario).st_mtime
    ramo = repo.rodar("symbolic-ref", "-q", "HEAD").stdout.decode("utf-8", "replace").strip()
    for trava in [os.path.join(repo.git, n + ".lock") for n in ("index", "HEAD", "ORIG_HEAD")] + \
                 ([os.path.join(repo.comum, *ramo.split("/")) + ".lock"] if ramo else []):
        try:
            if inicio - 2 <= os.stat(trava).st_mtime <= inicio + 600:
                _apagar(trava)
        except FileNotFoundError:
            pass
    if os.path.exists(repo.indice + ".lock"):
        raise _Falha("outro programa está usando o git desta pasta")


def _descartar_copia(repo: _Repo, d: Dict[str, Any]) -> None:
    """Tira a copia que ficou sem uso, arquivo por arquivo, so com o original inteiro no lugar."""
    if not d["copia"]:
        return
    pastas = [d["copia"]]
    for i in d["itens"]:
        if i["meu"] and i["antes"]:
            copia = os.path.join(d["copia"], *i["p"].split("/"))
            pastas += [os.path.join(d["copia"], *q.split("/")) for q in _pais(i["p"])]
            try:
                if _retrato(repo.caminho(i["p"])) == i["antes"]:
                    _apagar(copia)
            except OSError:
                pass
    _tirar_pastas_vazias(pastas + [os.path.dirname(d["copia"])])


def _recuperar(repo: _Repo) -> Optional[Tuple[bool, str]]:
    """Com a trava na mao: desfaz a atualizacao que morreu no meio, se houver."""
    try:
        with open(repo.diario, encoding="ascii") as f:
            d = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        return False, PRESO % (_motivo(e), repo.area)
    try:
        if d["fase"] == "copiando":
            _desfazer(repo, d)
            return None  # morreu antes de mexer em qualquer coisa
        ficou = _desfazer(repo, d)
        _fechar_diario(repo)
    except (OSError, _Falha) as e:
        return False, PRESO % (_motivo(e), d.get("copia") or repo.area)
    if not d["copia"]:
        return True, DESFIZ
    return True, (DESFIZ_MUDOU if ficou else DESFIZ_COPIA) % d["copia"]


def recuperar(pasta: Path) -> Optional[Tuple[bool, str]]:
    """Desfaz uma atualizacao interrompida nesta pasta. None: nao havia; senao, (deu certo?, a frase para a tela)."""
    try:
        repo = _Repo(pasta)
        if not os.path.exists(repo.diario) or not _travar(repo, 0):
            return None  # nada pendente, ou ha uma em andamento agora
    except (OSError, _Falha):
        return None
    try:
        return _recuperar(repo)
    finally:
        _soltar(repo)


# -------------------------------------------------------------------- a funcao
def _motivo(e: Exception) -> str:
    if isinstance(e, OSError):
        if e.errno in (errno.ENOSPC, errno.EDQUOT):
            return "faltou espaço no disco"
        if isinstance(e, PermissionError):
            return "%s está aberto em outro programa ou sem permissão" % os.path.basename(str(e.filename or "um arquivo"))
        return "o computador respondeu: %s" % (e.strerror or e)
    return str(e)


def _nomes(itens: List[Dict[str, Any]]) -> str:
    nomes = [i["p"] for i in itens[:3]] + (["mais %d" % (len(itens) - 3)] if len(itens) > 3 else [])
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def _dizer(frase: str) -> None:
    try:
        print("\n  " + frase, flush=True)
    except (OSError, ValueError):
        pass  # a janela fechou: o trabalho nao para por isso


def atualizar(pasta: Path, nome: Optional[str] = None) -> int:
    """Traz a versao nova para a pasta, com a saida do git na tela. Devolve o codigo de saida."""
    pasta = Path(pasta)
    try:
        sys.stdout.flush()
    except (OSError, ValueError):
        pass
    try:
        repo = _Repo(pasta)
        ramo = repo.commit("@{u}")
    except _Falha:
        ramo = None
    if ramo is None:  # nao e um git, ou o ramo nao tem de onde baixar: o git recusa e explica
        return subprocess.call(["git", "-C", str(pasta), "pull", "--ff-only"])
    try:
        if not _travar(repo, 3):
            _dizer(OCUPADA)
            return 1
        volta = _recuperar(repo)
        if volta:
            _dizer(volta[1])
            if not volta[0]:
                return 1
        return _atualizar(repo, nome or pasta.name)
    except _NaoAtualiza as e:
        _dizer(str(e))
    except (OSError, _Falha) as e:
        _dizer(FALHOU % _motivo(e))
    finally:
        _soltar(repo)
    return 1


def _atualizar(repo: _Repo, nome: str) -> int:
    if subprocess.call(["git", "-C", repo.topo, "fetch"]) != 0:
        if repo.ler("status", "--porcelain", "-z"):
            _dizer(SEM_REDE)
        return 1
    velho, novo = repo.commit("HEAD"), repo.commit("@{u}")
    if not velho or not novo:
        raise _Falha("não achei a versão nova")
    base = repo.rodar("merge-base", velho, novo).stdout.decode("ascii").strip()
    if base != velho and base != novo:
        raise _NaoAtualiza(COM_COMMIT)
    conflito = any(modo == "conflito" for modo, _ in repo.no_indice().values())
    if base == novo or conflito or os.path.exists(os.path.join(repo.git, "MERGE_HEAD")):
        # nada novo, ou um merge do aluno no meio: o git so avisa, sem tocar em nada
        return repo.rodar("merge", "--ff-only", novo, mostrar=True).returncode
    if os.path.exists(repo.indice + ".lock"):
        raise _Falha("outro programa está usando o git desta pasta")
    d = _planejar(repo, velho, novo)
    parar: List[int] = []
    antigos = _ouvir_sinais(parar)
    try:
        try:
            _guardar(repo, d, nome)
            _aplicar(repo, d, parar)
            _fechar_diario(repo)
        except (OSError, _Falha) as e:
            return _voltar_atras(repo, d, e)
    finally:
        for s, antigo in antigos:
            signal.signal(s, antigo)
    meus = [i for i in d["itens"] if i["meu"] and i["antes"]]
    if meus:
        _dizer(ATUALIZADO % (_nomes(meus), d["copia"]))
    return 0


def _voltar_atras(repo: _Repo, d: Dict[str, Any], e: Exception) -> int:
    motivo = _motivo(e)
    if not os.path.exists(repo.diario):
        shutil.rmtree(repo.area, ignore_errors=True)
        if d["copia"]:
            _tirar_pastas_vazias([os.path.dirname(d["copia"])])
        _dizer(FALHOU % motivo)
        return 1
    try:
        if _desfazer(repo, d):
            _fechar_diario(repo)
            _dizer(DESFIZ_MUDOU % d["copia"] if d["copia"] else FALHOU % motivo)
            return 1
        if d["fase"] != "copiando":
            _descartar_copia(repo, d)
            _fechar_diario(repo)
        _dizer(FALHOU % motivo)
    except (OSError, _Falha) as e2:
        _dizer(PRESO % (_motivo(e2), d["copia"] or repo.area))
    return 1


def _ouvir_sinais(parar: List[int]) -> List[Tuple[int, Any]]:
    """Ctrl+C, janela fechada ou kill no meio: anota e para no proximo ponto seguro."""
    antigos = []
    for nome in ("SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK"):
        s = getattr(signal, nome, None)
        if s is None or signal.getsignal(s) == signal.SIG_IGN:
            continue
        try:
            antigos.append((s, signal.signal(s, lambda n, _: parar.append(n))))
        except (OSError, ValueError):
            pass  # fora da thread principal
    return antigos
