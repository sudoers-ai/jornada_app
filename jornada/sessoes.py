"""Terminais de verdade (PTY) que a pagina mostra.

Cada sessao e um processo com um pseudo-terminal: o shell do aluno, um
`make subir`, um `git clone`. A saida vai para a pagina por um unico canal de
eventos; o que o aluno digita volta por POST. Como e um PTY, comandos
interativos (`make psql`, `docker exec -it`) funcionam.
"""
from __future__ import annotations

import base64
import fcntl
import os
import pty
import queue
import shutil
import signal
import struct
import termios
import threading
import time
from typing import Any, Callable, Dict, List, Optional

HISTORICO_MAX = 400_000  # bytes guardados por sessao, para quem recarrega a pagina
SESSOES_MAX = 12


class Recusa(Exception):
    """Pedido que nao da para atender agora; a mensagem vai direto para a tela."""


class Sessao:
    def __init__(self, id_: str, titulo: str, tipo: str, disciplina: Optional[str], pid: int, fd: int):
        self.id = id_
        self.titulo = titulo
        self.tipo = tipo
        self.disciplina = disciplina
        self.pid = pid
        self.fd = fd
        self.historico = bytearray()
        self.viva = True
        self.codigo: Optional[int] = None
        self.sobe = False  # este comando esta subindo containers
        self.interativo = tipo == "shell"  # o aluno digita nele (a pagina o mostra no Terminal, nao na Saida)
        # chamado quando o processo termina; o que devolver vai junto no evento "fim"
        self.ao_terminar: Optional[Callable[["Sessao"], Optional[Dict[str, Any]]]] = None

    def resumo(self) -> Dict[str, Any]:
        return {"id": self.id, "titulo": self.titulo, "tipo": self.tipo, "disciplina": self.disciplina,
                "viva": self.viva, "codigo": self.codigo, "interativo": self.interativo}


