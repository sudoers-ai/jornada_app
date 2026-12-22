"""O que o aluno ja fez: onde parou, o que leu, o que marcou como concluido.

Fica em ~/.jornada/estado.json, fora dos repositorios das disciplinas, para
que `git pull` e `git status` deles nunca sejam afetados.
"""
from __future__ import annotations

import threading
from typing import Any, Dict

from . import caminhos

_trava = threading.Lock()


def _arquivo():
    return caminhos.config() / "estado.json"


def ler() -> Dict[str, Any]:
    return caminhos.ler_json(_arquivo(), lambda d: isinstance(d.get("disciplinas"), dict), lambda: {"disciplinas": {}})


def _gravar(dados: Dict[str, Any]) -> None:
    caminhos.gravar_json(_arquivo(), dados)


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


def marcar_certa(id_: str, etapa: str) -> None:
    """A etapa que o Conferir aprovou para quem não tem cadastro: é o que abre as perguntas da história dela."""
    with _trava:
        dados = ler()
        _incluir(dados["disciplinas"].setdefault(id_, {}).setdefault("certas", []), etapa)
        _gravar(dados)


def escolher_variacao(id_: str, etapa: str, variacao: str) -> None:
    """Como foi a etapa para o aluno: é o pedaço da história dele. Fica aqui com ou sem cadastro, para não
    sumir quando ele se cadastra."""
    with _trava:
        dados = ler()
        dados["disciplinas"].setdefault(id_, {}).setdefault("variacoes", {})[etapa] = variacao
        _gravar(dados)


def escolhas(id_: str) -> Dict[str, str]:
    return ler()["disciplinas"].get(id_, {}).get("variacoes") or {}


def _incluir(lista, valor: str) -> None:
    valor = valor[:500]
    if valor not in lista:
        lista.append(valor)
