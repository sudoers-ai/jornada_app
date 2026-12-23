"""Catalogo, estado no disco e conteudo das disciplinas.

Uma disciplina e um repositorio git comum. A Jornada nao guarda copia de nada:
le o README, os roteiros e o Makefile direto da pasta baixada, entao o que o
aluno ve aqui e sempre o que esta no repositorio.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from . import atualizacao, caminhos, noar, trabalho

ID_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
TAMANHO_MAX_TEXTO = 3 * 1024 * 1024

EXT_MARKDOWN = {".md", ".markdown"}
EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".bmp"}


# ------------------------------------------------------------------ catalogo
def carregar_catalogo() -> Dict[str, Any]:
    with open(caminhos.catalogo(), encoding="utf-8") as f:
        cat = json.load(f)
    vistos = set()
    trilhas = {t.get("id") for t in cat.get("trilhas", [])}
    _validar_artigos(cat.get("artigos"), {d.get("id") for d in cat.get("disciplinas", [])})
    for d in cat.get("disciplinas", []):
        if not ID_VALIDO.match(d.get("id", "")):
            raise ValueError("catalogo.json: id invalido: %r" % d.get("id"))
        if d["id"] in vistos:
            raise ValueError("catalogo.json: id repetido: %s" % d["id"])
        # o jeito antigo: a disciplina diz a trilha dela (hoje as trilhas listam as disciplinas)
        if d.get("trilha") is not None and d["trilha"] not in trilhas:
            raise ValueError("catalogo.json: %s aponta para a trilha inexistente %r" % (d["id"], d.get("trilha")))
        vistos.add(d["id"])
        d.setdefault("inicio", "README.md")
        _validar_avaliacao(d)
    for d in cat.get("disciplinas", []):
        # a integracao de uma disciplina com outra precisa das duas no ar ao mesmo tempo
        i = d.get("integracao")
        if i is None:
            continue
        roteiro = str(i.get("roteiro", "")) if isinstance(i, dict) else ""
        if not isinstance(i, dict) or i.get("com") not in vistos or i.get("com") == d["id"]:
            raise ValueError("catalogo.json: %s integra com uma disciplina inexistente" % d["id"])
        if not roteiro.endswith(".md") or roteiro.startswith("/") or ".." in roteiro.split("/"):
            raise ValueError("catalogo.json: %s: roteiro da integracao invalido %r" % (d["id"], roteiro))
    _validar_jornadas(cat, vistos)
    return cat


def _validar_jornadas(cat: Dict[str, Any], reais: set) -> None:
    """As jornadas da tela inicial (no catalogo, "trilhas"): Fundamentos, as jornadas de carreira, cada uma
    com a sua insignia, e os outros laboratorios. Cada jornada lista as suas disciplinas, e uma disciplina pode
    estar em mais de uma. As que ainda nao tem repositorio ficam em "em_breve"; quando a disciplina entra no
    catalogo, vale ela, e a de em_breve sai sozinha."""
    breve: List[Dict[str, Any]] = []
    for e in cat.get("em_breve") or []:
        if not isinstance(e, dict) or not ID_VALIDO.match(str(e.get("id", ""))) or not e.get("titulo"):
            raise ValueError("catalogo.json: em_breve: item sem id ou sem titulo: %r" % (e,))
        if e["id"] not in reais and all(b["id"] != e["id"] for b in breve):
            breve.append(e)
    cat["em_breve"] = breve
    conhecidas = reais | {e["id"] for e in breve}
    vistas: set = set()
    listadas: set = set()
    for t in cat.get("trilhas", []):
        if not ID_VALIDO.match(str(t.get("id", ""))) or t["id"] in vistas or not t.get("titulo"):
            raise ValueError("catalogo.json: trilha sem id, repetida ou sem titulo: %r" % (t.get("id"),))
        vistas.add(t["id"])
        lista = t.setdefault("disciplinas", [])
        lista.extend(d["id"] for d in cat.get("disciplinas", []) if d.get("trilha") == t["id"] and d["id"] not in lista)
        for i in lista:
            if i not in conhecidas:
                raise ValueError("catalogo.json: a trilha %s lista a disciplina inexistente %r" % (t["id"], i))
        listadas.update(lista)
    soltas = reais - listadas
    if soltas:
        raise ValueError("catalogo.json: disciplina fora de todas as trilhas: %s" % ", ".join(sorted(soltas)))


def _validar_avaliacao(d: Dict[str, Any]) -> None:
    """As etapas que contam na entrega do MBA (tela Meu trabalho)."""
    a = d.get("avaliacao")
    if a is None:
        return
    erro = "catalogo.json: %s: avaliacao: " % d["id"]
    if not isinstance(a, dict) or not isinstance(a.get("etapas"), list) or not a["etapas"]:
        raise ValueError(erro + "falta a lista de etapas")
    vistas = set()
    for e in a["etapas"]:
        if not isinstance(e, dict) or not re.match(r"^[0-9]{1,2}$", str(e.get("e", ""))) or not e.get("titulo"):
            raise ValueError(erro + "etapa sem numero ou sem titulo: %r" % e)
        e["e"] = str(e["e"])
        if e["e"] in vistas:
            raise ValueError(erro + "etapa repetida: %s" % e["e"])
        vistas.add(e["e"])
        if e.get("insignia") is not None and not re.match(r"^[a-z_]{1,30}$", str(e["insignia"])):
            raise ValueError(erro + "insignia invalida na etapa %s: %r" % (e["e"], e["insignia"]))
        r = e.get("roteiro")
        if r is not None and (not str(r).endswith(".md") or str(r).startswith("/") or ".." in str(r).split("/")):
            raise ValueError(erro + "roteiro invalido: %r" % r)


def _validar_artigos(artigos: Any, ids: set) -> None:
    """Os artigos da tela inicial: grupos de links, cada um com as disciplinas que o citam."""
    if artigos is None:
        return
    erro = "catalogo.json: artigos: "
    if not isinstance(artigos, dict) or not isinstance(artigos.get("grupos"), list):
        raise ValueError(erro + "falta a lista de grupos")
    if artigos.get("perfil") is not None and not str(artigos["perfil"]).startswith("https://"):
        raise ValueError(erro + "o perfil precisa de um endereco https")
    for g in artigos["grupos"]:
        if not isinstance(g, dict) or not g.get("titulo") or not isinstance(g.get("itens"), list):
            raise ValueError(erro + "grupo sem titulo ou sem itens: %r" % g)
        for a in g["itens"]:
            if not isinstance(a, dict) or not a.get("titulo") or not str(a.get("url", "")).startswith("https://"):
                raise ValueError(erro + "artigo sem titulo ou sem endereco https: %r" % a)
            fora = [x for x in a.get("disciplinas", []) if x not in ids]
            if fora:
                raise ValueError(erro + "%s cita disciplinas que nao existem: %s" % (a["titulo"], ", ".join(map(str, fora))))


def buscar(cat: Dict[str, Any], id_: str) -> Dict[str, Any]:
    for d in cat["disciplinas"]:
        if d["id"] == id_:
            return d
    raise KeyError(id_)


def pasta_da(id_: str) -> Path:
    if not ID_VALIDO.match(id_):
        raise KeyError(id_)
    return caminhos.pasta() / id_


def instalada(id_: str) -> bool:
    return pasta_da(id_).is_dir()


# -------------------------------------------------------------------- estado
def _git(pasta: Path, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(pasta)] + list(args), capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def situacao(cat: Dict[str, Any]) -> List[Dict[str, Any]]:
    """O catalogo, com o que existe de fato na maquina do aluno."""
    no_ar = {x["id"]: x["no_ar"] for x in noar.agora(cat)["disciplinas"] if x["aqui"]}
    saida = []
    for d in cat["disciplinas"]:
        pasta = pasta_da(d["id"])
        item = dict(d)
        item["instalada"] = pasta.is_dir()
        item["disponivel"] = bool(d.get("repo"))
        item["caminho"] = str(pasta)
        if d.get("avaliacao"):
            item["tokens"] = trabalho.maximo_por_etapas(trabalho.etapas_que_contam(d["avaliacao"]))
        if item["instalada"]:
            item["commit"] = _git(pasta, "log", "-1", "--format=%h %cs")
            item["containers"] = no_ar.get(d["id"], 0)
            item["tem_inicio"] = (pasta / d["inicio"]).is_file()
        saida.append(item)
    return saida


# --------------------------------------------------------- antes de atualizar
_LEIA = re.compile(r"leia antes|j[aá] usava|j[aá] atualiz", re.IGNORECASE)


def _secoes(md: str) -> Dict[str, str]:
    """Secoes do Markdown que falam com quem ja usa o repositorio: titulo -> texto."""
    saida: Dict[str, str] = {}
    titulo, nivel, cerca = "", 0, ""
    for linha in md.splitlines():
        f = re.match(r"\s*(`{3,}|~{3,})", linha)
        if f and not cerca:
            cerca = f.group(1)
        elif f and linha.strip().startswith(cerca):
            cerca = ""
        h = None if cerca else re.match(r"(#{1,6})\s+(.*)", linha)
        if h:
            if titulo and len(h.group(1)) <= nivel:
                titulo = ""
            if not titulo and _LEIA.search(h.group(2)):
                titulo, nivel = h.group(2).strip(), len(h.group(1))
        if titulo:
            saida[titulo] = saida.get(titulo, "") + linha + "\n"
    return saida


def _para_a_tela(nomes: Set[str]) -> List[str]:
    return sorted(os.fsencode(n).decode("utf-8", "replace") for n in nomes)


def _nomes(raiz: Path, comando: str, *args: str) -> Set[str]:
    """Os arquivos que um comando do git lista, com espaco e acento como sao."""
    try:
        r = subprocess.run(["git", "-C", str(raiz), comando, "-z"] + list(args), capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {os.fsdecode(n) for n in r.stdout.split(b"\0") if n} if r.returncode == 0 else set()


def novidades(id_: str) -> Dict[str, Any]:
    """O que o git pull vai trazer, sem aplicar nada (so `git fetch`). Se a atualizacao anterior morreu no meio, desfaz e avisa."""
    raiz = pasta_da(id_)
    vazio: Dict[str, Any] = {"commits": [], "leia": [], "conflito": [], "voltam": [], "erro": None}
    volta = atualizacao.recuperar(raiz)
    if volta:
        return dict(vazio, erro=volta[1])
    try:
        r = subprocess.run(["git", "-C", str(raiz), "fetch", "-q"], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except (OSError, subprocess.SubprocessError):
        return dict(vazio, erro="Não consegui consultar o GitHub.")
    if r.returncode != 0:
        return dict(vazio, erro="Não consegui consultar o GitHub: " + (r.stderr.strip().splitlines() or ["sem detalhe"])[-1])
    if not _git(raiz, "rev-parse", "--verify", "-q", "@{u}") or atualizacao.ramo_sumiu(raiz):
        return dict(vazio, erro="Esta pasta está numa versão que não existe no GitHub.")
    commits = [c for c in _git(raiz, "log", "--format=%s", "--no-merges", "HEAD..@{u}").splitlines() if c]
    novos = _nomes(raiz, "diff", "--name-only", "--no-renames", "HEAD...@{u}")
    meus = _nomes(raiz, "diff", "--name-only", "--no-renames", "HEAD") & novos
    # o que a pessoa so apagou nao fica como esta: volta, se o curso novo ainda o tem e ela nao usou git rm
    apagados = {p for p in meus if not os.path.lexists(str(raiz / p))}
    voltam = (apagados - _nomes(raiz, "diff", "--cached", "--name-only", "--no-renames", "HEAD")) & \
        _nomes(raiz, "ls-tree", "-r", "--name-only", "@{u}") if apagados else set()
    antes = _secoes(_git(raiz, "show", "HEAD:README.md"))
    depois = _secoes(_git(raiz, "show", "@{u}:README.md"))
    leia = [{"titulo": t, "texto": x} for t, x in depois.items() if novos and antes.get(t) != x]
    return {"commits": commits, "leia": leia, "conflito": _para_a_tela(meus - apagados), "voltam": _para_a_tela(voltam), "erro": None}


# ------------------------------------------------------------------ conteudo
def _tipo(arquivo: Path) -> str:
    ext = arquivo.suffix.lower()
    if ext in EXT_MARKDOWN:
        return "markdown"
    if ext == ".ipynb":
        return "notebook"
    if ext in EXT_IMAGEM:
        return "imagem"
    return "texto"


def ler_doc(id_: str, relativo: str) -> Dict[str, Any]:
    """Um arquivo da disciplina, pronto para a tela.

    Pasta vira o README dela (ou a lista dos arquivos, se nao houver README).
    """
    raiz = pasta_da(id_)
    if not raiz.is_dir():
        raise FileNotFoundError(id_)
    alvo = caminhos.dentro_de(raiz, relativo or "README.md")
    if alvo.is_dir():
        for nome in ("README.md", "readme.md", "Readme.md"):
            if (alvo / nome).is_file():
                alvo = alvo / nome
                break
        else:
            itens = []
            for filho in sorted(alvo.iterdir(), key=lambda p: (p.is_file(), p.name.lower())):
                if filho.name.startswith(".") or filho.name == "__pycache__":
                    continue
                itens.append({"nome": filho.name, "pasta": filho.is_dir()})
            return {"caminho": _rel(raiz, alvo), "tipo": "pasta", "itens": itens}
    if not alvo.is_file():
        raise FileNotFoundError(relativo)
    tipo = _tipo(alvo)
    doc: Dict[str, Any] = {"caminho": _rel(raiz, alvo), "tipo": tipo}
    if tipo == "imagem":
        return doc
    if alvo.stat().st_size > TAMANHO_MAX_TEXTO:
        doc["tipo"] = "grande"
        doc["bytes"] = alvo.stat().st_size
        return doc
    bruto = alvo.read_bytes()
    if b"\x00" in bruto[:4096]:
        doc["tipo"] = "binario"
        doc["bytes"] = len(bruto)
        return doc
    doc["texto"] = bruto.decode("utf-8", errors="replace")
    return doc


def _rel(raiz: Path, alvo: Path) -> str:
    rel = alvo.resolve().relative_to(raiz.resolve()).as_posix()
    return "" if rel == "." else rel


# ------------------------------------------------------------------ comandos
_ALVO = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*:(?!=)[^#\n]*?(?:##\s*(.*))?$")
_SECAO = re.compile(r"^#\s*-{3,}\s*(.+?)\s*-*\s*$")
_PARAM = re.compile(r"\$\(([a-z][a-z0-9_]*)\)")
_OBRIGATORIO = re.compile(r"test\s+-n\s+\"?\$\(([a-z][a-z0-9_]*)\)")
# "APAGA o banco" pede confirmacao; "NAO apaga os dados" nao
# alvos de quem cuida do repositorio (testar-trilha, notebooks...): nunca viram botao
_MANUTENCAO = re.compile(r"^\(?\s*manuten[cç][aã]o\b", re.IGNORECASE)
_PERIGO = re.compile(r"(?<!nao )(?<!não )\bapaga", re.IGNORECASE)


def comandos(d: Dict[str, Any]) -> Dict[str, Any]:
    """Os atalhos da disciplina, tirados do proprio Makefile.

    Os repositorios da Jornada documentam cada alvo com `alvo: ## descricao`
    (e o que o `make ajuda` imprime). So esses alvos viram botao. Parametros
    sao as variaveis minusculas usadas na receita: $(e), $(t), $(s)...
    O catalogo pode acrescentar atalhos ("comandos") a quem nao tem Makefile.
    """
    raiz = pasta_da(d["id"])
    extras = [dict(x, grupo="atalhos", parametros=[], perigoso=False) for x in d.get("comandos", [])]
    makefile = raiz / "Makefile"
    if makefile.is_file():
        alvos = _ler_makefile(makefile.read_text(encoding="utf-8", errors="replace"), raiz)
        nomes = {a["nome"] for a in alvos}  # o Makefile da disciplina vale mais que o catalogo
        return {"origem": "Makefile", "alvos": alvos + [x for x in extras if x["nome"] not in nomes]}
    if any((raiz / n).is_file() for n in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")):
        return {"origem": "compose", "alvos": _alvos_compose(raiz) + extras}
    return {"origem": None, "alvos": []}


# o compose precisa estar em posicao de comando: `dica "docker compose up -d"` e so texto
_COMPOSE_UP = re.compile(r"(?:^\s*|[;&|(]\s*|\b(?:then|do|else)\s+)[@-]*(?:exec |sudo )?"
                         r"(?:\$\(\w+\)|docker[ -]compose\b|\$\{?DC\}?)[^\n#\"']*(?:[\"'][^\"']*[\"'][^\n#\"']*)*\bup\b")
_SCRIPT = re.compile(r"\b(scripts/[\w./-]+\.sh)\b")


# um programa em que o aluno digita: `docker exec -it ... psql`, `docker run --rm -ti ... bash`
_TTY = re.compile(r"(?:\bdocker(?:[ -]compose)?\b|\$\(DC\)|\$\{?DC\}?)[^\n]*?\s(?:exec|run)\b[^\n]*?\s(?:-it|-ti|-t|--tty)(?=\s|$)")


def sobe_containers(receita: str, raiz: Optional[Path] = None) -> bool:
    """A receita (ou um script que ela chama) executa `docker compose up`?"""
    return _procura(_COMPOSE_UP, receita, raiz)


def interativo(receita: str, raiz: Optional[Path] = None) -> bool:
    """A receita abre um terminal de verdade (psql, bash num container), e nao so imprime a saida?"""
    return _procura(_TTY, receita, raiz)


def _procura(rx: "re.Pattern[str]", receita: str, raiz: Optional[Path]) -> bool:
    """O padrao aparece num comando da receita ou de um script que ela chama? (echo e comentario nao contam)"""
    def tem(linhas: str) -> bool:
        return any(rx.search(l) for l in linhas.splitlines()
                   if not re.match(r"\s*(?:#|@?(?:echo|printf)\b)", l))
    if tem(receita):
        return True
    if raiz is not None:
        for rel in _SCRIPT.findall(receita):
            try:
                if tem(caminhos.dentro_de(raiz, rel).read_text(encoding="utf-8", errors="replace")):
                    return True
            except OSError:
                continue
    return False


def _ler_makefile(texto: str, raiz: Optional[Path] = None) -> List[Dict[str, Any]]:
    alvos: List[Dict[str, Any]] = []
    grupo = ""
    atual: Optional[Dict[str, Any]] = None
    receita: List[str] = []

    def fechar() -> None:
        if atual is None:
            return
        corpo = "\n".join(receita)
        obrig = set(_OBRIGATORIO.findall(corpo))
        nomes: List[str] = []
        for n in _PARAM.findall(corpo):
            if n not in nomes:
                nomes.append(n)
        atual["sobe"] = sobe_containers(corpo, raiz)
        atual["interativo"] = interativo(corpo, raiz)
        atual["parametros"] = [{"nome": n, "obrigatorio": n in obrig} for n in nomes]

    for linha in texto.splitlines():
        if linha.startswith("\t"):
            receita.append(linha)
            continue
        m = _SECAO.match(linha)
        if m:
            grupo = m.group(1).strip()
            continue
        m = _ALVO.match(linha)
        if not m or m.group(1).startswith("."):
            continue
        fechar()
        receita = []
        atual = None
        if m.group(2) is None:
            continue
        descricao = m.group(2).strip()
        if _MANUTENCAO.match(descricao) or _MANUTENCAO.match(grupo):
            continue
        atual = {
            "nome": m.group(1),
            "descricao": descricao,
            "grupo": grupo,
            "perigoso": bool(_PERIGO.search(descricao)),
        }
        alvos.append(atual)
    fechar()
    return alvos


def _alvos_compose(raiz: Path) -> List[Dict[str, Any]]:
    """Disciplina sem Makefile: os tres comandos do docker compose que o README pede."""
    prepara = ""
    if (raiz / ".env.example").is_file() and not (raiz / ".env").is_file():
        prepara = "cp -n .env.example .env && "
    return [
        {"nome": "subir", "descricao": "sobe os containers em segundo plano", "grupo": "docker compose",
         "comando": prepara + "docker compose up -d", "sobe": True, "parametros": [], "perigoso": False},
        {"nome": "status", "descricao": "mostra o estado dos containers", "grupo": "docker compose",
         "comando": "docker compose ps -a", "parametros": [], "perigoso": False},
        {"nome": "parar", "descricao": "para os containers (mantem os dados)", "grupo": "docker compose",
         "comando": "docker compose stop", "parametros": [], "perigoso": False},
    ]