class Central:
    """Dona de todas as sessoes e de quem esta ouvindo."""

    def __init__(self) -> None:
        self._trava = threading.Lock()
        self._sessoes: Dict[str, Sessao] = {}
        self._ouvintes: List["queue.Queue[Dict[str, Any]]"] = []
        self._seq = 0

    # ---------------------------------------------------------------- abrir
    def abrir(self, argv: List[str], cwd: str, titulo: str, tipo: str, disciplina: Optional[str] = None,
              cols: int = 100, linhas: int = 30,
              ao_terminar: Optional[Callable[[Sessao], Optional[Dict[str, Any]]]] = None,
              interativo: Optional[bool] = None) -> Sessao:
        if os.sep not in argv[0] and not shutil.which(argv[0]):
            raise Recusa("O comando %s não está instalado nesta máquina. Rode `jornada doutor` no terminal: "
                         "ele mostra o que falta e como instalar." % argv[0])
        with self._trava:
            vivas = [s for s in self._sessoes.values() if s.viva]
            if len(vivas) >= SESSOES_MAX:
                raise Recusa("Muitos terminais abertos: feche algum antes de abrir outro.")
            self._seq += 1
            id_ = "s%d" % self._seq
        ambiente = dict(os.environ)
        ambiente.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "JORNADA": "1"})
        for nome in ("JORNADA_HOME", "JORNADA_CONFIG"):  # o filho roda noutra pasta: um caminho relativo mudaria de lugar
            if ambiente.get(nome):
                ambiente[nome] = os.path.abspath(os.path.expanduser(ambiente[nome]))
        # tudo que o filho usa e preparado antes do fork: entre o fork e o exec
        # ele so troca de pasta e chama exec
        pid, fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(cwd)
                os.execvpe(argv[0], argv, ambiente)
            except BaseException as e:  # noqa: BLE001 - o filho nunca pode voltar para o servidor
                try:
                    os.write(2, ("jornada: nao consegui executar %s: %s\r\n" % (argv[0], e)).encode())
                finally:
                    os._exit(127)
        _redimensionar(fd, cols, linhas)
        s = Sessao(id_, titulo, tipo, disciplina, pid, fd)
        s.ao_terminar = ao_terminar  # antes de a leitura comecar: um comando rapido pode acabar logo
        if interativo is not None:  # antes do evento "abriu": a pagina decide o painel por ele
            s.interativo = interativo
        with self._trava:
            self._sessoes[id_] = s
        self._publicar({"t": "abriu", "sessao": s.resumo()})
        threading.Thread(target=self._ler, args=(s,), daemon=True, name="pty-" + id_).start()
        return s

    def _ler(self, s: Sessao) -> None:
        while True:
            try:
                dados = os.read(s.fd, 65536)
            except OSError:
                dados = b""
            if not dados:
                break
            with self._trava:
                s.historico += dados
                if len(s.historico) > HISTORICO_MAX:
                    del s.historico[: len(s.historico) - HISTORICO_MAX]
                self._publicar_travado({"t": "saida", "s": s.id, "d": base64.b64encode(dados).decode("ascii")})
        codigo = _esperar(s.pid)
        s.codigo = codigo
        extra = None
        if s.ao_terminar is not None:
            try:
                extra = s.ao_terminar(s)
            except Exception:  # noqa: BLE001 - registrar o resultado nunca derruba o terminal
                extra = None
        with self._trava:
            s.viva = False
            try:
                os.close(s.fd)
            except OSError:
                pass
            evento: Dict[str, Any] = {"t": "fim", "s": s.id, "codigo": codigo}
            if extra:
                evento["trabalho"] = extra
            self._publicar_travado(evento)

    # ------------------------------------------------------------- operacoes
    def _viva(self, id_: str) -> Sessao:
        s = self._sessoes.get(id_)
        if s is None:
            raise KeyError(id_)
        return s

    def escrever(self, id_: str, dados: bytes) -> None:
        s = self._viva(id_)
        if not s.viva:
            return
        while dados:
            try:
                n = os.write(s.fd, dados[:4096])
            except OSError:
                return
            dados = dados[n:]

    def redimensionar(self, id_: str, cols: int, linhas: int) -> None:
        s = self._viva(id_)
        if s.viva:
            try:
                _redimensionar(s.fd, cols, linhas)
            except OSError:
                pass

    def fechar(self, id_: str) -> None:
        """Encerra o processo (se ainda existir) e esquece a sessao."""
        with self._trava:
            s = self._sessoes.pop(id_, None)
        if s is None:
            return
        _matar(s)
        self._publicar({"t": "fechou", "s": id_})

    def fechar_todas(self) -> None:
        with self._trava:
            todas = list(self._sessoes.values())
            self._sessoes.clear()
        for s in todas:
            _matar(s, espera=0.2)

    def subindo(self) -> List[str]:
        """Disciplinas com um comando de subir em andamento (o container pode ainda nem existir)."""
        with self._trava:
            return [s.disciplina for s in self._sessoes.values() if s.viva and s.sobe and s.disciplina]

    # --------------------------------------------------------------- eventos
    def tem_ouvintes(self) -> bool:
        """Ha uma pagina da Jornada aberta agora?"""
        with self._trava:
            return bool(self._ouvintes)

    def ouvir(self) -> "queue.Queue[Dict[str, Any]]":
        """Novo ouvinte. Recebe primeiro o retrato atual, depois o que acontecer."""
        q: "queue.Queue[Dict[str, Any]]" = queue.Queue(maxsize=5000)
        with self._trava:
            q.put({"t": "retrato", "sessoes": [
                dict(s.resumo(), d=base64.b64encode(bytes(s.historico)).decode("ascii"))
                for s in self._sessoes.values()
            ]})
            self._ouvintes.append(q)
        return q

    def parar_de_ouvir(self, q: "queue.Queue[Dict[str, Any]]") -> None:
        with self._trava:
            if q in self._ouvintes:
                self._ouvintes.remove(q)

    def _publicar(self, evento: Dict[str, Any]) -> None:
        with self._trava:
            self._publicar_travado(evento)

    def _publicar_travado(self, evento: Dict[str, Any]) -> None:
        for q in list(self._ouvintes):
            try:
                q.put_nowait(evento)
            except queue.Full:
                # pagina travada ou aba esquecida: solta o ouvinte; ao reconectar
                # ela recebe o retrato de novo
                self._ouvintes.remove(q)
                _esvaziar(q)
                q.put_nowait({"t": "perdeu"})


def _esvaziar(q: "queue.Queue[Dict[str, Any]]") -> None:
    try:
        while True:
            q.get_nowait()
    except queue.Empty:
        pass


def _redimensionar(fd: int, cols: int, linhas: int) -> None:
    cols = max(20, min(int(cols), 500))
    linhas = max(5, min(int(linhas), 300))
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", linhas, cols, 0, 0))


def _esperar(pid: int) -> int:
    try:
        _, status = os.waitpid(pid, 0)
    except ChildProcessError:
        return -1
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return -1


def _matar(s: Sessao, espera: float = 1.0) -> None:
    """SIGHUP no grupo do processo (o que um terminal fechado faz); SIGKILL se insistir."""
    if not s.viva:
        return
    for sinal in (signal.SIGHUP, signal.SIGKILL):
        try:
            os.killpg(s.pid, sinal)
        except (ProcessLookupError, PermissionError):
            return
        limite = time.time() + espera
        while s.viva and time.time() < limite:
            time.sleep(0.05)
        if not s.viva:
            return
