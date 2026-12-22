"""Servidor local da Jornada: paginas, conteudo das disciplinas e terminais.

Ele executa comandos na maquina do aluno, entao so atende quem prova que e o
proprio aluno:

  * escuta apenas em 127.0.0.1;
  * exige um token (cookie), novo a cada inicio, que so quem leu ~/.jornada/token
    ou o terminal conhece; o navegador abre com um convite de uso unico, para o
    token nao aparecer na lista de processos;
  * confere o cabecalho Host (um site externo apontando um dominio para
    127.0.0.1 nao passa) e a Origin de quem tenta alterar algo.
"""
from __future__ import annotations

import hmac
import http.client
import json
import mimetypes
import os
import queue
import re
import secrets
import socket
import threading
import time
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlsplit

from . import __version__, ambiente, caminhos, disciplinas, estado, narrativa, noar, trabalho, videos
from .sessoes import Central, Recusa

COOKIE = "jornada_t"
CORPO_MAX = 1024 * 1024
_NOME_PARAM = re.compile(r"^[a-z][a-z0-9_]*$")

CSP_PAGINA = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: https:; media-src 'self' https:; "
    "frame-src https://www.youtube-nocookie.com https://www.youtube.com; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# arquivos vindos dos repositorios nunca rodam script na origem da Jornada
CSP_ARQUIVO = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; sandbox"

PAGINA_SEM_TOKEN = """<!doctype html><html lang="pt-br"><meta charset="utf-8"><title>Jornada</title>
<body style="font:16px/1.6 system-ui,sans-serif;max-width:34rem;margin:18vh auto;padding:0 1.5rem;color:#cfeedd;background:#030806">
<h1 style="font:600 1.3rem ui-monospace,monospace;color:#3dff8f">Abra a Jornada pelo terminal</h1>
<p>Esta página controla comandos na sua máquina, então só abre com o endereço completo
que o comando <code>jornada</code> mostra no terminal (ele termina com <code>?t=…</code>).</p>
<p>Volte ao terminal, copie o endereço e cole aqui no navegador.</p></body></html>"""


CONVITE_SEGUNDOS = 120


def novo_token() -> str:
    """Um token novo a cada inicio: um endereco que vazou ontem nao abre a Jornada de hoje."""
    caminhos.config().mkdir(parents=True, exist_ok=True)
    arq = caminhos.config() / "token"
    tmp = arq.with_name("token.novo")
    try:
        tmp.unlink()
    except FileNotFoundError:
        pass
    tok = secrets.token_urlsafe(32)
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(tok + "\n")
    os.replace(str(tmp), str(arq))
    return tok


def ler_token() -> Optional[str]:
    """O token da Jornada que esta rodando (quem roda `jornada` de novo usa este)."""
    try:
        tok = (caminhos.config() / "token").read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return tok if len(tok) >= 32 else None


def _igual(a: str, b: str) -> bool:
    # compare_digest com str recusa o que nao e ASCII (e dava erro 500): compara os bytes
    return hmac.compare_digest(a.encode("utf-8", "surrogateescape"), b.encode("utf-8"))


class Erro(Exception):
    def __init__(self, codigo: int, mensagem: str, **extra: Any):
        super().__init__(mensagem)
        self.extra = extra
        self.codigo = codigo
        self.mensagem = mensagem


