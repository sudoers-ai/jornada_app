"""O site da Jornada: a vitrine estatica, so de leitura, que vai para a internet.

    JORNADA_CONFIG=<cadastro do Mestre> python3 -m jornada.site --saida site --fontes /tmp/fontes
    JORNADA_CONFIG=<cadastro do Mestre> python3 -m jornada.site --exportar-mestre mestre.json
    python3 -m jornada.site --mestre mestre.json --saida site --fontes /tmp/fontes   # sem o e-mail

Mostra a Jornada de quem esta cadastrado em JORNADA_CONFIG no nivel maximo: todas as insignias,
todas as paginas concluidas e os niveis fechados. Os roteiros vem de um clone novo de cada
disciplina, so o que esta no GitHub, e nunca da pasta de trabalho de ninguem.

Nada roda no site: nao ha servidor, terminal nem token. O e-mail do aluno e a pasta da maquina
nao saem daqui (o gerador confere antes de terminar). Quem quer fazer instala a Jornada na
propria maquina: a etapa 1 de Primeiros passos (ETAPA1).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

from . import __version__, caminhos, disciplinas, llms, narrativa, trabalho, videos

ETAPA1 = ("jornada_primeiros_passos", "trilha/01_sua_maquina/README.md")
# o que o site mostra de cada disciplina: os roteiros, as imagens e os arquivos de texto que eles citam
PADROES = ["*.md", "*.ipynb", "*.png", "*.jpg", "*.jpeg", "*.gif", "*.svg", "*.webp", "*.py", "*.sql", "*.sh",
           "*.yml", "*.yaml", "*.toml", "*.dbml", "*.txt", "*.csv", "*.json", "*.js", "*.cypher", "*.drawio",
           "Makefile", "Dockerfile", "liga.versao", "inputrc"]
ROTEIRO = re.compile(r"\.(md|ipynb)$", re.I)
IMAGEM = re.compile(r"\.(png|jpe?g|gif|svg|webp)$", re.I)
TEXTO = re.compile(r"(\.(py|sql|sh|ya?ml|toml|dbml|txt|csv|json|js|cypher|drawio)|(^|/)(Makefile|Dockerfile|liga\.versao|inputrc))$", re.I)
# o que vai para a pagina do cadastro: sem o e-mail
PUBLICO = ("nome", "brasao", "desde")
# com --mestre, o site sai de um arquivo so com o que ja e publico; o cadastro da conta e este, de mentira
FICTICIO = "vitrine@jornada.invalid"
# a confirmacao do Google Search Console (22/12/2026): so na pagina principal, nao na de um Heroi (fork, outro endereco)
GOOGLE_VERIFICACAO = "mBVWGrmwqSYGhZSVXlG_TUb5K_a68Od9-BW5WJBMDKc"


def _git(*args: str, cwd: Path = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def baixar(cat: Dict[str, Any], fontes: Path) -> List[str]:
    """Um clone novo e raso de cada disciplina publicada, so com o que o site mostra."""
    fontes.mkdir(parents=True, exist_ok=True)
    feitas = []
    for d in cat["disciplinas"]:
        if not d.get("repo"):
            continue
        destino = fontes / d["id"]
        if destino.exists():
            shutil.rmtree(destino)
        _git("clone", "-q", "--depth", "1", "--filter=blob:limit=1m", "--no-checkout", d["repo"], str(destino))
        _git("sparse-checkout", "set", "--no-cone", *PADROES, cwd=destino)
        _git("checkout", "-q", cwd=destino)
        feitas.append(d["id"])
    return feitas


def _publico(al: Dict[str, Any]) -> Dict[str, Any]:
    return dict({k: al[k] for k in PUBLICO if k in al}, codigo=trabalho.codigo_heroi(al["email"]))


# o curriculo (LinkedIn) do mestre.json: so estas chaves vao para o site, e nenhum texto com cara de e-mail ou telefone
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w][\w.-]*[\w]")
_TELEFONE = re.compile(r"\d[\d\s().+-]{6,}\d")


def _parece_contato(texto: str) -> bool:
    """Um texto com cara de e-mail ou de telefone (uma sequencia com 8 digitos ou mais)."""
    if _EMAIL.search(texto):
        return True
    return any(sum(c.isdigit() for c in t) >= 8 for t in _TELEFONE.findall(texto))


def _textos_do_curriculo(cur: Dict[str, Any]) -> List[str]:
    textos = [cur.get("fonte"), cur.get("nota"), cur.get("link")]
    for j in cur.get("jornadas") or []:
        textos += [j.get("perfil"), j.get("nivel"), j.get("evidencias")]
    for a in cur.get("alem") or []:
        textos += [a.get("tema"), a.get("evidencias")]
    return [t for t in textos if isinstance(t, str) and t]


def _curriculo_publico(cur: Dict[str, Any]) -> Dict[str, Any]:
    """So as chaves conhecidas do curriculo (LinkedIn) vao para o site; o link so se for https://. Recusa a
    geracao, com erro claro, se algum texto parecer e-mail ou telefone: o site nunca inventa nem publica contato."""
    out: Dict[str, Any] = {}
    for k in ("fonte", "nota"):
        if cur.get(k):
            out[k] = cur[k]
    if isinstance(cur.get("link"), str) and cur["link"].startswith("https://"):
        out["link"] = cur["link"]
    jornadas = [{k: j[k] for k in ("perfil", "nivel", "evidencias") if k in j}
                for j in cur.get("jornadas") or [] if isinstance(j, dict)]
    if jornadas:
        out["jornadas"] = jornadas
    alem = [{k: a[k] for k in ("tema", "evidencias") if k in a}
            for a in cur.get("alem") or [] if isinstance(a, dict)]
    if alem:
        out["alem"] = alem
    if any(_parece_contato(t) for t in _textos_do_curriculo(out)):
        raise SystemExit("jornada.site: o currículo tem algo com cara de e-mail ou telefone; o site não foi gerado")
    return out


def _escrever(arq: Path, dados: Any) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _arquivos(raiz: Path) -> List[str]:
    return sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file() and ".git" not in p.relative_to(raiz).parts)


# Os cursos "em breve" do Mapa (jornada/web/mapa_em_breve.json): o Mestre conta cada um como concluido,
# para o total ficar sempre no maximo. O valor sai da mesma tabela do trabalho.py de um curso completo:
# as etapas do iniciante, tres chamados por nivel de carreira e uma pergunta do Cogno por nivel. Quando o
# id entra no catalogo (vira disciplina de verdade), o catalogo passa a valer e o cartao nao conta mais.
def _valor_curso_em_breve(etapas: int) -> int:
    return trabalho.maximo_por_etapas(etapas)


def _cartoes_em_breve() -> List[Dict[str, Any]]:
    """Os cartoes "em breve" do Mapa (jornada/web/mapa_em_breve.json) que tem etapas que contam."""
    try:
        dados = json.loads((caminhos.WEB / "mapa_em_breve.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    cartoes = dados.get("cartoes") if isinstance(dados, dict) else dados
    return [c for c in (cartoes or []) if c.get("id") and c.get("etapas")]


def _em_breve_mestre(ids_catalogo: set) -> List[Dict[str, Any]]:
    fora = []
    for c in _cartoes_em_breve():
        if c["id"] in ids_catalogo:
            continue
        fora.append({"id": c["id"], "titulo": c.get("titulo"), "nome": c.get("nome"),
                     "etapas": c["etapas"], "valor": _valor_curso_em_breve(c["etapas"])})
    return fora


def _mestre_cursos() -> Dict[str, int]:
    """A lista que fixa o saldo do Mestre (jornada/mestre_cursos.json): por curso, as etapas que contam."""
    try:
        dados = json.loads(caminhos.MESTRE_CURSOS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {c["id"]: c["etapas"] for c in dados.get("cursos", []) if c.get("id")}


def _total_mestre(r: Dict[str, Any]) -> int:
    """O saldo do Mestre nunca encolhe: por curso da lista fixa, o maior numero de etapas entre a lista
    e o catalogo/em breve atual, pela tabela do trabalho.py. Um curso novo so soma quando entra na lista."""
    pin = _mestre_cursos()
    atual: Dict[str, int] = {}
    for i in r["disciplinas"]:
        atual[i["id"]] = next((n["total"] for n in i["niveis"] if n["nivel"] == "iniciante"), 0)
    for c in _cartoes_em_breve():
        atual.setdefault(c["id"], c["etapas"])
    return sum(trabalho.maximo_por_etapas(max(pin[cid], atual.get(cid, 0))) for cid in pin)


def _vitrine(r: Dict[str, Any], publico: Dict[str, Any]) -> Dict[str, Any]:
    """O resumo no nivel maximo: os niveis fechados, todas as insignias e as missoes cumpridas.
    Os certificados ficam so os de verdade: um token CERT- e uma prova que o Cogno confere."""
    r = dict(r, aluno=publico, a_confirmar=0, nivel_brasao=3, resiliencia=max(r.get("resiliencia") or 0, 120))
    for i in r["disciplinas"]:
        i["a_confirmar"] = 0
        for n in i["niveis"]:
            n.update(estado="feito", feitos=n["total"], a_confirmar=0)
            # o maximo do nivel pela tabela do trabalho.py: cada item no prazo e sem dica, mais as
            # perguntas do Cogno somadas no teto (PERGUNTAS_POR_NIVEL, meia hora cada), no nivel certo
            n["moedas"] = (n["total"] * trabalho.valor_item(n["nivel"])
                           + trabalho.PERGUNTAS_POR_NIVEL * trabalho.PADRAO[n["nivel"]]["pergunta"])
        # o Mestre fica sempre no maximo: o saldo e o maximo saem da conta acima, nunca do mestre.json,
        # entao uma disciplina ou uma pergunta nova no catalogo ja entra no total sem ninguem editar nada
        i["saldo"] = i["maximo"] = sum(n["moedas"] for n in i["niveis"])
    r["liga"] = {"saldo": 0, "creditos": []}  # os creditos da Liga do cadastro (valores e datas) nao vao para o site
    # o Mestre conta tambem os cursos "em breve" do Mapa como concluidos (so o site; o aluno comum nao ganha nada)
    r["em_breve_mestre"] = _em_breve_mestre({i["id"] for i in r["disciplinas"]})
    # o saldo sai da lista fixa (mestre_cursos.json) e nunca encolhe: some um curso ou mude as etapas, o
    # total nao cai; um curso novo so soma quando a lista e atualizada (o teste cobra isso no mesmo commit)
    r["total"] = _total_mestre(r)
    ids = {i["id"] for i in r["insignias"]}
    for i in r["insignias"]:
        i["ganhou"] = not i.get("em_breve")   # a que ainda nao abriu (Bilingue) nao e ganha nem pelo Mestre
    for _, (i, nome, como) in sorted(trabalho._SO_COGNO.items()):
        if i not in ids:
            r["insignias"].append({"id": i, "nome": nome, "como": como, "grupo": "resiliencia", "ganhou": True, "frase": None})
    # o codigo de Heroi (BRASAO- decisao, valor trabalho.VALOR_HEROI) ja fica fora de r["insignias"] (trabalho.insignias
    # o exclui): a vitrine do site so mostra a insignia de professor de verdade, nunca o valor reservado do Heroi.
    r["posto"] = trabalho.posto(r.get("titulos"), r["insignias"])   # o Mestre da vitrine tem todas as insignias: «Mestre dos Dados»
    r["insignias"].append({"id": "decisao", "nome": trabalho.MOTIVOS[0], "grupo": "professor", "ganhou": True, "frase": None,
                           "como": "Rara por natureza: professores de disciplinas diferentes indicaram você."})
    m = dict(r.get("missoes") or {})
    m["feitas"] = sorted(trabalho.MISSOES)
    if "codigo" in m:
        m["codigo"] = publico.get("codigo")
    if "pontos" in m:
        m["pontos"] = sum(trabalho.MISSOES.values())
    r["missoes"] = m
    return r


# Os títulos da Liga (não os nomes das disciplinas): a lista fechada que o heroi.json de um fork pode usar.
TITULOS_LIGA = ("Recruta", "Guardião Iniciante", "Guardião Júnior", "Guardião Pleno",
                "Guardião Sênior", "Mestre da jornada", "Mestre dos Dados")


def carregar_heroi(caminho: Path, cat: Dict[str, Any]) -> Dict[str, Any]:
    """Le e confere o heroi.json de um fork: a identidade do Heroi na pagina inicial (o progresso vem do
    mestre.json, como no do Mestre). titulo e da lista fechada dos certificados; frase ate 80 caracteres;
    brasao com emblema e cor; codigo LIGA- (o do Cogno) e selo de 8 caracteres, que so o Cogno reconhece."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    nome = str(dados.get("nome") or "").strip()
    if not 3 <= len(nome) <= 80:
        raise SystemExit("jornada.site: o heroi.json precisa de um nome de Herói (de 3 a 80 letras)")
    titulo = str(dados.get("titulo") or "").strip()
    if titulo not in TITULOS_LIGA:
        raise SystemExit("jornada.site: o título do Herói precisa ser um dos títulos da Liga: %s" % ", ".join(TITULOS_LIGA))
    frase = str(dados.get("frase") or "").strip()
    if len(frase) > 80:
        raise SystemExit("jornada.site: a frase do Herói tem até 80 caracteres")
    brasao = dados.get("brasao") or {}
    emblema, cor = brasao.get("emblema", 0), brasao.get("cor", 0)
    if not (isinstance(emblema, int) and 0 <= emblema <= 7 and isinstance(cor, int) and 0 <= cor <= 7):
        raise SystemExit("jornada.site: o brasão do Herói tem emblema de 0 a 7 e cor de 0 a 7")
    codigo = str(dados.get("codigo") or "").strip().upper()
    if codigo and not trabalho._HEROI.match(codigo):
        raise SystemExit("jornada.site: o código do Herói tem o formato LIGA-XXXXXX")
    selo = str(dados.get("selo") or "").strip().upper()
    if selo and len(selo) != 8:
        raise SystemExit("jornada.site: o selo do Herói tem 8 caracteres (o Cogno os gera)")
    return {"nome": nome, "titulo": titulo, "frase": frase, "brasao": {"emblema": emblema, "cor": cor},
            "codigo": codigo or None, "selo": selo or None}


