"""Onde cada coisa mora no disco.

  RAIZ_APP      este repositorio (codigo + catalogo.json)
  pasta()       onde as disciplinas sao baixadas   (JORNADA_HOME, padrao ~/jornada)
  config()      estado do aluno e token local      (JORNADA_CONFIG, padrao ~/.jornada)
"""
from __future__ import annotations

import os
from pathlib import Path

RAIZ_APP = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / "web"
CATALOGO = RAIZ_APP / "catalogo.json"


def catalogo() -> Path:
    """O catalogo.json do app; JORNADA_CATALOGO troca por outro (testes)."""
    return Path(os.environ.get("JORNADA_CATALOGO") or CATALOGO)


def pasta() -> Path:
    return Path(os.environ.get("JORNADA_HOME") or Path.home() / "jornada").expanduser().resolve()


def config() -> Path:
    d = Path(os.environ.get("JORNADA_CONFIG") or Path.home() / ".jornada").expanduser().resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def dentro_de(raiz: Path, relativo: str) -> Path:
    """Resolve `relativo` dentro de `raiz` e recusa qualquer coisa que escape dela.

    Vale tambem para links simbolicos: o destino resolvido precisa continuar
    dentro da raiz.
    """
    raiz = raiz.resolve()
    alvo = (raiz / relativo.lstrip("/")).resolve()
    if alvo != raiz and raiz not in alvo.parents:
        raise PermissionError("caminho fora da disciplina: %s" % relativo)
    return alvo
