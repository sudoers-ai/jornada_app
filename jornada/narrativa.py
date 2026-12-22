"""A história de cada etapa: o narrativa.json, opcional, na raiz do repositório de uma disciplina.

    {"disciplina": "<id>", "titulo": "...",
     "etapas": {"1": {"titulo": "...", "historia": "parágrafos separados por uma linha em branco",
                      "perguntas": [{"id": "PP-E1-Q1", "texto": "...", "alternativas": ["...", "..."]},
                                    {"id": "PP-E1-Q2", "texto": "..."}],
                      "materiais": [{"tipo": "video", "url": "https://...", "titulo": "..."}],
                      "variacoes": {"leitura": "...", "conceito": "...", "sequencia": "...", "avancado": "..."}}}}

As `variacoes` (opcionais, todas ou algumas das quatro) são pedaços da história conforme a dificuldade do
aluno: ele diz como foi a etapa, e a Jornada mostra o pedaço e guarda a escolha.

O `id` de cada pergunta (curso-etapa-número) é o mesmo do gabarito do Cogno, é obrigatório e não se repete
no arquivo: o aluno responde citando o id, então ele não muda depois de publicado.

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
VARIACOES = ("leitura", "conceito", "sequencia", "avancado")
_ID = re.compile(r"[A-Z0-9]+-[A-Z0-9]+-Q[0-9]+")   # curso-etapa-número, como no gabarito do Cogno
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
    _exigir(isinstance(p, dict))
    id_ = _texto(p.get("id"), True)
    _exigir(_ID.fullmatch(id_) is not None)
    alternativas = [_texto(a, True) for a in _lista(p.get("alternativas"))]
    _exigir(len(alternativas) != 1)
    return {"id": id_, "texto": _texto(p.get("texto"), True), "alternativas": alternativas}


def _material(m: Any) -> Dict[str, str]:
    _exigir(isinstance(m, dict) and m.get("tipo") in TIPOS_MATERIAL)
    url = _texto(m.get("url"), True)
    _exigir(re.match(r"https://\S+$", url) is not None)
    return {"tipo": m["tipo"], "url": url, "titulo": _texto(m.get("titulo"), True)}


def _variacoes(v: Any) -> Dict[str, str]:
    if v is None:
        return {}
    _exigir(isinstance(v, dict) and all(chave in VARIACOES for chave in v))
    return {chave: _texto(texto, True) for chave, texto in v.items()}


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
                         "materiais": [_material(m) for m in _lista(x.get("materiais"))],
                         "variacoes": _variacoes(x.get("variacoes"))}
        ids = [p["id"] for x in etapas.values() for p in x["perguntas"]]
        _exigir(len(ids) == len(set(ids)))
        return {"titulo": _texto(dados.get("titulo")), "etapas": etapas}
    except (OSError, ValueError, RecursionError):
        return None


def certas(d: Dict[str, Any], raiz: Path) -> Set[str]:
    """As etapas feitas, pela mesma fonte do Meu trabalho e dos tokens (o `certo_em` do trabalho.py).
    Sem cadastro não há Meu trabalho nem tokens: aí vale o que o Conferir da tela anotou no estado.json."""
    if trabalho.aluno():
        return {e["id"] for e in trabalho.painel(d, raiz)["etapas"] if e["certo_em"]}
    return set(estado.ler()["disciplinas"].get(d["id"], {}).get("certas", []))


def para_tela(d: Dict[str, Any], raiz: Path,
              aprovadas: Optional[Callable[[Dict[str, Any], Path], Set[str]]] = None) -> Dict[str, Any]:
    """Cada etapa que conta e tem narrativa, ligada ao roteiro dela. As perguntas e as variações só vão junto
    na etapa já aprovada; o `pedaco` que o aluno já escolheu vai sempre. Sem `aprovadas` (o site, onde
    nada roda), não vai pergunta, variação nem escolha."""
    narrativa = ler(d["id"], raiz)
    if not narrativa:
        return {"titulo": "", "etapas": []}
    feitas = aprovadas(d, raiz) if aprovadas else set()
    escolhas = estado.escolhas(d["id"]) if aprovadas else {}
    etapas = []
    for item in (d.get("avaliacao") or {}).get("etapas", []):
        e = str(item["e"])
        x = narrativa["etapas"].get(e)
        if not x or not item.get("roteiro"):
            continue
        liberada = e in feitas
        variacoes = x["variacoes"] if aprovadas else {}
        escolha = escolhas.get(e, "") if variacoes else ""
        etapas.append(dict(x, e=e, roteiro=item["roteiro"], nome=x["titulo"] or item.get("titulo") or "Etapa " + e,
                           total=len(x["perguntas"]), liberada=liberada, perguntas=x["perguntas"] if liberada else [],
                           tem_variacoes=bool(variacoes), variacoes=variacoes if liberada else {},
                           variacao=escolha, pedaco=variacoes.get(escolha, "")))
    return {"titulo": narrativa["titulo"], "etapas": etapas}


def escolher(d: Dict[str, Any], raiz: Path, e: str, variacao: str) -> bool:
    """Guarda a resposta a «Como foi esta etapa para você?», só na etapa feita e que tem variações."""
    etapa = next((x for x in para_tela(d, raiz, certas)["etapas"] if x["e"] == e), None)
    if variacao not in VARIACOES or not etapa or not etapa["liberada"] or not etapa["tem_variacoes"]:
        return False
    estado.escolher_variacao(d["id"], e, variacao)
    return True
