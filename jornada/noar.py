"""O que esta no ar agora, e o que atrapalha subir mais uma disciplina.

A regra da Jornada e uma disciplina por vez: elas disputam memoria e portas.
Nada e proibido, mas o aluno sempre sabe o que esta rodando e e avisado antes
de subir a segunda.

Os containers sao ligados a disciplina pela pasta de onde o docker compose foi
chamado (um label que o proprio compose grava). Vale tambem para quem subiu a
disciplina fora da Jornada, numa pasta com o mesmo nome.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import ambiente, caminhos

_FORMATO = "\t".join([
    "{{.Names}}", "{{.State}}", "{{.Status}}", "{{.Ports}}",
    '{{.Label "com.docker.compose.project.working_dir"}}', '{{.Label "com.docker.compose.service"}}',
])
_PORTA = re.compile(r":(\d+)(?:-(\d+))?->(\d+)(?:-\d+)?/tcp")
_CODIGO = re.compile(r"Exited \((\d+)\)")
# saidas normais: terminou, ou foi parado (Ctrl+C, docker stop, maquina desligada)
_SAIDAS_NORMAIS = {0, 130, 137, 143, 255}
# portas de dentro do container que nao sao pagina web
_NAO_WEB = {5432, 3306, 27017, 6379, 9042, 9092, 29092, 2181, 7687, 7077, 9000}

_trava = threading.Lock()
_cache: Tuple[float, Optional[List[Dict[str, Any]]]] = (0.0, None)


# ------------------------------------------------------------------- docker
def _linhas() -> Optional[List[str]]:
    """Saida crua do `docker ps -a`; None se o Docker nao responde."""
    if not shutil.which("docker"):
        return None
    try:
        r = subprocess.run(["docker", "ps", "-a", "--format", _FORMATO], capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.splitlines() if r.returncode == 0 else None


def containers(novo: bool = False) -> Optional[List[Dict[str, Any]]]:
    global _cache
    with _trava:
        if not novo and time.time() - _cache[0] < 1.5:
            return _cache[1]
        linhas = _linhas()
        saida: Optional[List[Dict[str, Any]]] = None
        if linhas is not None:
            saida = [c for c in map(_ler_linha, linhas) if c]
        _cache = (time.time(), saida)
        return saida


def _ler_linha(linha: str) -> Optional[Dict[str, Any]]:
    campos = linha.split("\t")
    if len(campos) != 6:
        return None
    nome, estado, status, portas, pasta, servico = campos
    ligado = estado in ("running", "restarting", "paused")
    caiu = False
    if estado == "restarting":
        caiu = True
    elif estado == "exited":
        m = _CODIGO.search(status)
        caiu = bool(m) and int(m.group(1)) not in _SAIDAS_NORMAIS
    lista: Dict[int, int] = {}
    for m in _PORTA.finditer(portas):
        ini, fim, dentro = int(m.group(1)), int(m.group(2) or m.group(1)), int(m.group(3))
        for i in range(fim - ini + 1):
            lista[ini + i] = dentro + i
    return {
        "nome": nome, "servico": servico or nome, "pasta": pasta, "ligado": ligado, "caiu": caiu,
        "texto": _em_portugues(estado, status),
        "portas": [{"maquina": p, "dentro": d, "web": d not in _NAO_WEB} for p, d in sorted(lista.items())],
    }


def _em_portugues(estado: str, status: str) -> str:
    if estado == "running":
        if "health: starting" in status:
            return "iniciando"
        if "(unhealthy)" in status:
            return "no ar, mas com problema"
        return "no ar"
    if estado == "restarting":
        return "caindo e reiniciando"
    if estado == "exited":
        m = _CODIGO.search(status)
        codigo = int(m.group(1)) if m else 0
        return "parado" if codigo in _SAIDAS_NORMAIS else "caiu com erro (código %d)" % codigo
    return {"paused": "pausado", "created": "criado, não iniciado"}.get(estado, estado)


# -------------------------------------------------------------------- estado
def _dono(pasta: str, ids: Iterable[str]) -> Optional[str]:
    nome = os.path.basename(pasta.rstrip("/")) if pasta else ""
    return nome if nome in ids else None


def _normal(pasta: str) -> str:
    return os.path.realpath(pasta)


def agora(cat: Dict[str, Any], subindo: Iterable[str] = (), novo: bool = False) -> Dict[str, Any]:
    """Retrato do que esta no ar, por disciplina."""
    todos = containers(novo)
    subindo = set(subindo)
    por_pasta: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    outros = 0
    titulos = {d["id"]: d["titulo"] for d in cat["disciplinas"]}
    for c in todos or []:
        id_ = _dono(c["pasta"], titulos)
        if id_ is None:
            outros += 1 if c["ligado"] else 0
            continue
        por_pasta.setdefault((id_, _normal(c["pasta"])), []).append(c)
    lista = []
    for (id_, pasta), cs in por_pasta.items():
        ligados = [c for c in cs if c["ligado"]]
        caidos = [c for c in cs if c["caiu"]]
        if not ligados and not caidos and id_ not in subindo:
            continue
        lista.append({
            "id": id_, "titulo": titulos[id_], "pasta": pasta,
            "aqui": pasta == _normal(str(caminhos.pasta() / id_)),
            "no_ar": len(ligados), "caidos": len(caidos), "subindo": id_ in subindo,
            "containers": sorted(ligados + [c for c in caidos if not c["ligado"]], key=lambda c: c["nome"]),
        })
    vistos = {x["id"] for x in lista}
    for id_ in subindo - vistos:
        if id_ in titulos:
            lista.append({"id": id_, "titulo": titulos[id_], "pasta": str(caminhos.pasta() / id_), "aqui": True,
                          "no_ar": 0, "caidos": 0, "subindo": True, "containers": []})
    lista.sort(key=lambda x: (-x["no_ar"], x["titulo"]))
    return {"docker": todos is not None, "disciplinas": lista, "outros": outros,
            "memoria_livre_gb": ambiente.memoria_livre_gb()}


# ---------------------------------------------------------- antes de subir
def _portas_previstas(pasta: Path) -> List[int]:
    """As portas que a disciplina publica, ja com o .env aplicado."""
    try:
        r = subprocess.run(["docker", "compose", "--profile", "*", "config", "--format", "json"],
                           cwd=str(pasta), capture_output=True, text=True, timeout=8)
        dados = json.loads(r.stdout) if r.returncode == 0 else {}
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    portas = set()
    for s in (dados.get("services") or {}).values():
        for p in s.get("ports") or []:
            publicada = str(p.get("published") or "")
            if publicada.isdigit():
                portas.add(int(publicada))
    return sorted(portas)


def _ocupada(porta: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", porta)) == 0


def avisos(cat: Dict[str, Any], d: Dict[str, Any], subindo: Iterable[str] = ()) -> Optional[Dict[str, Any]]:
    """O que o aluno precisa saber antes de subir `d`; None se o caminho esta livre."""
    retrato = agora(cat, subindo, novo=True)
    if not retrato["docker"]:
        return None  # o proprio comando vai dizer que o Docker esta desligado
    pasta = caminhos.pasta() / d["id"]
    propria = _normal(str(pasta))
    outras = [x for x in retrato["disciplinas"]
              if (x["no_ar"] or x["subindo"]) and not (x["id"] == d["id"] and _normal(x["pasta"]) == propria)]
    ja_no_ar = any(x["no_ar"] for x in retrato["disciplinas"] if x["id"] == d["id"] and x["aqui"])

    donos: Dict[int, Dict[str, Any]] = {}
    for c in containers() or []:
        if c["ligado"]:
            for p in c["portas"]:
                donos[p["maquina"]] = c
    titulos = {x["id"]: x["titulo"] for x in cat["disciplinas"]}
    portas = []
    for p in _portas_previstas(pasta):
        c = donos.get(p)
        if c is not None:
            if c["pasta"] and _normal(c["pasta"]) == propria:
                continue
            portas.append({"porta": p, "quem": c["nome"], "disciplina": titulos.get(_dono(c["pasta"], titulos) or "")})
        elif _ocupada(p):
            portas.append({"porta": p, "quem": "outro programa", "disciplina": None})

    livre, precisa = retrato["memoria_livre_gb"], d.get("ram_gb")
    memoria = None
    if not ja_no_ar and precisa and livre is not None and livre < precisa:
        memoria = {"precisa": precisa, "livre": livre}
    if not outras and not portas and not memoria:
        return None
    return {"outras": outras, "portas": portas, "memoria": memoria}


def nomes_no_ar(cat: Dict[str, Any], id_: str) -> List[str]:
    """Containers ligados da disciplina, para `docker stop` (que mantem os dados)."""
    nomes: List[str] = []
    for x in agora(cat, novo=True)["disciplinas"]:
        if x["id"] == id_:
            nomes += [c["nome"] for c in x["containers"] if c["ligado"]]
    return nomes
