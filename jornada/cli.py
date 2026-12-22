"""Linha de comando da Jornada.

  jornada                 abre a Jornada no navegador
  jornada lista           mostra as disciplinas e o que ja esta instalado
  jornada instalar ID...  baixa disciplinas sem abrir o navegador
  jornada atualizar [ID]  git pull no aplicativo e nas disciplinas instaladas
  jornada agora           mostra o que está no ar
  jornada parar [ID...]   para os containers (mantém os dados)
  jornada doutor          confere git, make e Docker

Laboratório assistido (para a máquina, a IA que roda comandos; só imprime o código):
  jornada certificado maquina ID [--dia AAAA-MM-DD] [--email E]   o CERT- da máquina na disciplina
  jornada certificado dupla CERT_ALUNO CERT_MAQUINA               o selo DUPLA- do par
  jornada certificado ler CODIGO                                  lê um CERT- ou DUPLA- (JSON)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import webbrowser
from typing import List, Optional

from . import __version__, ambiente, caminhos, disciplinas, noar, trabalho

PORTA_PADRAO = 4747

SO_NO_WSL = """
  No Windows, a Jornada roda dentro do Ubuntu (WSL2), como os laboratórios.

  No PowerShell, na pasta da Jornada, rode uma vez:
      powershell -ExecutionPolicy Bypass -File install.ps1

  Depois, é só digitar `jornada` no PowerShell ou usar o atalho da área de trabalho.
