"""Os videos e artigos do roteiro: gera o videos.json (ao lado do catalogo.json) a partir do videos.yml de cada curso.

O videos.yml de um curso (ramo unif/2027.1) so guarda ids; os titulos vem SEMPRE do catalogo do canal e do
catalogo do Medium da familia (dois TSV dentro do proprio curso). Este modulo junta tudo num arquivo so, que o
app e o site leem do mesmo jeito (/api/videos no app, dados/videos.json no site).

    python3 -m jornada.videos                      # baixa do GitHub (ramo unif/2027.1) e reescreve videos.json
    python3 -m jornada.videos --de ~/pasta         # le <pasta>/<curso>/videos.yml de clones locais
    python3 -m jornada.videos --conferir           # nao escreve: sai com 1 se o videos.json esta velho

Formato (versao 1): {"versao", "ramo", "canal", "cursos": {curso: {"etapas": {pasta: {"videos", "artigos"}},
"chamados": {c: {"videos", "artigos"}}}}}. Um video e {"id", "titulo", "curto"} (curto = um short do canal);
um artigo e {"id", "titulo", "url"}. So etapas e chamados: o resto do videos.yml (apoio, aprofundar) fica no README.
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import caminhos

RAMO = "unif/2027.1"
ARQUIVO = "videos.json"
VERSAO = 1
_MEDIUM_ID = re.compile(r"[-/]([0-9a-f]{10,16})$")


def ler_yaml(texto: str) -> Dict[str, Any]:
    """O subconjunto de YAML que o videos.yml usa: chaves, listas de ids e textos, aninhados por indentacao."""
    raiz: Dict[str, Any] = {}
    pilha = [{"indent": -1, "parent": None, "key": None, "cont": raiz}]

    def materializar(frame, tipo):
        if frame["cont"] is None:
            frame["cont"] = tipo()
            frame["parent"][frame["key"]] = frame["cont"]
        return frame["cont"]

    for num, bruta in enumerate(texto.splitlines(), 1):
        sem = bruta.strip()
        if not sem or sem.startswith("#"):
            continue
        indent = len(bruta) - len(bruta.lstrip(" "))
        while len(pilha) > 1 and indent <= pilha[-1]["indent"]:
            pilha.pop()
        frame = pilha[-1]
        if sem.startswith("- "):
            cont = materializar(frame, list)
            if not isinstance(cont, list):
                raise ValueError("videos.yml linha %d: lista fora de lugar" % num)
            cont.append(_escalar(sem[2:]))
            continue
        chave, sep, resto = sem.partition(":")
        if sep != ":":
            raise ValueError("videos.yml linha %d: esperava 'chave:'" % num)
        cont = materializar(frame, dict)
        if not isinstance(cont, dict):
            raise ValueError("videos.yml linha %d: chave dentro de lista" % num)
        chave = chave.strip()
        if resto.strip() == "":
            cont[chave] = None
            pilha.append({"indent": indent, "parent": cont, "key": chave, "cont": None})
        else:
            cont[chave] = _escalar(resto)
    return raiz


def _escalar(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    return s


def ler_canal(texto: str) -> Dict[str, Any]:
    """id -> (titulo, origem). TSV de tres colunas: id, titulo, origem (shorts = um corte curto)."""
    cat = {}
    for linha in texto.splitlines():
        partes = linha.split("\t")
        if len(partes) >= 3 and partes[0].strip():
            cat[partes[0].strip()] = (partes[1], partes[2])
    return cat


def id_do_artigo(url: str) -> Optional[str]:
    caminho = re.split(r"[?#]", url.strip(), 1)[0].rstrip("/")
    m = _MEDIUM_ID.search(caminho)
    return m.group(1) if m else None


def ler_medium(texto: str) -> Dict[str, Any]:
    """id do artigo -> (titulo, url). TSV com cabecalho; as colunas titulo e url pelo nome."""
    cat: Dict[str, Any] = {}
    col = None
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        partes = linha.rstrip("\r").split("\t")
        if col is None:
            nomes = [p.strip().lower() for p in partes]
            if "url" in nomes and "titulo" in nomes:
                col = {n: i for i, n in enumerate(nomes)}
                continue
            col = {"titulo": 1, "url": 2}
        ti, ui = col["titulo"], col["url"]
        if len(partes) <= max(ti, ui):
            continue
        aid = id_do_artigo(partes[ui])
        if aid:
            cat[aid] = (partes[ti], partes[ui].strip())
    return cat


def _videos(ids: Any, canal: Dict[str, Any], onde: str) -> List[Dict[str, Any]]:
    saida = []
    for vid in ids or []:
        if vid not in canal:
            raise ValueError("%s: o video %s nao esta no catalogo do canal (nunca inventar titulo)" % (onde, vid))
        titulo, origem = canal[vid]
        saida.append({"id": vid, "titulo": titulo, "curto": origem.strip().lower() == "shorts"})
    # o short vem primeiro: e ele que a etapa mostra
    return sorted(saida, key=lambda v: not v["curto"])


def _artigos(ids: Any, medium: Dict[str, Any], onde: str) -> List[Dict[str, Any]]:
    saida = []
    for aid in ids or []:
        if aid not in medium:
            raise ValueError("%s: o artigo %s nao esta no catalogo do Medium (nunca inventar titulo)" % (onde, aid))
        titulo, url = medium[aid]
        saida.append({"id": aid, "titulo": titulo, "url": url})
    return saida


def _grupo(videos: Any, artigos: Any, canal, medium, onde: str) -> Dict[str, Any]:
    g = {"videos": _videos(videos, canal, onde), "artigos": _artigos(artigos, medium, onde)}
    return {k: v for k, v in g.items() if v}


def curso(yml: str, canal_tsv: str, medium_tsv: str, onde: str = "videos.yml") -> Dict[str, Any]:
    """Um curso: so as etapas e os chamados que tem video ou artigo."""
    dados = ler_yaml(yml)
    canal, medium = ler_canal(canal_tsv), ler_medium(medium_tsv)
    saida: Dict[str, Any] = {}
    for chave, vk, ak in (("etapas", "etapas", "artigos_etapas"), ("chamados", "chamados", "artigos_chamados")):
        v, a = dados.get(vk) or {}, dados.get(ak) or {}
        itens = {}
        for k in list(v) + [k for k in a if k not in v]:
            g = _grupo(v.get(k), a.get(k), canal, medium, "%s %s %s" % (onde, chave, k))
            if g:
                itens[k] = g
        if itens:
            saida[chave] = itens
    return saida


# ---------------------------------------------------------------- de onde vem o texto
def _da_internet(repo: str, ramo: str) -> Callable[[str], Optional[str]]:
    def ler(rel: str) -> Optional[str]:
        url = "https://raw.githubusercontent.com/%s/%s/%s" % (repo, ramo, rel)
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
    return ler


def _de_pasta(pasta: Path) -> Callable[[str], Optional[str]]:
    def ler(rel: str) -> Optional[str]:
        arq = pasta / rel
        return arq.read_text(encoding="utf-8") if arq.is_file() else None
    return ler


def gerar(cat: Dict[str, Any], leitor: Callable[[Dict[str, Any]], Callable[[str], Optional[str]]], ramo: str = RAMO) -> Dict[str, Any]:
    """leitor(disciplina) devolve ler(caminho) -> texto ou None. O catalogo do canal e o do Medium vem do proprio curso."""
    cursos: Dict[str, Any] = {}
    canal_nome = ""
    for d in cat["disciplinas"]:
        if not d.get("repo"):
            continue
        ler = leitor(d)
        yml = ler("videos.yml")
        if yml is None:
            continue
        dados = ler_yaml(yml)
        # os catalogos de um curso sem etapas nem chamados com video podem faltar; um id sem catalogo e erro, em curso()
        canal_tsv = (ler(dados["catalogo"]) if dados.get("catalogo") else None) or ""
        medium_tsv = (ler(dados["catalogo_medium"]) if dados.get("catalogo_medium") else None) or ""
        canal_nome = canal_nome or dados.get("canal", "")
        c = curso(yml, canal_tsv, medium_tsv, d["id"])
        cursos[d["id"]] = c   # curso com videos.yml e sem video de etapa nem de chamado (so apoio) fica com {}
    return {"versao": VERSAO, "ramo": ramo, "canal": canal_nome, "cursos": cursos}


def texto(dados: Dict[str, Any]) -> str:
    return json.dumps(dados, ensure_ascii=False, indent=1) + "\n"


def carregar() -> Dict[str, Any]:
    """O videos.json do app (JORNADA_VIDEOS troca por outro, nos testes). Sem o arquivo, sem videos."""
    arq = caminhos.videos()
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("cursos"), dict):
            return d
    except (OSError, ValueError):
        pass
    return {"versao": VERSAO, "ramo": "", "canal": "", "cursos": {}}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m jornada.videos", description=__doc__.split("\n")[0])
    ap.add_argument("--ramo", default=RAMO, help="o ramo dos cursos (padrao: %s)" % RAMO)
    ap.add_argument("--de", metavar="PASTA", help="le clones locais em PASTA/<curso>/ em vez de baixar do GitHub")
    ap.add_argument("--saida", metavar="ARQUIVO", help="onde escrever (padrao: o videos.json do app)")
    ap.add_argument("--conferir", action="store_true", help="nao escreve: sai com 1 se o arquivo nao e o que sairia agora")
    a = ap.parse_args(argv)
    cat = json.loads(caminhos.catalogo().read_text(encoding="utf-8"))

    def leitor(d: Dict[str, Any]) -> Callable[[str], Optional[str]]:
        if a.de:
            return _de_pasta(Path(a.de).expanduser() / d["id"])
        m = re.search(r"github\.com[/:]([^/]+/[^/]+?)(?:\.git)?$", d["repo"])
        if not m:
            raise ValueError("%s: repo sem endereco do GitHub: %s" % (d["id"], d["repo"]))
        return _da_internet(m.group(1), a.ramo)

    novo = texto(gerar(cat, leitor, a.ramo))
    destino = Path(a.saida) if a.saida else caminhos.videos()
    if a.conferir:
        atual = destino.read_text(encoding="utf-8") if destino.is_file() else ""
        print("videos.json em dia" if atual == novo else "videos.json velho: rode python3 -m jornada.videos")
        return 0 if atual == novo else 1
    destino.write_text(novo, encoding="utf-8")
    dados = json.loads(novo)
    print("%s: %d cursos, %d etapas, %d chamados" % (destino, len(dados["cursos"]),
          sum(len(c.get("etapas", {})) for c in dados["cursos"].values()),
          sum(len(c.get("chamados", {})) for c in dados["cursos"].values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
