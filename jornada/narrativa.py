"""A história de cada etapa: o narrativa.json, opcional, na raiz do repositório de uma disciplina.

    {"disciplina": "<id>", "titulo": "...",
     "etapas": {"1": {"titulo": "...", "historia": "parágrafos separados por uma linha em branco",
                      "perguntas": ["o texto", {"texto": "...", "alternativas": ["...", "..."]}],
                      "materiais": [{"tipo": "video", "url": "https://...", "titulo": "..."}]}}}

Os repositórios são públicos: o arquivo NUNCA tem resposta, e quem confere é o Cogno. Um arquivo com
chave de resposta em qualquer nível, ou fora deste formato, é ignorado inteiro: a tela fica como sem ele.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from . import caminhos, estado, trabalho

ARQUIVO = "narrativa.json"
TAMANHO_MAX = 512 * 1024
TIPOS_MATERIAL = ("video", "short", "medium")
_RESPOSTA = re.compile(r"respost|gabarit|cert[ao]|corret|correc|correct|answer|aceit|criteri|soluc|solut|chave")


def _sem_resposta(pares: List[Any]) -> Dict[str, Any]:
    """Vê cada chave na hora da leitura, inclusive as repetidas, que o JSON descartaria."""
    for chave, _ in pares:
        simples = unicodedata.normalize("NFKD", chave).encode("ascii", "ignore").decode().lower()
        if _RESPOSTA.search(simples):
            raise ValueError("chave de resposta: %s" % chave)
    return dict(pares)


def _exigir(certo: bool) -> None:
    if not certo:
        raise ValueError("formato")


def _texto(v: Any, obrigatorio: bool = False) -> str:
    if v is None and not obrigatorio:
        return ""
    _exigir(isinstance(v, str) and (not obrigatorio or bool(v.strip())))
    return v.strip()


def _lista(v: Any) -> List[Any]:
    if v is None:
        return []
    _exigir(isinstance(v, list))
    return v


def _pergunta(p: Any) -> Dict[str, Any]:
    if isinstance(p, str):
        return {"texto": _texto(p, True), "alternativas": []}
    _exigir(isinstance(p, dict))
    alternativas = [_texto(a, True) for a in _lista(p.get("alternativas"))]
    _exigir(len(alternativas) != 1)
    return {"texto": _texto(p.get("texto"), True), "alternativas": alternativas}


def _material(m: Any) -> Dict[str, str]:
    _exigir(isinstance(m, dict) and m.get("tipo") in TIPOS_MATERIAL)
    url = _texto(m.get("url"), True)
    _exigir(re.match(r"https://\S+$", url) is not None)
    return {"tipo": m["tipo"], "url": url, "titulo": _texto(m.get("titulo"), True)}


def ler(id_: str, raiz: Path) -> Optional[Dict[str, Any]]:
    """A narrativa da disciplina, só com os campos conhecidos; None sem arquivo ou com arquivo recusado."""
    try:
        arquivo = caminhos.dentro_de(raiz, ARQUIVO)
        if not arquivo.is_file() or arquivo.stat().st_size > TAMANHO_MAX:
            return None
        dados = json.loads(arquivo.read_text(encoding="utf-8-sig"), object_pairs_hook=_sem_resposta)
        _exigir(isinstance(dados, dict) and dados.get("disciplina") == id_ and isinstance(dados.get("etapas"), dict))
        etapas = {}
        for e, x in dados["etapas"].items():
            _exigir(isinstance(x, dict))
            etapas[e] = {"titulo": _texto(x.get("titulo")), "historia": _texto(x.get("historia")),
                         "perguntas": [_pergunta(p) for p in _lista(x.get("perguntas"))],
                         "materiais": [_material(m) for m in _lista(x.get("materiais"))]}
        return {"titulo": _texto(dados.get("titulo")), "etapas": etapas}
    except (OSError, ValueError, RecursionError):
        return None


def certas(d: Dict[str, Any], raiz: Path) -> Set[str]:
    """As etapas que o Conferir já aprovou, com cadastro (Meu trabalho) ou sem."""
    feitas = set(estado.ler()["disciplinas"].get(d["id"], {}).get("certas", []))
    if trabalho.aluno():
        feitas |= {e["id"] for e in trabalho.painel(d, raiz)["etapas"] if e["certo_em"]}
    return feitas


def para_tela(d: Dict[str, Any], raiz: Path,
              aprovadas: Optional[Callable[[Dict[str, Any], Path], Set[str]]] = None) -> Dict[str, Any]:
    """Cada etapa que conta e tem narrativa, ligada ao roteiro dela. As perguntas só vão junto na etapa já
    aprovada; sem `aprovadas` (o site, onde nada roda), nenhuma vai."""
    narrativa = ler(d["id"], raiz)
    if not narrativa:
        return {"titulo": "", "etapas": []}
    feitas = aprovadas(d, raiz) if aprovadas else set()
    etapas = []
    for item in (d.get("avaliacao") or {}).get("etapas", []):
        e = str(item["e"])
        x = narrativa["etapas"].get(e)
        if not x or not item.get("roteiro"):
            continue
        liberada = e in feitas
        etapas.append(dict(x, e=e, roteiro=item["roteiro"], total=len(x["perguntas"]), liberada=liberada,
                           perguntas=x["perguntas"] if liberada else []))
    return {"titulo": narrativa["titulo"], "etapas": etapas}
