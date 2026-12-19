"""Onde cada coisa mora no disco.

  RAIZ_APP      este repositorio (codigo + catalogo.json)
  pasta()       onde as disciplinas sao baixadas   (JORNADA_HOME, padrao ~/jornada)
  config()      estado do aluno e token local      (JORNADA_CONFIG, padrao ~/.jornada)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Dict

RAIZ_APP = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / "web"
CATALOGO = RAIZ_APP / "catalogo.json"
MESTRE_CURSOS = Path(__file__).resolve().parent / "mestre_cursos.json"
LINHAGEM = Path(__file__).resolve().parent / "linhagem.json"


def catalogo() -> Path:
    """O catalogo.json do app; JORNADA_CATALOGO troca por outro (testes)."""
    return Path(os.environ.get("JORNADA_CATALOGO") or CATALOGO)


def videos() -> Path:
    """O videos.json (videos e artigos por etapa e por chamado), gerado por `python3 -m jornada.videos`; JORNADA_VIDEOS troca por outro (testes)."""
    return Path(os.environ.get("JORNADA_VIDEOS") or RAIZ_APP / "videos.json")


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


# ------------------------------------------------------------- arquivos JSON
def ler_json(arq: Path, valido: Callable[[Dict[str, Any]], bool], vazio: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    """Le um JSON da Jornada (trabalho.json, estado.json).

    Se ele existe e nao abre, guarda uma copia antes de recomecar: a proxima gravacao
    nunca escreve por cima do progresso do aluno.
    """
    try:
        with open(arq, encoding="utf-8") as f:
            dados = json.load(f)
        if isinstance(dados, dict) and valido(dados):
            return dados
    except FileNotFoundError:
        return vazio()
    except (OSError, ValueError):
        pass
    guardar_estragado(arq)
    return vazio()


def guardar_estragado(arq: Path) -> None:
    destino = arq.with_name("%s.estragado-%s%s" % (arq.stem, time.strftime("%Y%m%d-%H%M%S"), arq.suffix))
    try:
        os.replace(str(arq), str(destino))
    except OSError:
        pass


def gravar_json(arq: Path, dados: Dict[str, Any]) -> None:
    """Grava inteiro ou nada: escreve ao lado, forca o disco e so entao troca."""
    tmp = arq.with_suffix(".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # nome e e-mail: so o aluno le
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(str(tmp), str(arq))