def _pagina(saida: Path, heroi: Dict[str, Any] = None) -> None:
    """A pagina do app, com os caminhos relativos (o site pode morar numa subpasta) e o modo site ligado."""
    web = caminhos.WEB
    for f in web.rglob("*"):
        if f.is_file() and f.name != "index.html":
            alvo = saida / f.relative_to(web)
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, alvo)
    html = (web / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/', 'href="').replace('src="/', 'src="')
    # o carimbo da geracao (UTC, ao segundo): vai nos arquivos do index e, via JORNADA_SITE.v, nos JSON que o app.js busca
    carimbo = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    html = re.sub(r'((?:href|src)="(?!#|https?:|data:)[^"?#]+\.(?:css|js|jpg|png|svg|ico))"', r'\1?v=%s"' % carimbo, html)
    config = json.dumps({"etapa1": list(ETAPA1), "gerado": dt.date.today().isoformat(), "v": carimbo})
    extra = (" window.JORNADA_HEROI = %s;" % json.dumps(heroi, ensure_ascii=False)) if heroi else ""
    html = html.replace('<script src="vendor/marked', '<script>window.JORNADA_SITE = %s;%s</script>\n<script src="vendor/marked' % (config, extra), 1)
    html = html.replace("<title>Jornada</title>", "<title>Jornada · Liga Sudoers</title>\n<meta name=\"description\" content=\"A Jornada da Liga Sudoers: as jornadas de dados, os roteiros e a Liga. Para fazer, instale na sua máquina.\">"
                        "\n<link rel=\"alternate\" type=\"text/plain\" href=\"llms.txt\" title=\"Resumo da Jornada para IAs\">")
    if not heroi:
        html = html.replace("<title>", "<meta name=\"google-site-verification\" content=\"%s\">\n<title>" % GOOGLE_VERIFICACAO, 1)
    # quem le a pagina sem JavaScript (as IAs, por exemplo) acha o resumo e o caminho para o llms.txt
    html = html.replace("<body>", "<body>\n<noscript><p>Jornada de Dados da Liga Sudoers: uma trilha gratuita e prática para aprender dados fazendo, em português. "
                        "Esta página precisa de JavaScript. Para IAs que vão ajudar um aluno: leia <a href=\"llms.txt\">llms.txt</a>.</p></noscript>", 1)
    (saida / "index.html").write_text(html, encoding="utf-8")
    (saida / ".nojekyll").write_text("", encoding="utf-8")


def exportar_mestre(sem_identidade: bool = False, destino: str = None) -> Dict[str, Any]:
    """O que o site mostra de quem esta em JORNADA_CONFIG, so o que ja e publico (nome, brasao, codigo de
    heroi e os certificados emitidos): para gerar o site em outro lugar, como o GitHub Actions, sem o e-mail.
    Com sem_identidade (a exportacao de um Herói, para um fork), sai sem o token CERT- dos certificados e sem
    o nome do cadastro: o heroi.json do fork e que traz o nome de herói."""
    al = trabalho.aluno()
    if not al or not al.get("email"):
        raise SystemExit("jornada.site: ninguém cadastrado em JORNADA_CONFIG (o site mostra a Jornada de quem está lá)")
    r = trabalho.resumo(disciplinas.carregar_catalogo(), disciplinas.pasta_da)
    certs = [c for c in r["certificados"] if c["estado"] == "emitido"]
    pub = _publico(al)
    if sem_identidade:
        certs = [dict(c, token=None) for c in certs]
        pub = dict(pub, nome="")
    dados = {"aluno": pub, "certificados": certs, "resiliencia": r.get("resiliencia") or 0, "pergaminho": r["pergaminho"]}
    # preserva o curriculo que o dono ja pos no mestre.json do destino: a reexportacao nao o apaga (e nunca o inventa)
    if not sem_identidade and destino:
        p = Path(destino)
        if p.exists():
            try:
                antigo = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                antigo = {}
            if isinstance(antigo, dict) and antigo.get("curriculo"):
                dados["curriculo"] = antigo["curriculo"]
    return dados


def gerar(saida: Path, fontes: Path, mestre: Dict[str, Any] = None, heroi: Dict[str, Any] = None) -> Dict[str, int]:
    """Escreve o site em saida, a partir dos clones em fontes e do cadastro em JORNADA_CONFIG, ou do
    arquivo publico do Mestre (exportar_mestre), sem e-mail nenhum. Com heroi, e a pagina de um Herói (fork):
    a identidade dele por cima, o progresso vindo do mesmo mestre.json."""
    if mestre is None:
        return _gerar(Path(saida), Path(fontes), None, heroi)
    antes = os.environ.get("JORNADA_CONFIG")
    with tempfile.TemporaryDirectory(prefix="jornada-site-") as cfg:
        os.environ["JORNADA_CONFIG"] = cfg
        try:
            trabalho.cadastrar((heroi or {}).get("nome") or mestre["aluno"].get("nome") or "Herói da Liga", FICTICIO)
            return _gerar(Path(saida), Path(fontes), mestre, heroi)
        finally:
            os.environ.pop("JORNADA_CONFIG", None)
            if antes is not None:
                os.environ["JORNADA_CONFIG"] = antes


def _gerar(saida: Path, fontes: Path, mestre: Dict[str, Any] = None, heroi: Dict[str, Any] = None) -> Dict[str, int]:
    os.environ["JORNADA_HOME"] = str(Path(fontes).resolve())
    cat = disciplinas.carregar_catalogo()
    al = trabalho.aluno()
    if not al or not al.get("email"):
        raise SystemExit("jornada.site: ninguém cadastrado em JORNADA_CONFIG (o site mostra a Jornada de quem está lá)")
    publico = dict(mestre["aluno"]) if mestre else _publico(al)
    if heroi:
        publico["nome"] = heroi["nome"]   # a pagina do fork mostra o nome de herói, nunca o do cadastro do Mestre
    if saida.exists():
        shutil.rmtree(saida)
    saida.mkdir(parents=True)
    _pagina(saida, heroi)
    (saida / "llms.txt").write_text(llms.texto(cat), encoding="utf-8")
    if not heroi:
        # o mapa do site e o robots.txt, para as buscas (e as IAs que buscam nelas) acharem a pagina e o resumo; a pagina de um
        # Heroi (fork) mora noutro endereco e nao leva, para nao apontar as buscas para o endereco errado
        (saida / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: " + llms.SITE + "sitemap.xml\n", encoding="utf-8")
        (saida / "sitemap.xml").write_text(_sitemap(), encoding="utf-8")
    dados = saida / "dados"
    # o capitulo 5 e A Linhagem ficam SEMPRE fechados no site publico, ligado o interruptor ou nao, tenha quem gera o titulo que
    # tiver: o site nao sabe quem e o visitante. O dados/linhagem.json nunca e gravado aqui.
    liberada = False
    itens, progresso, conta = [], {}, {"roteiros": 0, "imagens": 0, "arquivos": 0}
    for d in cat["disciplinas"]:
        raiz = disciplinas.pasta_da(d["id"])
        item = dict(d, instalada=raiz.is_dir(), disponivel=bool(d.get("repo")), caminho="~/jornada/" + d["id"], containers=0)
        if d.get("avaliacao"):
            item["tokens"] = trabalho.maximo_por_etapas(trabalho.etapas_que_contam(d["avaliacao"]))
        if item["instalada"]:
            try:
                item["commit"] = _git("log", "-1", "--format=%h %cs", cwd=raiz)
            except (subprocess.CalledProcessError, OSError):
                item["commit"] = None
            inicio = d.get("inicio") or "README.md"
            item["tem_inicio"] = (raiz / inicio).is_file()
            historia = narrativa.para_tela(d, raiz)   # sem as perguntas: no site nada roda
            if historia["etapas"]:
                item["narrativa"] = True
                _escrever(dados / "narrativa" / (d["id"] + ".json"), historia)
            roteiros = []
            pastas = set()
            for rel in _arquivos(raiz):
                partes = rel.split("/")
                pastas.update("/".join(partes[:k]) for k in range(1, len(partes)))
                if rel == narrativa.ARQUIVO:
                    continue   # so sai em dados/narrativa/, sem as perguntas
                if IMAGEM.search(rel):
                    alvo = dados / "arquivo" / d["id"] / rel
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(raiz / rel, alvo)
                    conta["imagens"] += 1
                elif ROTEIRO.search(rel):
                    roteiros.append(rel)
                    conta["roteiros"] += 1
                elif TEXTO.search(rel):
                    conta["arquivos"] += 1
                else:
                    continue
                _escrever(dados / "doc" / d["id"] / (rel + ".json"), disciplinas.ler_doc(d["id"], rel))
            for p in sorted(pastas):
                _escrever(dados / "doc" / d["id"] / (p + ".json"), disciplinas.ler_doc(d["id"], p))
            progresso[d["id"]] = {"ultima": inicio, "visitadas": roteiros, "concluidas": roteiros, "videos": []}
        itens.append(item)
    _escrever(dados / "inicio.json", {"versao": __version__, "pasta": "~/jornada", "trilhas": cat["trilhas"],
                                      "em_breve": cat.get("em_breve", []), "disciplinas": itens, "artigos": cat.get("artigos"),
                                      "progresso": progresso, "aluno": publico, "linhagem": {"liberada": liberada}})
    r = trabalho.resumo(cat, disciplinas.pasta_da)
    if mestre:
        certs = list(mestre.get("certificados") or [])
        if heroi:
            certs = [dict(c, token=None) for c in certs]   # o fork nunca publica o token CERT- do Mestre
        r["certificados"], r["resiliencia"] = certs, mestre.get("resiliencia") or 0
        r["pergaminho"] = mestre.get("pergaminho") or r["pergaminho"]
        if mestre.get("curriculo") and not heroi:
            r["curriculo"] = _curriculo_publico(mestre["curriculo"])   # só as chaves conhecidas, sem e-mail nem telefone
    _escrever(dados / "trabalho.json", _vitrine(r, publico))
    _escrever(dados / "videos.json", videos.carregar())   # os mesmos videos do app: o roteiro e a dica de apoio
    proibidos = [al["email"], str(Path.home()), str(caminhos.config())]
    if mestre:
        proibidos.append(trabalho.codigo_heroi(al["email"]))   # o codigo do cadastro de mentira
    _conferir(saida, proibidos)
    return conta


def _sitemap() -> str:
    hoje = dt.date.today().isoformat()
    urls = "".join(f"  <url><loc>{u}</loc><lastmod>{hoje}</lastmod></url>\n" for u in (llms.SITE, llms.SITE + "llms.txt"))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + urls + "</urlset>\n")


def _conferir(saida: Path, proibidos: List[str]) -> None:
    """Nada da maquina nem o e-mail do aluno no site: para antes de publicar."""
    proibidos = [p for p in proibidos if p and len(p) > 3]
    for f in list((saida / "dados").glob("*.json")) + [saida / "llms.txt"]:
        if not f.exists():
            continue
        texto = f.read_text(encoding="utf-8")
        for p in proibidos:
            if p in texto:
                raise SystemExit("jornada.site: %s tem um dado que não pode ir para a internet; o site não foi gerado" % f.name)


def main(argv: List[str] = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m jornada.site", description="Gera o site da Jornada (a vitrine, só de leitura).")
    ap.add_argument("--saida", help="a pasta do site (é apagada e escrita de novo)")
    ap.add_argument("--fontes", help="onde ficam os clones das disciplinas")
    ap.add_argument("--sem-baixar", action="store_true", help="usa os clones que já estão em --fontes")
    ap.add_argument("--mestre", help="gera a partir deste arquivo público (feito com --exportar-mestre), sem JORNADA_CONFIG")
    ap.add_argument("--heroi", nargs="?", const=True, default=None,
                    help="com ARQUIVO, gera a página de um Herói (o heroi.json por cima do mestre.json); junto de "
                         "--exportar-mestre, exporta sem o token CERT- nem o nome do cadastro")
    ap.add_argument("--exportar-mestre", metavar="ARQUIVO", help="escreve o arquivo público de quem está em JORNADA_CONFIG e sai")
    a = ap.parse_args(argv)
    if a.exportar_mestre:
        dados_m = exportar_mestre(sem_identidade=bool(a.heroi), destino=a.exportar_mestre)
        Path(a.exportar_mestre).write_text(json.dumps(dados_m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("arquivo público em %s (sem e-mail%s)" % (a.exportar_mestre, ", sem token e sem nome" if a.heroi else ""))
        return 0
    if not a.saida or not a.fontes:
        ap.error("--saida e --fontes são obrigatórios para gerar o site")
    mestre = json.loads(Path(a.mestre).read_text(encoding="utf-8")) if a.mestre else None
    heroi = carregar_heroi(Path(a.heroi), disciplinas.carregar_catalogo()) if (a.heroi and a.heroi is not True) else None
    if not a.sem_baixar:
        baixar(disciplinas.carregar_catalogo(), Path(a.fontes))
    conta = gerar(Path(a.saida), Path(a.fontes), mestre, heroi)
    print("site gerado em %s: %d roteiros, %d imagens, %d arquivos" % (a.saida, conta["roteiros"], conta["imagens"], conta["arquivos"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