class Jornada(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, endereco: Tuple[str, int], token: str):
        # antes do super(): com a porta ocupada, ele chama server_close(), que usa _parar
        self._parar = threading.Event()
        super().__init__(endereco, Tratador)
        self.token = token
        self.central = Central()
        self.catalogo = disciplinas.carregar_catalogo()
        porta = self.server_address[1]
        # jornada.localhost: no WSL, o cookie fica so nesse nome, longe dos outros servicos em localhost
        self.hosts = {"127.0.0.1:%d" % porta, "localhost:%d" % porta, "jornada.localhost:%d" % porta}
        self._convites: Dict[str, float] = {}
        self._trava_convites = threading.Lock()
        self.origens = {"http://" + h for h in self.hosts}
        threading.Thread(target=self._relogio, daemon=True, name="relogio").start()

    def _relogio(self) -> None:
        """O relogio dos chamados so anda com uma pagina da Jornada aberta."""
        while not self._parar.wait(10):
            try:
                trabalho.tique(self.central.tem_ouvintes())
            except Exception:  # noqa: BLE001 - o relogio nunca derruba o servidor
                pass

    def server_close(self) -> None:
        self._parar.set()
        super().server_close()

    def server_bind(self) -> None:
        # o HTTPServer padrao consulta o DNS reverso do endereco, e no Mac isso leva segundos
        TCPServer.server_bind(self)
        self.server_name, self.server_port = "localhost", self.server_address[1]

    @property
    def url(self) -> str:
        return url_de(self.server_address[1], self.token)

    def convite(self) -> str:
        """Um codigo de uso unico, que vale por 2 minutos, para o navegador abrir a Jornada."""
        c = secrets.token_urlsafe(16)
        with self._trava_convites:
            agora = time.monotonic()
            self._convites = {k: v for k, v in self._convites.items() if v > agora}
            self._convites[c] = agora + CONVITE_SEGUNDOS
        return c

    def usar_convite(self, c: str) -> bool:
        with self._trava_convites:
            validade = next((v for k, v in self._convites.items() if _igual(c, k)), None)
            if validade is None:
                return False
            self._convites = {k: v for k, v in self._convites.items() if not _igual(c, k)}
            return validade > time.monotonic()

    def url_convite(self) -> str:
        return url_de(self.server_address[1], self.convite(), "c")


def url_de(porta: int, token: str, chave: str = "t") -> str:
    # do Windows para o WSL, o encaminhado e o localhost; o navegador resolve *.localhost do mesmo jeito,
    # e o cookie de jornada.localhost nao vai para outros servicos em localhost
    host = "jornada.localhost" if ambiente.eh_wsl() else "127.0.0.1"
    return "http://%s:%d/?%s=%s" % (host, porta, chave, token)


def pedir_convite(porta: int, token: str) -> Optional[str]:
    """Pede um convite a uma Jornada que ja esta rodando (quem roda `jornada` de novo)."""
    try:
        c = http.client.HTTPConnection("127.0.0.1", porta, timeout=3)
        c.request("POST", "/api/convite", headers={"Cookie": "%s=%s" % (COOKIE, token), "Content-Length": "0"})
        r = c.getresponse()
        dados = json.loads(r.read() or b"{}") if r.status == 200 else {}
        c.close()
        return dados.get("c") or None
    except (OSError, ValueError, http.client.HTTPException):
        return None


def ja_aberta(porta: int, tentativas: int = 20) -> Optional[int]:
    """A porta de uma Jornada que ja esta rodando nesta maquina, entre as que criar() tentaria.

    Duas Jornadas no mesmo trabalho.json estragam o relogio dos chamados: quem roda
    `jornada` de novo deve cair na que ja esta aberta.
    """
    for p in range(porta, porta + tentativas):
        try:
            con = http.client.HTTPConnection("127.0.0.1", p, timeout=1)
            con.request("GET", "/", headers={"Host": "127.0.0.1:%d" % p})
            servidor_ = con.getresponse().getheader("Server") or ""
            con.close()
        except (OSError, http.client.HTTPException):
            continue
        if servidor_.startswith("Jornada/"):
            return p
    return None


def criar(porta: int, token: Optional[str] = None, tentativas: int = 20) -> Jornada:
    """Sobe na porta pedida; se estiver ocupada, tenta as seguintes."""
    token = token or novo_token()
    ultimo: Optional[OSError] = None
    for p in range(porta, porta + tentativas):
        try:
            return Jornada(("127.0.0.1", p), token)
        except OSError as e:
            ultimo = e
            if porta == 0:
                break
    raise OSError("nenhuma porta livre entre %d e %d (%s)" % (porta, porta + tentativas - 1, ultimo))


