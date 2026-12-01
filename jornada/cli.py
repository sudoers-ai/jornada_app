"""Linha de comando da Jornada.

  jornada                 abre a Jornada no navegador
  jornada lista           mostra as disciplinas e o que ja esta instalado
  jornada instalar ID...  baixa disciplinas sem abrir o navegador
  jornada atualizar [ID]  git pull no aplicativo e nas disciplinas instaladas
  jornada doutor          confere git, make e Docker
"""
from __future__ import annotations

import argparse
import shutil
import signal
import subprocess
import sys
import webbrowser
from typing import List, Optional

from . import __version__, ambiente, caminhos, disciplinas

PORTA_PADRAO = 4747


def main(argv: Optional[List[str]] = None) -> int:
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
    sub.add_parser("doutor", help="confere git, make e Docker")

    args = ap.parse_args(argv)
    try:
        if args.comando == "lista":
            return _lista()
        if args.comando == "instalar":
            return _instalar(args.ids)
        if args.comando == "atualizar":
            return _atualizar(args.ids)
        if args.comando == "doutor":
            return _doutor()
        return _abrir(args.porta, args.sem_navegador)
    except KeyboardInterrupt:
        return 130


# --------------------------------------------------------------------- abrir
def _abrir(porta: int, sem_navegador: bool) -> int:
    from . import servidor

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
    print("    %s" % srv.url)
    print()
    print("  Deixe este terminal aberto enquanto estuda. Ctrl+C encerra.")
    print()
    if not sem_navegador:
        _abrir_navegador(srv.url)
    try:
        srv.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        print("\n  Encerrando os terminais da Jornada (os containers continuam como estão).")
        srv.central.fechar_todas()
        srv.server_close()
    return 0


def _abrir_navegador(url: str) -> None:
    try:
        if ambiente.eh_wsl():
            for cmd in (["wslview", url], ["explorer.exe", url]):
                if shutil.which(cmd[0]):
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
        webbrowser.open(url)
    except Exception:  # noqa: BLE001 - o endereco ja esta impresso; abrir sozinho e cortesia
        pass


# --------------------------------------------------------------------- lista
def _lista() -> int:
    cat = disciplinas.carregar_catalogo()
    itens = disciplinas.situacao(cat)
    print("\n  Disciplinas em %s\n" % caminhos.pasta())
    for t in cat["trilhas"]:
        print("  %s" % t["titulo"])
        for d in itens:
            if d["trilha"] != t["id"]:
                continue
            if d["instalada"]:
                marca = "instalada"
            elif d["disponivel"]:
                marca = "-"
            else:
                marca = "em breve"
            print("    %-28s %-10s %s" % (d["id"], marca, d["titulo"]))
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
        if subprocess.call(["git", "-C", str(pasta), "pull", "--ff-only"]) != 0:
            falhas += 1
    return 1 if falhas else 0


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
