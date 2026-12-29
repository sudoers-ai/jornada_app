"""Atualiza uma pasta do git (um curso ou o proprio app) sem perder o que o aluno preencheu.

E o "git pull --ff-only" de sempre, com estes cuidados. O arquivo do aluno que o curso novo tambem mexe ganha uma copia
numa pasta visivel e NUNCA SAI DO LUGAR: o git recebe um commit de passagem, igual ao curso novo menos nesses caminhos, e
por isso nem olha para eles; depois o indice e o HEAD vao para o curso novo. Quem salva no meio, ou segue com o arquivo
aberto, salva no arquivo de verdade. Antes de mexer em qualquer coisa, um diario diz como tudo estava; se algo falha, tudo
volta. Se o processo morre, a proxima execucao le o diario e desfaz.

  .git/jornada-atualizar/diario.json   so existe durante uma atualizacao (ou depois de uma interrompida)
  .git/jornada-atualizar/fim.json      o mesmo diario, quando so falta limpar: dali em diante nada mais se desfaz
  .git/jornada-atualizar/indice        o indice do git como estava
  .git/jornada-atualizar/N             o guardado: um segundo nome para o arquivo N da lista do diario, que o git vai trocar
  .git/jornada-atualizar/N.sK          o que saiu do lugar do arquivo N para ele voltar

Duas regras valem para tudo que pode ser do aluno:
- nada e apagado nem coberto no lugar: sai por troca de nome, e so entao se confere o que saiu;
- um guardado so e apagado se for igual, byte a byte, ao que esta na pasta ou ao que o curso traz. O que nao for vai para
  a pasta das copias (ver _limpar).

So biblioteca padrao, e tudo importado aqui em cima: ao atualizar o proprio app, estes arquivos mudam com o processo no ar.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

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
INTERROMPIDA = 130  # o codigo de saida de quem parou com Ctrl+C
_VAZIOS = ("e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "473a0f4c3be8a93681a267e3b1e9a7dcda1185436fe141f7749120a303721813")
_SUBMODULO = "160000"
_LINK = "120000"
_COPIANDO = ".jornada-copiando.tmp"  # uma copia pela metade tem este nome; com o nome certo, esta inteira

# o que o aluno le: sempre uma frase so
ATUALIZADO = "Atualizado: o curso também mudou %s; ficou valendo o que é seu, com uma cópia em %s."
ATUALIZADO_MUDOU = "Atualizado: o curso também mudou %s; ficou valendo o que você salvou por último, e a versão de quando comecei está em %s."
COM_COMMIT = "Não atualizei, e nada mudou: esta pasta tem versões salvas por você que não são do curso."
COM_VERSOES = "Não atualizei, e nada mudou: esta pasta tem versões salvas que o curso novo não tem."
REESCRITO = ("Não atualizei, e nada mudou: o curso foi publicado de novo com outro histórico; mude o nome desta pasta, "
             "que continua com o que é seu, e instale o curso de novo.")
NO_LUGAR = "Não atualizei, e nada mudou: o curso novo precisa do lugar de %s, que é seu; mude o nome e atualize de novo."
NA_PASTA = ("Não atualizei, e nada mudou: o curso novo precisa do lugar da pasta %s, onde há arquivos seus; "
            "mude o nome da pasta e atualize de novo.")
NO_GIT_ADD = ("Não atualizei, e nada mudou: o curso novo precisa do lugar de %s, que não está mais na pasta, mas ainda tem uma versão sua "
              "guardada à parte; se não precisar dela, rode no terminal, na pasta do curso, «git reset -- %s» e atualize de novo.")
RAMO_SUMIU = ("Não atualizei, e nada mudou: esta pasta segue a versão «%s», que não existe mais no GitHub; mude o nome da pasta, "
              "que continua com o que é seu, e instale de novo.")
SEM_REDE = "Não atualizei, e nada mudou: não consegui baixar a versão nova."
FALHOU = "Não consegui atualizar (%s), e deixei tudo como estava antes."
MUDOU = ("Não atualizei: houve mudança em %s durante a atualização, e a mais nova ficou valendo; "
         "o resto está como antes, e você pode atualizar de novo.")
FALHOU_MUDOU = ("Não consegui atualizar (%s); houve mudança em %s nesse meio-tempo, e a mais nova ficou valendo; "
                "o resto está como antes.")
FALHOU_SEGUIU = "Não consegui atualizar (%s), e esta pasta mudou de versão no meio: deixei o que há nela como está."
SOBRA = "; o que não ficou na pasta do curso está em %s."  # no fim de outra frase, no lugar do ponto
DESFIZ = "A atualização anterior parou no meio, e eu a desfiz: está tudo como antes dela."
DESFIZ_COPIA = "A atualização anterior parou no meio, e eu a desfiz: seus arquivos estão como antes, com uma cópia em %s."
DESFIZ_MUDOU = "A atualização anterior parou no meio, e eu a desfiz: o que você mudou depois ficou como está."
DESFIZ_MUDOU_COPIA = "A atualização anterior parou no meio, e eu a desfiz: o que você mudou depois ficou como está, e a versão de antes está em %s."
SEGUIU = "A atualização anterior parou no meio, e esta pasta já está em outra versão: deixei o que há nela como está."
SEGUIU_COPIA = ("A atualização anterior parou no meio, e esta pasta já está em outra versão: deixei o que há nela como está, "
                "e uma cópia dos seus arquivos está em %s.")
TERMINOU = "A atualização anterior parou quando já ia terminar, e o que mudou durante ela está em %s."
PRESO = ("A atualização parou no meio, e ainda não consegui desfazer (%s): seus arquivos estão guardados em %s; "
         "feche os programas que usam a pasta do curso e atualize de novo.")
PRESO_SEM_COPIA = ("A atualização parou no meio, e ainda não consegui desfazer (%s): "
                   "feche os programas que usam a pasta do curso e atualize de novo.")
OCUPADA = "Não atualizei, e nada mudou: já há uma atualização desta pasta em andamento."


class _Falha(Exception):
    """Nao deu para atualizar; a mensagem e o motivo, para a tela."""


class _Mudou(_Falha):
    """Um arquivo mudou com a atualizacao no meio. Nao se tenta juntar: desfaz, e fica o que foi salvo por ultimo.

    So acontece com um arquivo que era do curso ao comecar, ou no instante da copia: o do aluno pode mudar a vontade."""

    def __init__(self, p: str):
        super().__init__("%s mudou durante a atualização" % p)
        self.p = p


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
        self.fim = os.path.join(self.area, "fim.json")
        self.indice = os.path.join(self.git, "index")
        # os guardados precisam estar no disco da pasta: so assim o arquivo sai e volta por troca de nome
        outro_disco = os.lstat(self.git).st_dev != os.lstat(self.topo).st_dev
        self.guarda = os.path.join(self.topo, ".jornada-atualizar") if outro_disco else self.area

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

    def por_no_indice(self, entradas: Dict[str, Optional[Tuple[str, str]]], zero: str, indice: Optional[str] = None) -> None:
        """Troca (ou tira, com None) entradas do indice, sem tocar nos arquivos."""
        if entradas:
            linhas = [("%s %s\t" % (e or ("0", zero))).encode("ascii") + os.fsencode(p) + b"\0" for p, e in entradas.items()]
            self.ler("update-index", "-z", "--index-info", entrada=b"".join(linhas), indice=indice)

    def mudados(self) -> set:
        """O que o aluno mudou nos arquivos do curso, com ou sem git add."""
        saida = set()
        for args in ((), ("--cached",)):
            lista = self.ler("diff", *args, "--name-only", "--no-renames", "--no-ext-diff", "-z", "HEAD", "--")
            saida |= {os.fsdecode(n) for n in lista.split(b"\0") if n}
        return saida

    def ramo(self) -> str:
        """O ramo em que a pasta esta (refs/heads/...); vazio se nenhum."""
        return os.fsdecode(self.rodar("symbolic-ref", "-q", "HEAD").stdout).strip()

    def caminho(self, p: str) -> str:
        return os.path.join(self.topo, *p.split("/"))

    def guardado(self, n: int) -> str:
        return os.path.join(self.guarda, str(n))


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
    """Copia e confere, lendo de volta. So ganha o nome certo depois de conferida. O destino nao pode existir."""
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
    tmp = os.path.join(os.path.dirname(destino), _COPIANDO)
    _apagar(tmp)
    try:
        with open(origem, "rb") as f, open(tmp, "xb") as g:
            shutil.copyfileobj(f, g, 1 << 20)
            g.flush()
            os.fsync(g.fileno())
        try:
            shutil.copystat(origem, tmp)
        except OSError:
            pass  # a data e a permissao; o conteudo e o que se confere
        if _retrato(tmp) != antes:
            raise _Mudou(os.path.basename(origem))
        _por(tmp, destino)
    except BaseException:
        _apagar(tmp)
        raise


def _por(origem: str, destino: str) -> None:
    """Troca de nome sem nunca cobrir: se apareceu algo no destino, FileExistsError, e a origem fica onde esta."""
    if os.name != "nt" and stat.S_ISREG(os.lstat(origem).st_mode):
        try:
            os.link(origem, destino)  # o unico jeito de o sistema recusar em vez de cobrir
        except FileExistsError:
            raise
        except OSError:
            pass  # este disco nao tem segundo nome
        else:
            _apagar(origem)
            return
    if os.path.lexists(destino):
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), destino)
    _teimar(os.rename, origem, destino)


def _mesmo(a: str, b: str) -> bool:
    """Dois nomes do mesmo arquivo: apagar um deles nao perde nada."""
    try:
        x, y = os.lstat(a), os.lstat(b)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return x.st_ino != 0 and (x.st_dev, x.st_ino) == (y.st_dev, y.st_ino)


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


def _fechar(repo: _Repo, d: Dict[str, Any]) -> bool:
    """Daqui em diante nao ha mais o que desfazer: so limpar. Devolve True se algo teve de ir para a pasta das copias.

    Se a limpeza parar no meio, o fim.json fica e a proxima execucao a termina.
    """
    if os.path.exists(repo.diario):
        os.replace(repo.diario, repo.fim)
    _etapa("fim")
    try:
        return _limpar(repo, d)
    except (OSError, _Falha):
        return False


def _limpar(repo: _Repo, d: Dict[str, Any]) -> bool:
    """Apaga os guardados, um a um, so os que tem outro igual; o que nao tiver vai para a pasta das copias.

    Aqui so ha arquivo que era do curso, sem mudanca: o do aluno nao sai do lugar. O que difere, alguem escreveu no meio.
    """
    resgatou = False
    arvores: List[Any] = []
    for nome in sorted(os.listdir(repo.guarda)) if os.path.isdir(repo.guarda) else []:
        m = re.match(r"(\d+)(\.s\d+)?$", nome)
        if not m:
            continue
        _etapa("limpar")
        i, guardado = d["itens"][int(m.group(1))], os.path.join(repo.guarda, nome)
        lugar, tem = repo.caminho(i["p"]), _retrato(guardado)
        if not tem or tem["t"] not in ("arquivo", "link"):  # trocaram o arquivo por uma pasta: nao da para comparar
            if tem:
                _resgatar(repo, d, guardado, i["p"])
                resgatou = True
            continue
        sobra = _mesmo(guardado, lugar) or tem in (i["antes"], _no_lugar(repo, i))  # antes: era o do curso, sem mudanca
        if not sobra and m.group(2) and tem["t"] == "arquivo":
            sobra = os.lstat(guardado).st_size == 0  # o git parou antes de escrever
        if not sobra:
            arvores = arvores or [(c, repo.arvore(c)) for c in (d["novo"], d["velho"])]
            sobra = any(_igual_ao_curso(repo, c, a.get(i["p"]), i["p"], guardado) for c, a in arvores)
        if sobra:
            _apagar(guardado)
        else:
            _resgatar(repo, d, guardado, i["p"])
            resgatou = True
    _limpar_area(repo)
    return resgatou


def _limpar_area(repo: _Repo) -> None:
    """Tira so o que e nosso. Guardado que sobrar segura a pasta: ela nao e apagada com algo dentro."""
    if repo.guarda != repo.area and os.path.isdir(repo.guarda):
        _apagar(os.path.join(repo.guarda, ".gitignore"))
        _apagar(os.path.join(repo.guarda, _COPIANDO))
        _tirar_pastas_vazias([repo.guarda])
    for nome in (_COPIANDO, "indice", "passagem", "passagem.lock", "diario.json.tmp", "fim.json"):
        _apagar(os.path.join(repo.area, nome))
    _tirar_pastas_vazias([repo.area])


def _resgatar(repo: _Repo, d: Dict[str, Any], origem: str, p: str) -> None:
    """Poe na pasta das copias, ao lado do que ja houver com o mesmo nome."""
    for _ in range(2):
        if not d["copia"]:
            d["copia"] = _pasta_da_copia(repo, d["nome"])
        destino = os.path.join(d["copia"], *p.split("/"))
        try:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            break
        except (FileExistsError, NotADirectoryError):
            d["copia"] = None  # ha um arquivo no lugar de uma pasta: vai para outra copia
    (base, ext), vez, livre = os.path.splitext(destino), 1, destino
    while os.path.lexists(livre):
        vez += 1
        livre = "%s_%d%s" % (base, vez, ext)
    try:
        _por(origem, livre)
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
        tem = _retrato(origem)
        if not tem or tem["t"] not in ("arquivo", "link"):
            raise
        _copiar(origem, livre, tem)
        if _retrato(origem) != tem:
            raise _Mudou(p)
        _apagar(origem)


def _pasta_da_copia(repo: _Repo, nome: str) -> str:
    """Um nome livre para a copia de agora, ao lado dos cursos. So cria a pasta de fora."""
    base = caminhos.pasta() / PASTA_COPIAS
    topo = Path(repo.topo).resolve()
    if topo == base or topo in base.parents:
        base = topo.parent / PASTA_COPIAS  # fora do repositorio: o git nao pode ve-la
    base.mkdir(parents=True, exist_ok=True)
    marca = str(base / ("%s_%s" % (nome, time.strftime("%Y-%m-%d_%Hh%Mm%S"))))
    vez, livre = 1, marca
    while os.path.lexists(livre):
        vez += 1
        livre = "%s_%d" % (marca, vez)
    return livre


# --------------------------------------------------------------- o que e do aluno
def _pais(p: str) -> List[str]:
    partes = p.split("/")
    return ["/".join(partes[:i]) for i in range(1, len(partes))]


def _nome_no_disco(repo: _Repo, p: str) -> str:
    """O caminho como esta escrito no disco. So difere de p no Mac e no Windows, onde maiuscula e minuscula dao no mesmo."""
    pasta, partes = repo.topo, []
    for parte in p.split("/"):
        nomes = os.listdir(pasta)
        if parte not in nomes and not any(_nfc(n) == _nfc(parte) for n in nomes):
            parte = next((n for n in nomes if _nfc(n).lower() == _nfc(parte).lower()), parte)
        partes.append(parte)
        pasta = os.path.join(pasta, parte)
    return "/".join(partes)


def _nfc(nome: str) -> str:
    return unicodedata.normalize("NFC", nome)


def _no_lugar(repo: _Repo, i: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """O que ha agora no caminho do item. Nunca segue um link no meio do caminho: ali, o tipo e "barrado"."""
    for q in _pais(i["p"]):
        tipo = _tipo(repo.caminho(q))
        if tipo is None:
            return None
        if tipo != "pasta":
            return {"t": "barrado"}
    agora = _retrato(repo.caminho(i["p"]))
    if agora and i.get("par") and _nome_no_disco(repo, i["p"]) != i["p"]:
        return None  # e o outro nome do par
    return agora


def _igual_ao_curso(repo: _Repo, commit: str, entrada: Optional[Tuple[str, str]], p: str, caminho: str) -> bool:
    """O arquivo e, byte a byte, o que o git poria no disco para este commit? So o fim de linha pode ser outro.

    O "git diff" nao basta: com um filtro (nbstripout) ou um assume-unchanged, ele cala sobre o que o aluno mudou.
    """
    agora = _tipo_e_bytes(caminho) if entrada else None
    if agora is None or entrada is None:
        return False
    tipo, tem = agora
    if tipo == "link":
        return entrada[0] == _LINK and repo.ler("cat-file", "blob", entrada[1]) == tem
    if hashlib.new("sha1" if len(entrada[1]) == 40 else "sha256", b"blob %d\0" % len(tem) + tem).hexdigest() == entrada[1]:
        return True
    if entrada[0] == _LINK:
        return False
    no_disco = repo.ler("cat-file", "--filters", commit + ":" + p)
    return no_disco == tem or no_disco.replace(b"\r\n", b"\n") == tem.replace(b"\r\n", b"\n")


def _tipo_e_bytes(caminho: str) -> Optional[Tuple[str, bytes]]:
    try:
        modo = os.lstat(caminho).st_mode
        if stat.S_ISLNK(modo):
            return "link", os.fsencode(os.readlink(caminho))
        if stat.S_ISREG(modo):
            with open(caminho, "rb") as f:
                return "arquivo", f.read()
    except (FileNotFoundError, NotADirectoryError):
        pass
    return None


def _planejar(repo: _Repo, velho: str, novo: str) -> Dict[str, Any]:
    """Olha, sem mexer: cada caminho que o curso novo muda, como ele esta agora e se e do aluno."""
    velha, nova, indice = repo.arvore(velho), repo.arvore(novo), repo.no_indice()
    mudados = repo.mudados()
    # so a data ou o fim de linha mudou (um editor salvou de novo): o conteudo e o do curso, mas o git recusaria
    regravados = {os.fsdecode(n) for n in repo.ler("diff-files", "--name-only", "-z").split(b"\0") if n}
    itens: List[Dict[str, Any]] = []
    preparados: Dict[str, Any] = {}  # o que o aluno tem no indice (git add, git rm)
    pastas_novas = set()
    pastas_do_curso = {q for p in nova for q in _pais(p)}
    pastas_velhas = {q for p in velha for q in _pais(p)}
    pares: Set[str] = set()
    for p in sorted(p for p in set(velha) | set(nova) if velha.get(p) != nova.get(p)):
        if any(x == ".." or x.lower() == ".git" for x in p.split("/")):
            raise _Falha("o curso traz um caminho inválido")
        if _SUBMODULO in (velha.get(p, ("",))[0], nova.get(p, ("",))[0]):
            continue
        antes: Optional[Dict[str, str]] = None
        pais = _pais(p)
        for k, q in enumerate(pais):
            no_pai = _tipo(repo.caminho(q))
            if no_pai is None:
                pastas_novas.add(q)
            elif no_pai != "pasta":
                if q not in velha or q in mudados:
                    raise _NaoAtualiza(NO_LUGAR % q)
                pastas_novas.update(pais[k:])  # era arquivo do curso e vira pasta
                break
            elif q not in pastas_velhas and _nome_no_disco(repo, q) != q:
                pastas_novas.add(q)  # o curso so trocou maiusculas da pasta
        else:
            antes = _retrato(repo.caminho(p))
        if antes and antes["t"] == "outro":
            raise _NaoAtualiza(NO_LUGAR % p)
        if antes and antes["t"] == "pasta":
            _conferir_pasta(repo, p, velha, mudados)
            antes = None
        if antes and p not in velha and p not in indice:
            real = _nome_no_disco(repo, p)
            if real != p:  # o que esta no disco tem outro nome, que aqui da no mesmo lugar
                if real not in velha or real in mudados or indice.get(real) != velha[real] or \
                        not _igual_ao_curso(repo, velho, velha[real], real, repo.caminho(real)):
                    raise _NaoAtualiza(NO_LUGAR % real)
                if real in nova:
                    raise _Falha("o curso traz dois arquivos que neste computador têm o mesmo nome, %s e %s" % (real, p))
                pares |= {p, real}  # o curso so trocou maiusculas do nome
                antes = None
        mexeu_indice = indice.get(p) != velha.get(p)
        if p not in indice and p not in nova and (p in pastas_do_curso or any(q in nova for q in pais)):
            mexeu_indice = False  # a pessoa ja tirou este (git mv, git rm), e no lugar o curso tem pasta, ou o contrario: nada a guardar
        if p in velha:
            # so apagou o arquivo, sem git rm: nao ha o que guardar, e o curso novo o traz de volta, como sempre
            meu = mexeu_indice or (antes is not None and (p in mudados or not _igual_ao_curso(repo, velho, velha[p], p, repo.caminho(p))))
        else:
            meu = antes is not None or mexeu_indice
        if meu and p not in nova:
            vira_arquivo = [q for q in _pais(p) if q in nova]
            if antes and vira_arquivo:
                raise _NaoAtualiza(NA_PASTA % vira_arquivo[0])
            if antes and p in pastas_do_curso:
                raise _NaoAtualiza(NO_LUGAR % p)
            if p in indice and (vira_arquivo or p in pastas_do_curso):
                raise _NaoAtualiza(NO_GIT_ADD % (p, shlex.quote(p)))
        # git add -N: o indice so anota o nome, com conteudo vazio; nao e uma versao do aluno
        if mexeu_indice and (p in velha or p not in indice or indice[p][1] not in _VAZIOS):
            preparados[p] = indice.get(p)
        itens.append({"p": p, "antes": antes, "meu": meu, "regravado": p in regravados and antes is not None and not meu})
    for i in itens:
        i["par"] = i["p"] in pares
    return {"velho": velho, "novo": novo, "ramo": repo.ramo(), "itens": itens, "pastas_novas": sorted(pastas_novas),
            "preparados": preparados, "copia": None, "passo": None}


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
                raise _NaoAtualiza(NA_PASTA % p)


# ------------------------------------------------------------------ atualizar
def _guardar(repo: _Repo, d: Dict[str, Any], nome: str) -> None:
    """A copia visivel, conferida, e o diario. Ate o fim daqui, nada do aluno nem do curso foi tocado."""
    _limpar_area(repo)
    if os.path.lexists(repo.area) or os.path.lexists(repo.guarda):
        raise _Falha("há arquivos guardados de outra atualização em %s" % (repo.guarda if os.path.lexists(repo.guarda) else repo.area))
    os.makedirs(repo.area)
    meus = [i for i in d["itens"] if i["meu"] and i["antes"]]
    d["fase"], d["nome"] = "copiando", nome
    if meus:
        d["copia"] = _pasta_da_copia(repo, nome)
    _etapa("diario")
    _gravar_diario(repo, d)
    for i in meus:
        _etapa("copiar")
        try:
            _copiar(repo.caminho(i["p"]), os.path.join(d["copia"], *i["p"].split("/")), i["antes"])
        except (_Mudou, FileNotFoundError):
            raise _Mudou(i["p"])
    _etapa("copiado")
    if repo.guarda != repo.area:
        os.mkdir(repo.guarda)
        with open(os.path.join(repo.guarda, ".gitignore"), "w", encoding="ascii") as f:
            f.write("*\n")
    d["tem_indice"] = os.path.exists(repo.indice)
    if d["tem_indice"]:
        try:
            _copiar(repo.indice, os.path.join(repo.area, "indice"), _retrato(repo.indice) or {})
        except _Mudou:
            raise _Falha("outro programa está usando o git desta pasta")
    d["fase"] = "mexendo"
    _gravar_diario(repo, d)


def _aplicar(repo: _Repo, d: Dict[str, Any], parar: List[int]) -> None:
    """Avanca o curso em volta dos arquivos do aluno. Qualquer excecao aqui leva ao _desfazer."""
    for n, i in enumerate(d["itens"]):
        if not i["antes"] or i["meu"]:
            continue
        _etapa("guardar")
        # fica no lugar ate o git troca-lo; um segundo nome para o mesmo arquivo basta para voltar
        try:
            if i["antes"]["t"] == "link":
                raise OSError(errno.EPERM, "link")
            os.link(repo.caminho(i["p"]), repo.guardado(n))
        except OSError:
            try:
                _copiar(repo.caminho(i["p"]), repo.guardado(n), i["antes"])
            except (_Mudou, FileNotFoundError):
                raise _Mudou(i["p"])
    velha, nova = repo.arvore(d["velho"]), repo.arvore(d["novo"])
    regravados = [i["p"] for i in d["itens"] if i["regravado"]]
    if regravados:  # o git recusaria so pelo tamanho ou pela data: que ele olhe de novo
        _etapa("regravar")
        repo.ler("update-index", "-z", "--stdin", entrada=b"".join(os.fsencode(p) + b"\0" for p in regravados))
        indice = repo.no_indice()
        for p in regravados:
            if indice.get(p) != velha[p]:
                raise _Mudou(p)  # salvo agora mesmo
    meus = [i["p"] for i in d["itens"] if i["meu"]]
    if meus:
        d["passo"] = _commit_de_passagem(repo, d, meus, velha)
        _gravar_diario(repo, d)
    _etapa("juntar")
    if parar:
        raise _Falha("foi interrompido")
    codigo = repo.rodar("merge", "--ff-only", "--no-overwrite-ignore", d["passo"] or d["novo"], mostrar=True).returncode
    d["git_morreu"] = codigo < 0
    _etapa("juntado")
    if codigo != 0 or repo.commit("HEAD") != (d["passo"] or d["novo"]):
        raise _Falha("o git não conseguiu trazer a versão nova")
    if meus:
        repo.por_no_indice({p: d["preparados"][p] if p in d["preparados"] else nova.get(p) for p in meus}, "0" * len(d["velho"]))
        _etapa("preparados")
        repo.ler("update-ref", "-m", "jornada: atualizacao", "HEAD", d["novo"], d["passo"])
    _etapa("conferir")
    for n, i in enumerate(d["itens"]):
        if i["antes"] and not i["meu"] and _retrato(repo.guardado(n)) != i["antes"]:
            raise _Mudou(i["p"])  # um programa tinha este aberto, e escreveu no que o git tirou


def _commit_de_passagem(repo: _Repo, d: Dict[str, Any], meus: List[str], velha: Dict[str, Any]) -> str:
    """O curso novo, menos nos caminhos do aluno, que ficam como no commit de hoje: ali o git nao tem o que trocar."""
    indice = os.path.join(repo.area, "passagem")
    try:
        repo.ler("read-tree", d["novo"], indice=indice)
        repo.por_no_indice({p: velha.get(p) for p in meus}, "0" * len(d["velho"]), indice)
        arvore = repo.ler("write-tree", indice=indice).decode("ascii").strip()
    finally:
        _apagar(indice)
    quem = ("-c", "user.name=jornada", "-c", "user.email=jornada@localhost", "-c", "commit.gpgsign=false")
    return repo.ler(*quem, "commit-tree", arvore, "-p", d["velho"], "-m", "jornada: atualizacao em andamento").decode("ascii").strip()


def _tirar_chegada(repo: _Repo, d: Dict[str, Any], n: int, i: Dict[str, Any], velha: Dict[str, Any], nova: Dict[str, Any], cortado: bool) -> bool:
    """Tira do lugar o que veio do curso. False: o que esta ali e do aluno, e ficou.

    Confere antes e de novo depois de tirar, porque alguem pode ter salvado entre uma coisa e outra. Com cortado, vale
    tambem o arquivo que o git deixou pela metade; esse nao da para distinguir de um que o aluno encurtou, e o _limpar decide.
    """
    def julgar(caminho: str) -> str:
        # sem nada antes, so a versao nova chegou aqui; a velha, se estiver, foi o aluno que trouxe de volta
        if any(_igual_ao_curso(repo, c, a.get(i["p"]), i["p"], caminho) for c, a in ((d["novo"], nova), (d["velho"], velha if i["antes"] else {}))):
            return "curso"
        if i["antes"] and _retrato(caminho) == i["antes"]:
            return "igual"
        tem = _tipo_e_bytes(caminho) if cortado and i["p"] in nova else None
        if tem and tem[0] == "arquivo" and (not tem[1] or repo.ler("cat-file", "--filters", d["novo"] + ":" + i["p"]).startswith(tem[1])):
            return "cortado"
        return ""

    lugar, vez = repo.caminho(i["p"]), 1
    if not julgar(lugar):
        return False
    while os.path.lexists(repo.guardado(n) + ".s%d" % vez):
        vez += 1
    fora = repo.guardado(n) + ".s%d" % vez
    _teimar(os.rename, lugar, fora)
    _etapa("tirado")
    o_que = julgar(fora)
    if not o_que:
        try:
            _por(fora, lugar)
        except FileExistsError:
            pass  # salvaram de novo: os dois ficam, este vai para a pasta das copias
        return False
    if o_que == "curso":
        _apagar(fora)  # ja: com o disco cheio, desfazer precisa deste espaco
    return True


# ------------------------------------------------------------------- desfazer
def _desfazer(repo: _Repo, d: Dict[str, Any], morte: bool) -> Tuple[List[str], bool]:
    """Volta arquivos, indice e HEAD ao que eram. Pode rodar de novo se parar no meio. No arquivo do aluno, nao toca.

    Devolve o que mudou com a atualizacao no meio e por isso ficou como esta, e se a pasta ja esta em outra versao (o
    aluno fez um commit ou trocou de ramo): ai o que ha nela e dele, e so volta o que falta.
    """
    ficou: List[str] = []
    if d["fase"] == "copiando":
        return ficou, False
    if morte or d.get("git_morreu"):
        _tirar_travas_velhas(repo)
    cabeca = repo.commit("HEAD")
    chegou = [c for c in (d["novo"], d["passo"]) if c]
    seguiu = cabeca not in [d["velho"]] + chegou or repo.ramo() != d["ramo"]
    velha, nova = repo.arvore(d["velho"]), repo.arvore(d["novo"])
    atual = repo.arvore(cabeca) if seguiu and cabeca else {}
    erros: List[Exception] = []
    for n, i in enumerate(d["itens"] if not seguiu else []):  # primeiro sai o que chegou: libera disco e abre lugar
        try:
            agora = _no_lugar(repo, i)
            if i["meu"] or not agora or agora["t"] == "pasta" or _mesmo(repo.guardado(n), repo.caminho(i["p"])):
                continue
            if i["antes"] and not os.path.lexists(repo.guardado(n)):
                continue  # nao foi trocado, ou ja voltou
            _etapa("desfazer")
            if agora["t"] == "barrado" or not _tirar_chegada(repo, d, n, i, velha, nova, cabeca == d["velho"]):
                ficou.append(i["p"])
        except (OSError, _Falha) as e:
            erros.append(e)
    if not seguiu:
        _tirar_pastas_vazias([repo.caminho(p) for p in d["pastas_novas"]])
    for n, i in enumerate(d["itens"]):
        try:
            if not i["antes"] or (seguiu and atual.get(i["p"]) != velha.get(i["p"])):
                continue
            guardado, lugar = repo.guardado(n), repo.caminho(i["p"])
            if not i["meu"] and os.path.lexists(guardado) and _no_lugar(repo, i) is None:
                _etapa("desfazer")
                os.makedirs(os.path.dirname(lugar), exist_ok=True)
                try:
                    _por(guardado, lugar)
                except FileExistsError:
                    pass  # apareceu algo ali agora mesmo: e do aluno
            if _no_lugar(repo, i) != i["antes"]:
                ficou.append(i["p"])
        except (OSError, _Falha) as e:
            erros.append(e)
    if erros:
        raise erros[0]
    _etapa("desfazer_git")
    if seguiu and d["ramo"] and d["passo"] and repo.ramo() != d["ramo"] and repo.commit(d["ramo"]) == d["passo"]:
        # o aluno trocou de ramo, e o da atualizacao ficou no commit de passagem: so o nome volta, sem tocar na pasta
        repo.ler("update-ref", "-m", "jornada: atualizacao desfeita", d["ramo"], d["velho"], d["passo"])
    if not seguiu:
        if cabeca in chegou:
            repo.ler("update-ref", "-m", "jornada: atualizacao desfeita", "HEAD", d["velho"], str(cabeca))
        _etapa("desfazer_indice")
        _voltar_indice(repo, d, velha, nova)
    _etapa("desfeito")
    return sorted(set(ficou)), seguiu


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
    if os.path.exists(repo.indice + ".lock"):
        if era == esta:
            return  # outro programa esta com o indice, e ele ja e o de antes
        raise _Falha("outro programa está usando o git desta pasta")
    chegou = {i["p"] for i in d["itens"]}
    diferente = {p for p in set(era) | set(esta) if era.get(p) != esta.get(p)}
    nosso = {p for p in diferente if p in chegou and esta.get(p) in (None, velha.get(p), nova.get(p))}
    if diferente == nosso or not esta:
        _teimar(os.replace, guardado, repo.indice)
    else:  # o aluno usou git add depois: so voltam as entradas que esta atualizacao trocou
        repo.por_no_indice({p: era.get(p) for p in nosso}, "0" * len(d["velho"]))


def _tirar_travas_velhas(repo: _Repo) -> None:
    """O nosso git, morto no meio, deixa *.lock, e ai nenhum git roda mais.

    So se chama depois de uma morte: git que falha e termina tira a propria trava, e a que houver e de outro programa. A de
    um programa vivo some ou muda logo; por isso so sai a que e daquela hora e fica parada.
    """
    inicio, ramo = os.stat(repo.diario).st_mtime, repo.ramo()
    achadas = {}
    for trava in [os.path.join(repo.git, n + ".lock") for n in ("index", "HEAD", "ORIG_HEAD")] + \
                 ([os.path.join(repo.comum, *ramo.split("/")) + ".lock"] if ramo else []):
        st = _marca(trava)
        if st and inicio - 2 <= st[1] <= inicio + 600:
            achadas[trava] = st
    if achadas:
        time.sleep(2)
    for trava, st in achadas.items():
        if _marca(trava) == st:
            _apagar(trava)


def _marca(caminho: str) -> Optional[Tuple[int, float, int]]:
    try:
        st = os.stat(caminho)
    except (FileNotFoundError, NotADirectoryError):
        return None
    return st.st_ino, st.st_mtime, st.st_size


def _descartar_copia(repo: _Repo, d: Dict[str, Any]) -> None:
    """Tira a copia que ficou sem uso, arquivo por arquivo, so se ela e o que esta no lugar forem iguais."""
    if not d["copia"]:
        return
    pastas = [d["copia"]]
    for i in d["itens"]:
        if i["meu"] and i["antes"]:
            copia = os.path.join(d["copia"], *i["p"].split("/"))
            pastas += [os.path.join(d["copia"], *q.split("/")) for q in _pais(i["p"])]
            try:
                _apagar(os.path.join(os.path.dirname(copia), _COPIANDO))
                if _retrato(copia) == i["antes"] == _no_lugar(repo, i):
                    _apagar(copia)
            except OSError:
                pass
    _tirar_pastas_vazias(pastas + [os.path.dirname(d["copia"])])


def _recuperar(repo: _Repo) -> Optional[Tuple[bool, str]]:
    """Com a trava na mao: desfaz a atualizacao que morreu no meio, se houver."""
    acabou = os.path.exists(repo.fim)
    try:
        with open(repo.fim if acabou else repo.diario, encoding="ascii") as f:
            d = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        return False, PRESO % (_motivo(e), repo.area)
    if acabou:  # morreu ao limpar
        try:
            return (True, TERMINOU % d["copia"]) if _limpar(repo, d) else None
        except (OSError, _Falha) as e:
            return False, FALHOU % _motivo(e)
    try:
        if d["fase"] == "copiando":  # morreu antes de mexer em qualquer coisa
            _descartar_copia(repo, d)
            _fechar(repo, d)
            return None
        ficou, seguiu = _desfazer(repo, d, True)
        tinha_copia = d["copia"]
        resgatou = _fechar(repo, d)
    except (OSError, _Falha) as e:
        return False, _preso(d, e)
    if seguiu:
        frase = SEGUIU_COPIA % d["copia"] if d["copia"] else SEGUIU
    elif ficou:
        frase = DESFIZ_MUDOU_COPIA % d["copia"] if d["copia"] else DESFIZ_MUDOU
    elif tinha_copia:
        frase = DESFIZ_COPIA % tinha_copia
    else:
        frase = DESFIZ
    if resgatou and d["copia"] not in frase:
        frase = _com_sobra(frase, d["copia"])
    return True, frase


def _preso(d: Dict[str, Any], e: Exception) -> str:
    return PRESO % (_motivo(e), d["copia"]) if d.get("copia") else PRESO_SEM_COPIA % _motivo(e)


def _com_sobra(frase: str, copia: str) -> str:
    return frase[:-1] + SOBRA % copia


def recuperar(pasta: Path) -> Optional[Tuple[bool, str]]:
    """Desfaz uma atualizacao interrompida nesta pasta. None: nao havia; senao, (deu certo?, a frase para a tela)."""
    try:
        repo = _Repo(pasta)
        if not (os.path.exists(repo.diario) or os.path.exists(repo.fim)) or not _travar(repo, 0):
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
            nomes = [os.path.basename(str(x)) for x in (e.filename, e.filename2) if x]
            nomes = [x for x in nomes if not re.match(r"\d+(\.s\d+)?$", x)] or ["um arquivo"]  # o guardado so tem numero
            return "%s está aberto em outro programa ou sem permissão" % nomes[0]
        return "o computador respondeu: %s" % (e.strerror or e)
    return str(e)


def _nomes(todos: List[str]) -> str:
    nomes = todos[:3] + (["mais %d" % (len(todos) - 3)] if len(todos) > 3 else [])
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def _dizer(frase: str) -> None:
    try:
        try:
            print("\n  " + frase, flush=True)
        except UnicodeEncodeError:  # nome de arquivo que esta janela nao sabe escrever
            print("\n  " + frase.encode("ascii", "replace").decode("ascii"), flush=True)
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
    if _ramo_sumiu(repo):
        raise _NaoAtualiza(RAMO_SUMIU % repo.ramo().replace("refs/heads/", "", 1))
    velho, novo = repo.commit("HEAD"), repo.commit("@{u}")
    if not velho or not novo:
        raise _Falha("não achei a versão nova")
    base = repo.rodar("merge-base", velho, novo).stdout.decode("ascii").strip()
    if base != velho and base != novo:
        raise _NaoAtualiza(_por_que_nao_avanca(repo, velho))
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
            os.replace(repo.diario, repo.fim)  # atualizado: se nem isto der, desfaz
        except (OSError, _Falha) as e:
            codigo = _voltar_atras(repo, d, e)
            return INTERROMPIDA if parar else codigo
        copia = d["copia"]  # o _fechar pode precisar de outra
        resgatou = _fechar(repo, d)
    finally:
        for s, antigo in antigos:
            signal.signal(s, antigo)
    meus = [i for i in d["itens"] if i["meu"] and i["antes"]]
    if meus:
        try:
            salvou = any(_no_lugar(repo, i) != i["antes"] for i in meus)
        except OSError:
            salvou = True  # nao deu para ler: esta e a frase que vale tenha ele mudado ou nao
        frase = (ATUALIZADO_MUDOU if salvou else ATUALIZADO) % (_nomes([i["p"] for i in meus]), copia)
        _dizer(_com_sobra(frase, d["copia"]) if resgatou else frase)
    elif resgatou:
        _dizer(_com_sobra("Atualizado.", d["copia"]))
    return 0


def _por_que_nao_avanca(repo: _Repo, velho: str) -> str:
    """A pasta tem commits que o curso novo nao tem: sao do aluno, ou o curso e que trocou os dele?"""
    remoto = repo.rodar("rev-parse", "--symbolic-full-name", "@{u}").stdout.decode("utf-8", "replace").strip()
    r = repo.rodar("merge-base", "--fork-point", remoto, velho)  # olha tambem por onde o curso ja passou
    if r.returncode != 0:
        return COM_VERSOES  # o git nao lembra: vale a frase que e verdade nos dois casos
    return REESCRITO if r.stdout.decode("ascii").strip() == velho else COM_COMMIT


def _ramo_sumiu(repo: _Repo) -> bool:
    """O fetch que acabou de rodar nao trouxe o ramo desta pasta. O git guarda a versao antiga dele e cala."""
    try:
        with open(os.path.join(repo.git, "FETCH_HEAD"), "rb") as f:
            return all(b"\tnot-for-merge\t" in linha for linha in f)
    except OSError:
        return False


def ramo_sumiu(pasta: Path) -> bool:
    try:
        return _ramo_sumiu(_Repo(pasta))
    except (OSError, _Falha):
        return False


def _voltar_atras(repo: _Repo, d: Dict[str, Any], e: Exception) -> int:
    motivo = _motivo(e)
    if not os.path.exists(repo.diario):  # nem o diario coube: nada foi tocado
        try:
            _limpar_area(repo)
        except OSError:
            pass
        if d["copia"]:
            _tirar_pastas_vazias([os.path.dirname(d["copia"])])
        _dizer(FALHOU % motivo)
        return 1
    try:
        ficou, seguiu = _desfazer(repo, d, False)
        _descartar_copia(repo, d)
        _fechar(repo, d)
    except (OSError, _Falha) as e2:
        _dizer(_preso(d, e2))
        return 1
    if seguiu:
        frase = FALHOU_SEGUIU % motivo
    elif isinstance(e, _Mudou):
        frase = MUDOU % _nomes(sorted(set(ficou) | {e.p}))
    else:
        frase = FALHOU_MUDOU % (motivo, _nomes(ficou)) if ficou else FALHOU % motivo
    _dizer(_com_sobra(frase, d["copia"]) if d["copia"] and os.path.lexists(d["copia"]) else frase)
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
