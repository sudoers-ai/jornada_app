"""O que o aluno ja fez: onde parou, o que leu, o que marcou como concluido.

Fica em ~/.jornada/estado.json, fora dos repositorios das disciplinas, para
que `git pull` e `git status` deles nunca sejam afetados.
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict

from . import caminhos

_trava = threading.Lock()


def _arquivo():
    return caminhos.config() / "estado.json"


def ler() -> Dict[str, Any]:
    try:
        with open(_arquivo(), encoding="utf-8") as f:
            dados = json.load(f)
        if isinstance(dados, dict) and isinstance(dados.get("disciplinas"), dict):
            return dados
    except (OSError, ValueError):
        pass
    return {"disciplinas": {}}


def _gravar(dados: Dict[str, Any]) -> None:
    destino = _arquivo()
    tmp = destino.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, destino)


def atualizar(id_: str, mudanca: Dict[str, Any]) -> Dict[str, Any]:
    """Aplica uma mudanca pequena e devolve o estado da disciplina.

    mudanca aceita: ultima (caminho), visitada (caminho),
    concluida ({caminho, valor}), video (id do YouTube).
    """
    with _trava:
        dados = ler()
        d = dados["disciplinas"].setdefault(id_, {})
        d.setdefault("visitadas", [])
        d.setdefault("concluidas", [])
        d.setdefault("videos", [])
        if isinstance(mudanca.get("ultima"), str):
            d["ultima"] = mudanca["ultima"][:500]
        if isinstance(mudanca.get("visitada"), str):
            _incluir(d["visitadas"], mudanca["visitada"])
        if isinstance(mudanca.get("video"), str):
            _incluir(d["videos"], mudanca["video"])
        c = mudanca.get("concluida")
        if isinstance(c, dict) and isinstance(c.get("caminho"), str):
            if c.get("valor"):
                _incluir(d["concluidas"], c["caminho"])
            elif c["caminho"] in d["concluidas"]:
                d["concluidas"].remove(c["caminho"])
        _gravar(dados)
        return d


def _incluir(lista, valor: str) -> None:
    valor = valor[:500]
    if valor not in lista:
        lista.append(valor)