class Tratador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Jornada/" + __version__
    server: Jornada

    def log_message(self, formato: str, *args: Any) -> None:  # silencio: o terminal e do aluno
        if os.environ.get("JORNADA_DEBUG"):
            super().log_message(formato, *args)

    # ---------------------------------------------------------------- entrada
    def do_GET(self) -> None:
        self._atender("GET")

    def do_POST(self) -> None:
        self._atender("POST")

    def do_PUT(self) -> None:
        self._atender("PUT")

    def do_DELETE(self) -> None:
        self._atender("DELETE")

    def _atender(self, metodo: str) -> None:
        try:
            if self.headers.get("Host", "") not in self.server.hosts:
                raise Erro(403, "host nao permitido")
            url = urlsplit(self.path)
            partes = [unquote(p) for p in url.path.split("/") if p]
            consulta = {k: v[0] for k, v in parse_qs(url.query).items()}
            if metodo != "GET":
                origem = self.headers.get("Origin")
                if origem is not None and origem not in self.server.origens:
                    raise Erro(403, "origem nao permitida")
            if partes[:1] == ["api"]:
                if not self._autenticado():
                    raise Erro(401, "sessao expirada: abra de novo o endereco que o comando `jornada` mostrou")
                self._api(metodo, partes[1:], consulta)
            elif metodo == "GET":
                self._pagina(url.path, consulta)
            else:
                raise Erro(405, "metodo nao permitido")
        except Erro as e:
            if metodo != "GET":
                self.close_connection = True  # o corpo pode nao ter sido lido
            self._json(dict(e.extra, erro=e.mensagem), e.codigo)
        except Recusa as e:
            self._json({"erro": str(e)}, 409)
        except (KeyError, FileNotFoundError, IsADirectoryError):
            self._json({"erro": "nao encontrado"}, 404)
        except PermissionError as e:
            self._json({"erro": str(e)}, 403)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:  # noqa: BLE001 - devolve o erro em vez de derrubar a conexao
            if os.environ.get("JORNADA_DEBUG"):
                import traceback
                traceback.print_exc()
            self._json({"erro": "erro interno: %s" % e}, 500)

    def _autenticado(self) -> bool:
        bruto = self.headers.get("Cookie")
        if not bruto:
            return False
        try:
            c = cookies.SimpleCookie(bruto)
        except cookies.CookieError:
            return False
        valor = c[COOKIE].value if COOKIE in c else ""
        return _igual(valor, self.server.token)

    # ---------------------------------------------------------------- paginas
    def _pagina(self, caminho: str, consulta: Dict[str, str]) -> None:
        if caminho == "/" and "c" in consulta and "t" not in consulta:
            if not self.server.usar_convite(consulta["c"]):
                raise Erro(403, "este link de abertura ja foi usado: rode `jornada` de novo ou use o endereco com ?t= que o terminal mostra")
            consulta = {"t": self.server.token}
        if caminho == "/" and "t" in consulta:
            if not _igual(consulta["t"], self.server.token):
                raise Erro(403, "token invalido: use o endereco que o comando `jornada` mostrou agora")
            self.send_response(302)
            self.send_header("Set-Cookie", "%s=%s; Path=/; HttpOnly; SameSite=Strict" % (COOKIE, self.server.token))
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if caminho == "/":
            if not self._autenticado():
                self._bytes(PAGINA_SEM_TOKEN.encode("utf-8"), "text/html; charset=utf-8", 401, csp=CSP_PAGINA)
                return
            caminho = "/index.html"
        arquivo = caminhos.dentro_de(caminhos.WEB, caminho)
        if not arquivo.is_file():
            raise Erro(404, "nao encontrado")
        tipo = mimetypes.guess_type(arquivo.name)[0] or "application/octet-stream"
        if tipo.startswith("text/") or tipo in ("application/javascript", "application/json"):
            tipo += "; charset=utf-8"
        self._bytes(arquivo.read_bytes(), tipo, csp=CSP_PAGINA, cache="no-cache")

    # -------------------------------------------------------------------- api
    def _api(self, metodo: str, p: List[str], q: Dict[str, str]) -> None:
        central = self.server.central
        cat = self.server.catalogo

        if p == ["convite"] and metodo == "POST":
            self._json({"c": self.server.convite()})
            return
        if p == ["videos"] and metodo == "GET":
            self._json(videos.carregar())
            return
        if p == ["inicio"] and metodo == "GET":
            self._json({
                "versao": __version__,
                "pasta": str(caminhos.pasta()),
                "trilhas": cat["trilhas"],
                "em_breve": cat.get("em_breve", []),
                "disciplinas": disciplinas.situacao(cat),
                "artigos": cat.get("artigos"),
                "progresso": estado.ler()["disciplinas"],
                "aluno": trabalho.aluno_publico(),
                "linhagem": {"liberada": trabalho.linhagem_liberada()},
            })
        elif p == ["linhagem"] and metodo == "GET":
            if not trabalho.linhagem_liberada():
                raise Erro(404, "nao encontrado")
            self._json(trabalho.linhagem_dados())
        elif p[:1] == ["trabalho"]:
            try:
                self._trabalho(metodo, p[1:])
            except trabalho.Recusa as e:
                raise Erro(409, e.mensagem, **e.extra)
        elif p == ["ambiente"] and metodo == "GET":
            self._json(ambiente.verificar(forcar=q.get("forcar") == "1"))
        elif p == ["agora"] and metodo == "GET":
            self._json(noar.agora(cat, central.subindo()))
        elif p == ["eventos"] and metodo == "GET":
            self._eventos()
        elif len(p) == 3 and p[0] == "disciplinas" and metodo == "GET":
            d = self._disciplina(p[1])
            if p[2] == "doc":
                self._json(disciplinas.ler_doc(d["id"], q.get("c", d["inicio"])))
            elif p[2] == "arquivo":
                self._arquivo(d["id"], q.get("c", ""))
            elif p[2] == "novidades":
                self._json(disciplinas.novidades(d["id"]))
            elif p[2] == "aviso":
                self._json({"aviso": noar.avisos(cat, d, central.subindo())})
            elif p[2] == "comandos":
                self._json(disciplinas.comandos(d))
            elif p[2] == "narrativa":
                self._json(narrativa.para_tela(d, disciplinas.pasta_da(d["id"]), narrativa.certas))
            else:
                raise Erro(404, "nao encontrado")
        elif len(p) == 3 and p[0] == "disciplinas" and p[2] == "narrativa" and metodo == "POST":
            d = self._disciplina(p[1])
            raiz = disciplinas.pasta_da(d["id"])
            c = self._corpo_json()
            if not narrativa.escolher(d, raiz, str(c.get("e", "")), str(c.get("variacao", ""))):
                raise Erro(409, "Não deu para guardar a sua resposta. Recarregue a página e tente de novo.")
            self._json(narrativa.para_tela(d, raiz, narrativa.certas))
        elif len(p) == 2 and p[0] == "progresso" and metodo == "PUT":
            d = self._disciplina(p[1], precisa_instalada=False)
            self._json(estado.atualizar(d["id"], self._corpo_json()))
        elif p == ["sessoes"] and metodo == "POST":
            self._json(self._abrir_sessao(self._corpo_json()).resumo(), 201)
        elif len(p) == 3 and p[0] == "sessoes" and p[2] == "entrada" and metodo == "POST":
            central.escrever(p[1], self._corpo())
            self._json({})
        elif len(p) == 3 and p[0] == "sessoes" and p[2] == "tamanho" and metodo == "POST":
            c = self._corpo_json()
            central.redimensionar(p[1], _inteiro(c.get("cols"), 100), _inteiro(c.get("linhas"), 30))
            self._json({})
        elif len(p) == 2 and p[0] == "sessoes" and metodo == "DELETE":
            central.fechar(p[1])
            self._json({})
        else:
            raise Erro(404, "nao encontrado")

    def _trabalho(self, metodo: str, p: List[str]) -> None:
        """Meu trabalho: cadastro, codigos do Cogno, chamados, dicas e a chave de entrega."""
        cat = self.server.catalogo
        if p == [] and metodo == "GET":
            self._json(trabalho.resumo(cat, disciplinas.pasta_da))
            return
        if p == ["cadastro"] and metodo == "POST":
            c = self._corpo_json()
            self._json({"aluno": trabalho.aluno_publico(trabalho.cadastrar(c.get("nome"), c.get("email"), indicado=c.get("indicado"),
                                                                           brasao=c.get("brasao")))})
            return
        if p == ["brasao"] and metodo == "POST":
            self._json({"aluno": trabalho.aluno_publico(trabalho.escolher_brasao(self._corpo_json().get("brasao")))})
            return
        if p == ["insignia"] and metodo == "POST":
            r = trabalho.colar_brasao(str(self._corpo_json().get("codigo", ""))[:600])
            self._json(dict(r, resumo=trabalho.resumo(cat, disciplinas.pasta_da)))
            return
        if p == ["missao"] and metodo == "POST":
            self._json(trabalho.cumprir_missao(self._corpo_json().get("m")))
            return
        if p == ["liga", "codigo"] and metodo == "POST":
            # o campo Código do Cogno da pagina da Liga: o credito das tarefas da Liga, fora das disciplinas
            r = trabalho.colar_codigo(None, str(self._corpo_json().get("codigo", ""))[:600], cat)
            self._json(dict(r, resumo=trabalho.resumo(cat, disciplinas.pasta_da)))
            return
        if not p:
            raise Erro(404, "nao encontrado")
        d = self._disciplina(p[0])
        if not d.get("avaliacao"):
            raise Erro(404, "%s ainda não tem entrega pelo app." % d["titulo"])
        raiz = disciplinas.pasta_da(d["id"])
        resto = p[1:]
        if resto == [] and metodo == "GET":
            self._json(trabalho.painel(d, raiz))
        elif resto == ["codigo"] and metodo == "POST":
            r = trabalho.colar_codigo(d, str(self._corpo_json().get("codigo", ""))[:400], cat)
            self._json(dict(r, painel=trabalho.painel(d, raiz)))
        elif resto == ["chamado"] and metodo == "POST":
            c = self._corpo_json()
            trabalho.relogio(d, str(c.get("c", "")), str(c.get("acao", "")))
            self._json(trabalho.painel(d, raiz))
        elif resto == ["dica"] and metodo == "POST":
            c = self._corpo_json()
            r = trabalho.pedir_dica(d, raiz, str(c.get("c", "")), c.get("custo"))
            self._json(dict(r, painel=trabalho.painel(d, raiz)))
        elif resto == ["chave"] and metodo == "GET":
            self._json(trabalho.chave(d, raiz))
        else:
            raise Erro(404, "nao encontrado")

    def _acompanhar(self, d: Dict[str, Any], alvo: str, dados: Dict[str, Any]):
        """O que a tela Meu trabalho registra quando um comando da disciplina termina.

        So para quem se cadastrou, e so nas disciplinas com entrega: para os
        outros, os comandos continuam exatamente iguais.
        """
        if not d.get("avaliacao") or not trabalho.aluno():
            return None
        raiz = disciplinas.pasta_da(d["id"])
        e = str(dados.get("e") or "").strip()
        c = str(dados.get("c") or "").strip().lower()
        if alvo == "conferir" and (e or c):
            return lambda s: trabalho.registrar_conferencia(
                d, raiz, e=None if c else e, c=c or None, certo=s.codigo == 0, mensagem=trabalho.ultima_linha(bytes(s.historico)))
        if alvo == "cenario" and c:
            aviso = trabalho.pode_abrir(d, raiz, c)
            if aviso:
                raise Erro(409, aviso)
            return lambda s: trabalho.abrir_chamado(d, raiz, c) if s.codigo == 0 else None
        if alvo == "dica" and c in trabalho.CHAMADOS:
            raise Erro(409, "Peça a dica pela tela do chamado: lá você vê quanto ela custa antes de abrir.", trabalho_dica=c)
        return None

    def _liberar_perguntas(self, d: Dict[str, Any], alvo: str, dados: Dict[str, Any], depois):
        """Conferir de uma etapa que tem perguntas ou variações na história. Com cadastro, quem registra é o Meu
        trabalho (`depois`); sem cadastro, a etapa certa fica anotada no estado.json."""
        e = str(dados.get("e") or "").strip()
        if alvo != "conferir" or not e or str(dados.get("c") or "").strip():
            return depois
        etapas = narrativa.para_tela(d, disciplinas.pasta_da(d["id"]), narrativa.certas)["etapas"]
        etapa = next((x for x in etapas if x["e"] == e and (x["total"] or x["tem_variacoes"])), None)
        if etapa is None:
            return depois

        def ao_terminar(s):
            extra = depois(s) if depois else None
            if s.codigo == 0:
                if not trabalho.aluno():
                    estado.marcar_certa(d["id"], e)
                if extra and etapa["total"]:
                    extra = dict(extra, perguntas=etapa["roteiro"])
            return extra

        return ao_terminar

    def _disciplina(self, id_: str, precisa_instalada: bool = True) -> Dict[str, Any]:
        try:
            d = disciplinas.buscar(self.server.catalogo, id_)
        except KeyError:
            raise Erro(404, "disciplina desconhecida: %s" % id_)
        if precisa_instalada and not disciplinas.instalada(d["id"]):
            raise Erro(409, "a disciplina %s ainda nao foi instalada" % d["id"])
        return d

    def _abrir_sessao(self, c: Dict[str, Any]):
        """Monta o comando no servidor: a pagina escolhe o que rodar, nunca o texto do comando."""
        tipo = c.get("tipo")
        cols, linhas = _inteiro(c.get("cols"), 100), _inteiro(c.get("linhas"), 30)
        central = self.server.central
        base = caminhos.pasta()

        if tipo == "instalar":
            d = self._disciplina(str(c.get("disciplina")), precisa_instalada=False)
            if not d.get("repo"):
                raise Erro(409, "%s ainda nao esta disponivel para instalar" % d["titulo"])
            if disciplinas.instalada(d["id"]):
                raise Erro(409, "%s ja esta instalada em %s" % (d["titulo"], disciplinas.pasta_da(d["id"])))
            base.mkdir(parents=True, exist_ok=True)
            return central.abrir(["git", "clone", "--progress", d["repo"], d["id"]], str(base),
                                 "instalar " + d["titulo"], "instalar", d["id"], cols, linhas)

        if tipo == "shell" and not c.get("disciplina"):
            base.mkdir(parents=True, exist_ok=True)
            return central.abrir([_shell()], str(base), "terminal", "shell", None, cols, linhas)

        if tipo == "parar":
            d = self._disciplina(str(c.get("disciplina")), precisa_instalada=False)
            nomes = noar.nomes_no_ar(self.server.catalogo, d["id"])
            if not nomes:
                raise Erro(409, "%s nao esta no ar" % d["titulo"], parada=True)
            return central.abrir(["docker", "stop"] + nomes, str(caminhos.RAIZ_APP), "parar " + d["titulo"],
                                 "parar", d["id"], cols, linhas)

        d = self._disciplina(str(c.get("disciplina")))
        pasta = str(disciplinas.pasta_da(d["id"]))
        if tipo == "shell":
            return central.abrir([_shell()], pasta, "terminal", "shell", d["id"], cols, linhas)
        if tipo == "atualizar":
            return central.abrir(["git", "pull", "--ff-only"], pasta, "atualizar", "atualizar", d["id"], cols, linhas)
        if tipo == "comando":
            alvos = {a["nome"]: a for a in disciplinas.comandos(d)["alvos"]}
            alvo = alvos.get(str(c.get("alvo")))
            if alvo is None:
                raise Erro(404, "esse comando nao existe nesta disciplina")
            if alvo.get("sobe") and c.get("ciente") is not True:
                aviso = noar.avisos(self.server.catalogo, d, central.subindo())
                if aviso:
                    raise Erro(409, "ha algo que voce precisa saber antes de subir", aviso=aviso)
            if "comando" in alvo:  # disciplina sem Makefile: comando fixo do docker compose
                s = central.abrir(["bash", "-c", alvo["comando"]], pasta, alvo["nome"], "comando", d["id"], cols, linhas)
                s.sobe = bool(alvo.get("sobe"))
                return s
            argv = ["make", alvo["nome"]]
            permitidos = {x["nome"] for x in alvo["parametros"]}
            dados = c.get("parametros") or {}
            if not isinstance(dados, dict):
                raise Erro(400, "parametros invalidos")
            for nome, valor in dados.items():
                if nome not in permitidos or not _NOME_PARAM.match(nome):
                    raise Erro(400, "parametro desconhecido: %s" % nome)
                valor = str(valor)
                if valor == "":
                    continue
                if "\n" in valor or "\x00" in valor or len(valor) > 300:
                    raise Erro(400, "valor invalido para %s" % nome)
                argv.append("%s=%s" % (nome, valor))  # um argumento so: nao passa por shell
            for x in alvo["parametros"]:
                if x["obrigatorio"] and not str(dados.get(x["nome"], "")).strip():
                    raise Erro(400, "falta informar %s (ex.: make %s %s=...)" % (x["nome"], alvo["nome"], x["nome"]))
            ao_terminar = self._liberar_perguntas(d, alvo["nome"], dados, self._acompanhar(d, alvo["nome"], dados))
            s = central.abrir(argv, pasta, " ".join(argv), "comando", d["id"], cols, linhas, ao_terminar=ao_terminar,
                              interativo=bool(alvo.get("interativo")))
            s.sobe = bool(alvo.get("sobe"))
            return s
        raise Erro(400, "tipo de sessao desconhecido")

    def _arquivo(self, id_: str, relativo: str) -> None:
        arquivo = caminhos.dentro_de(disciplinas.pasta_da(id_), relativo)
        if not arquivo.is_file():
            raise Erro(404, "nao encontrado")
        tipo = mimetypes.guess_type(arquivo.name)[0] or "application/octet-stream"
        extra = {}
        if not tipo.startswith("image/"):
            # so imagens abrem dentro da pagina; o resto e baixado como arquivo
            tipo = "application/octet-stream"
            extra["Content-Disposition"] = "attachment"
        self._bytes(arquivo.read_bytes(), tipo, csp=CSP_ARQUIVO, cache="no-cache", extra=extra)

    def _eventos(self) -> None:
        """Canal unico (SSE) com a saida de todos os terminais."""
        central = self.server.central
        fila = central.ouvir()
        self.close_connection = True
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                try:
                    evento = fila.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                self.wfile.write(b"data: " + json.dumps(evento, separators=(",", ":")).encode("utf-8") + b"\n\n")
                self.wfile.flush()
                if evento.get("t") == "perdeu":
                    return
        except (BrokenPipeError, ConnectionResetError, socket.timeout, OSError):
            pass
        finally:
            central.parar_de_ouvir(fila)

    # ------------------------------------------------------------- utilidades
    def _corpo(self) -> bytes:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Erro(400, "Content-Length invalido")
        if n < 0 or n > CORPO_MAX:
            self.close_connection = True
            raise Erro(413, "corpo grande demais")
        return self.rfile.read(n) if n else b""

    def _corpo_json(self) -> Dict[str, Any]:
        bruto = self._corpo()
        try:
            dados = json.loads(bruto.decode("utf-8")) if bruto else {}
        except (ValueError, UnicodeDecodeError):
            raise Erro(400, "JSON invalido")
        if not isinstance(dados, dict):
            raise Erro(400, "JSON invalido")
        return dados

    def _json(self, dados: Any, codigo: int = 200) -> None:
        self._bytes(json.dumps(dados, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                    codigo, cache="no-store")

    def _bytes(self, corpo: bytes, tipo: str, codigo: int = 200, csp: Optional[str] = None,
               cache: str = "no-store", extra: Optional[Dict[str, str]] = None) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if csp:
            self.send_header("Content-Security-Policy", csp)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)


def _inteiro(valor: Any, padrao: int) -> int:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return padrao


def _shell() -> str:
    sh = os.environ.get("SHELL") or ""
    return sh if sh and os.path.isfile(sh) and os.access(sh, os.X_OK) else "/bin/bash"