"""


def main(argv: Optional[List[str]] = None) -> int:
    if os.name == "nt":
        print(SO_NO_WSL)
        return 1
    ap = argparse.ArgumentParser(prog="jornada", description="As disciplinas da Liga Sudoers num lugar só.")
    ap.add_argument("--versao", action="version", version="jornada " + __version__)
    sub = ap.add_subparsers(dest="comando")

    abrir = sub.add_parser("abrir", help="abre a Jornada no navegador (é o padrão)")
    for p in (ap, abrir):
        p.add_argument("--porta", type=int, default=PORTA_PADRAO, help="porta local (padrão: %d)" % PORTA_PADRAO)
        p.add_argument("--sem-navegador", action="store_true", help="só mostra o endereço, não abre o navegador")
    sub.add_parser("lista", help="mostra as disciplinas")
    inst = sub.add_parser("instalar", help="baixa uma ou mais disciplinas")
    inst.add_argument("ids", nargs="+", metavar="ID")
    atu = sub.add_parser("atualizar", help="atualiza as disciplinas instaladas")
    atu.add_argument("ids", nargs="*", metavar="ID")
    sub.add_parser("agora", help="mostra o que está no ar")
    par = sub.add_parser("parar", help="para os containers das disciplinas (mantém os dados)")
    par.add_argument("ids", nargs="*", metavar="ID")
    sub.add_parser("doutor", help="confere git, make e Docker")
    cert = sub.add_parser("certificado", help="emite e lê os códigos do laboratório assistido (CERT- e DUPLA-)")
    acoes = cert.add_subparsers(dest="acao", metavar="AÇÃO")
    acoes.required = True
    maq = acoes.add_parser("maquina", help="o certificado desta máquina numa disciplina (CERT-)")
    maq.add_argument("disciplina", metavar="ID")
    maq.add_argument("--dia", help="AAAA-MM-DD, o mesmo do certificado do aluno (padrão: hoje)")
    maq.add_argument("--email", help="o e-mail da máquina (padrão: o do cadastro desta Jornada)")
    dupla = acoes.add_parser("dupla", help="o selo do certificado do aluno com o da máquina (DUPLA-)")
    dupla.add_argument("cert_aluno", metavar="CERT_ALUNO")
    dupla.add_argument("cert_maquina", metavar="CERT_MAQUINA")
    ler = acoes.add_parser("ler", help="lê um CERT- ou um DUPLA-, sem gravar nada")
    ler.add_argument("codigo", metavar="CODIGO")

    args = ap.parse_args(argv)
    try:
        if args.comando == "lista":
            return _lista()
        if args.comando == "instalar":
            return _instalar(args.ids)
        if args.comando == "atualizar":
            return _atualizar(args.ids)
        if args.comando == "agora":
            return _agora()
        if args.comando == "parar":
            return _parar(args.ids)
        if args.comando == "doutor":
            return _doutor()
        if args.comando == "certificado":
            return _certificado(args)
        return _abrir(args.porta, args.sem_navegador)
    except KeyboardInterrupt:
        return 130


# --------------------------------------------------------------------- abrir
def _abrir(porta: int, sem_navegador: bool) -> int:
    from . import servidor

    aberta = servidor.ja_aberta(porta) if porta else None
    if aberta:
        token = servidor.ler_token()
        if not token:
            print("jornada: já há uma Jornada aberta na porta %d, mas não achei o token dela. "
                  "Feche a outra (Ctrl+C no terminal dela) e rode `jornada` de novo." % aberta, file=sys.stderr)
            return 1
        print()
        print("  A Jornada já está aberta em outro terminal. Abra no navegador:")
        _mostrar_endereco(servidor.url_de(aberta, token))
        if not sem_navegador:
            convite = servidor.pedir_convite(aberta, token)
            _abrir_navegador(servidor.url_de(aberta, convite, "c") if convite else servidor.url_de(aberta, token))
        return 0
    try:
        srv = servidor.criar(porta)
    except OSError as e:
        print("jornada: %s" % e, file=sys.stderr)
        return 1

    def encerrar(*_: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, encerrar)
    signal.signal(signal.SIGHUP, encerrar)
    print()
    print("  Jornada %s" % __version__)
    print("  Disciplinas em: %s" % caminhos.pasta())
    print()
    print("  Abra no navegador:")
    _mostrar_endereco(srv.url)
    print("  Deixe este terminal aberto enquanto estuda. Ctrl+C encerra.")
    print()
    if not sem_navegador:
        _abrir_navegador(srv.url_convite())  # convite de uso unico: o token nao vai para a lista de processos
    try:
        srv.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        print("\n  Encerrando os terminais da Jornada.")
        srv.central.fechar_todas()
        srv.server_close()
        _lembrar_no_ar()
    return 0


def _mostrar_endereco(url: str) -> None:
    print("    %s" % url)
    if "//jornada.localhost:" in url:
        print("  Se o navegador não abrir esse endereço, use:")
        print("    %s" % url.replace("//jornada.localhost:", "//localhost:"))
    print()


def _abrir_navegador(url: str) -> None:
    try:
        if ambiente.eh_wsl():
            # explorer.exe se perde com o ?t= do endereco; o PowerShell abre certo
            for cmd in (["wslview", url],
                        ["powershell.exe", "-NoProfile", "-Command", "Start-Process '%s'" % url]):
                if shutil.which(cmd[0]):
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
        webbrowser.open(url)
    except Exception:  # noqa: BLE001 - o endereco ja esta impresso; abrir sozinho e cortesia
        pass


# --------------------------------------------------------------------- lista
def _lista() -> int:
    cat = disciplinas.carregar_catalogo()
    itens = {d["id"]: d for d in disciplinas.situacao(cat)}
    breve = {e["id"]: e for e in cat.get("em_breve", [])}
    print("\n  Disciplinas em %s\n" % caminhos.pasta())
    for t in cat["trilhas"]:
        print("  %s" % t["titulo"])
        for i in t["disciplinas"]:
            d = itens.get(i)
            if d is None:
                print("    %-34s %-10s %s" % (i, "em breve", breve[i]["titulo"]))
                continue
            if d["instalada"]:
                marca = "instalada"
            elif d["disponivel"]:
                marca = "-"
            else:
                marca = "em breve"
            print("    %-34s %-10s %s" % (d["id"], marca, d["titulo"]))
        print()
    print("  Para baixar: jornada instalar ID     Para estudar: jornada\n")
    return 0


def _instalar(ids: List[str]) -> int:
    cat = disciplinas.carregar_catalogo()
    falhas = 0
    for id_ in ids:
        try:
            d = disciplinas.buscar(cat, id_)
        except KeyError:
            print("jornada: disciplina desconhecida: %s (veja `jornada lista`)" % id_, file=sys.stderr)
            falhas += 1
            continue
        destino = disciplinas.pasta_da(d["id"])
        if destino.is_dir():
            print("  %s já está em %s" % (d["id"], destino))
            continue
        if not d.get("repo"):
            print("jornada: %s ainda não está disponível" % d["id"], file=sys.stderr)
            falhas += 1
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        if subprocess.call(["git", "clone", "--progress", d["repo"], str(destino)]) != 0:
            falhas += 1
    return 1 if falhas else 0


def _atualizar(ids: List[str]) -> int:
    cat = disciplinas.carregar_catalogo()
    alvos = ids or [d["id"] for d in cat["disciplinas"] if disciplinas.instalada(d["id"])]
    falhas = 0
    if not ids and (caminhos.RAIZ_APP / ".git").is_dir():
        print("\n  jornada (o aplicativo e o catálogo)")
        if subprocess.call(["git", "-C", str(caminhos.RAIZ_APP), "pull", "--ff-only"]) != 0:
            falhas += 1
    for id_ in alvos:
        try:
            pasta = disciplinas.pasta_da(disciplinas.buscar(cat, id_)["id"])
        except KeyError:
            print("jornada: disciplina desconhecida: %s" % id_, file=sys.stderr)
            falhas += 1
            continue
        if not pasta.is_dir():
            print("jornada: %s não está instalada" % id_, file=sys.stderr)
            falhas += 1
            continue
        print("\n  %s" % id_)
        if not _confirmar_leitura(id_):
            falhas += 1
            continue
        if subprocess.call(["git", "-C", str(pasta), "pull", "--ff-only"]) != 0:
            falhas += 1
    return 1 if falhas else 0


def _agora() -> int:
    r = noar.agora(disciplinas.carregar_catalogo())
    if not r["docker"]:
        print("\n  O Docker não está respondendo. Confira com: jornada doutor\n")
        return 1
    print()
    if not r["disciplinas"]:
        print("  Nenhuma disciplina no ar.")
    for d in r["disciplinas"]:
        print("  %s (%s)%s" % (d["titulo"], d["id"], "" if d["aqui"] else "  — subida de outra pasta: " + d["pasta"]))
        for c in d["containers"]:
            portas = ", ".join("localhost:%d" % p["maquina"] for p in c["portas"])
            print("    %-30s %-28s %s" % (c["nome"], c["texto"], portas))
    ligadas = [d for d in r["disciplinas"] if d["no_ar"]]
    if len(ligadas) > 1:
        print("\n  ATENÇÃO: %d disciplinas no ar ao mesmo tempo. O recomendado é uma por vez." % len(ligadas))
    if r["outros"]:
        print("\n  Outros containers no ar, que não são da Jornada: %d" % r["outros"])
    if r["memoria_livre_gb"] is not None:
        print("  Memória livre: %s GB" % str(r["memoria_livre_gb"]).replace(".", ","))
    print()
    return 0


def _parar(ids: List[str]) -> int:
    cat = disciplinas.carregar_catalogo()
    ids = ids or [d["id"] for d in noar.agora(cat)["disciplinas"] if d["no_ar"]]
    if not ids:
        print("  Nenhuma disciplina no ar.")
        return 0
    falhas = 0
    for id_ in ids:
        nomes = noar.nomes_no_ar(cat, id_)
        if not nomes:
            print("  %s não está no ar" % id_)
            continue
        print("  Parando %s (os dados ficam)..." % id_)
        falhas += subprocess.call(["docker", "stop"] + nomes) != 0
    return 1 if falhas else 0


def _lembrar_no_ar() -> None:
    ligadas = [d for d in noar.agora(disciplinas.carregar_catalogo(), novo=True)["disciplinas"] if d["no_ar"]]
    if ligadas:
        print("  Continua no ar: %s." % ", ".join("%s (%d %s)" % (d["titulo"], d["no_ar"], "container" if d["no_ar"] == 1 else "containers") for d in ligadas))
        print("  Para parar (os dados ficam): jornada parar")


def _confirmar_leitura(id_: str) -> bool:
    """A versao nova pede leitura antes? Mostra e so segue com o sim do aluno."""
    n = disciplinas.novidades(id_)
    if not n["leia"]:
        return True
    for x in n["leia"]:
        print("\n" + x["texto"].rstrip() + "\n")
    if not sys.stdin.isatty():
        print("  %s não foi atualizada: leia o aviso acima e rode `jornada atualizar %s` num terminal." % (id_, id_))
        return False
    return input("  Já leu e quer atualizar %s agora? [s/N] " % id_).strip().lower() in ("s", "sim")


def _certificado(args: argparse.Namespace) -> int:
    """Os códigos do laboratório assistido. A saída é só o código (ou o JSON da leitura), para a máquina usar."""
    cat = disciplinas.carregar_catalogo()
    try:
        if args.acao == "maquina":
            try:
                d = disciplinas.buscar(cat, args.disciplina)
            except KeyError:
                print("jornada: disciplina desconhecida: %s (veja `jornada lista`)" % args.disciplina, file=sys.stderr)
                return 1
            print(trabalho.emitir_maquina(d["id"], args.email, args.dia))
        elif args.acao == "dupla":
            print(trabalho.token_dupla(args.cert_aluno, args.cert_maquina))
        else:
            eh_dupla = re.sub(r"[\s\-_.]", "", args.codigo).upper().startswith("DUPLA")
            lido = (trabalho.ler_dupla if eh_dupla else trabalho.ler_certificado)(args.codigo)
            ids = {trabalho.codigo_disciplina(d["id"]): d["id"] for d in cat["disciplinas"]}
            if lido.get("disciplina") in ids:
                lido["disciplina_id"] = ids[lido["disciplina"]]
            print(json.dumps(lido, ensure_ascii=False))
    except trabalho.Recusa as e:
        print("jornada: %s" % e.mensagem, file=sys.stderr)
        return 1
    return 0


def _doutor() -> int:
    r = ambiente.verificar(forcar=True)
    print()
    for i in r["itens"]:
        print("  [%s] %-18s %s" % ("ok" if i["ok"] else "FALTA", i["nome"], i["detalhe"]))
        if not i["ok"]:
            print("        como resolver: %s" % i["como"])
    if r["memoria_livre_gb"] is not None:
        print("  [ok] %-18s %.1f GB livres" % ("memória", r["memoria_livre_gb"]))
    print()
    return 0 if r["ok"] else 1
