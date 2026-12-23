"""Prova um curso do catálogo como o aluno o recebe: clona, instala pelo README, sobe e confere que reprova sem trabalho.

    python3 tests/curso_aluno.py lista [curso ...]    a matriz do workflow cursos.yml, em JSON (sem curso: todos)
    python3 tests/curso_aluno.py provar <curso>       a prova; precisa do Docker (e de CI=true) e baixa as imagens do curso

Roda no GitHub (.github/workflows/cursos.yml), a pedido. Não aprova etapa nenhuma: só o aluno, com o trabalho dele,
aprova. Cada item sai «ok», «falhou» ou «não provado», e só «falhou» derruba a prova. O que não deu para saber
(um site que barra robô, um chamado que pede a trilha antes de abrir) sai «não provado», nunca «ok».
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote

RAIZ = Path(__file__).resolve().parent.parent
OK, FALHOU, NAO_PROVADO = "ok", "falhou", "não provado"
CHAMADOS = [n + str(k) for n in "jps" for k in (1, 2, 3)]
PREPARA = ("verificar", "preflight", "instalar", "gabarito", "subir", "tudo")
SOBE = ("subir", "tudo")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
CERCA = re.compile(r"^\s*(```|~~~)\s*([\w-]*)")


def disciplinas():
    return {d["id"]: d for d in json.loads((RAIZ / "catalogo.json").read_text(encoding="utf-8"))["disciplinas"] if d.get("repo")}


def lista(pedidos):
    """Os cursos da matriz, só com ids que estão no catálogo."""
    todos = disciplinas()
    ids = [x for p in pedidos for x in re.split(r"[\s,]+", p) if x]
    fora = [i for i in ids if i not in todos]
    if fora:
        raise SystemExit("fora do catálogo: " + ", ".join(fora))
    return ids or list(todos)


# ------------------------------------------------------------------ o README
def comandos(texto):
    """Os comandos dos blocos bash, e os de lista numerada que começam com um make entre crases."""
    saida, dentro = [], None
    for linha in texto.splitlines():
        m = CERCA.match(linha)
        if m:
            dentro = None if dentro is not None else m.group(2).lower()
            continue
        if dentro is None:
            m = re.match(r"^\s*\d+\.\s+\**`(make [\w-]+)`", linha)
            saida += [m.group(1)] if m else []
        elif dentro in ("bash", "sh", "shell", "console"):
            limpa = re.sub(r"(^|\s)#.*$", "", linha).strip()
            saida += [limpa] if limpa else []
    return saida


def instalacao(textos, repo):
    """(clone, passos): o git clone escrito no texto (ou None) e os make até subir, na ordem do README."""
    todos = [c for t in textos for c in comandos(t)]
    onde = [i for i, c in enumerate(todos) if "git clone" in c and re.search(r"/%s(\.git)?(\s|$)" % re.escape(repo), c)]
    clone, passos = None, []
    if onde:
        clone, todos = todos[onde[0]].split("&&")[0].strip(), todos[onde[0] + 1:]
    for cmd in todos:
        if passos and cmd.startswith("make conferir"):  # começou a trilha: instalar acabou
            break
        for parte in cmd.split("&&"):
            m = re.match(r"\s*make\s+([\w-]+)\s*$", parte)
            if m and m.group(1) in PREPARA and m.group(0).strip() not in passos:
                passos.append(m.group(0).strip())
                if m.group(1) in SOBE:
                    return clone, passos
    return clone, passos


# ------------------------------------------------------------------ os links
def links(pasta, inicio=("README.md",)):
    """(arquivos que faltam, endereços da internet) das páginas que o aluno alcança a partir do README e dos roteiros.

    Só as alcançáveis: um curso pode trazer a documentação de um programa de terceiros, que não é dele consertar.
    """
    fila, vistas, faltam, fora = [n for n in inicio if (pasta / n).is_file()], set(), [], set()
    while fila:
        nome = fila.pop(0)
        if nome in vistas:
            continue
        vistas.add(nome)
        md, dentro, texto = pasta / nome, False, []
        for linha in md.read_text(encoding="utf-8", errors="replace").splitlines():
            if CERCA.match(linha):
                dentro = not dentro
            elif not dentro:
                texto.append(re.sub(r"`[^`]*`", "", linha))
        for alvo in re.findall(r"\]\(\s*<?([^)\s>]+)", "\n".join(texto)):
            if re.match(r"https?://", alvo):
                if not re.match(r"https?://(localhost|127\.|[\w.-]*exemplo|example|[^/]*[<{$])", alvo):
                    fora.add(alvo.split("#")[0])
            elif not re.match(r"[a-z]+:|#", alvo):
                caminho = unquote(alvo.split("#")[0].split("?")[0])
                destino = (pasta if caminho.startswith("/") else md.parent) / caminho.lstrip("/")
                if not destino.exists():
                    faltam.append("%s: %s" % (nome, alvo))
                elif destino.suffix == ".md" and pasta.resolve() in destino.resolve().parents:
                    fila.append(str(destino.resolve().relative_to(pasta.resolve())))
    return faltam, sorted(fora)


def abre(url):
    """O link abre? Sumiu (404, 410) é falha; barrado, fora do ar ou lento não prova nada."""
    try:
        pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (links do curso)"})
        with urllib.request.urlopen(pedido, timeout=20):
            return OK
    except urllib.error.HTTPError as e:
        return FALHOU if e.code in (404, 410) else NAO_PROVADO
    except Exception:  # noqa: BLE001 - rede, DNS, certificado: não é o link que está errado
        return NAO_PROVADO


# ------------------------------------------------------------------- a prova
class Prova:
    def __init__(self, d, trabalho, usar_docker=True, abre_link=abre):
        self.d, self.repo = d, d["repo"].rstrip("/").split("/")[-1].replace(".git", "")
        self.casa, self.docker, self.abre_link = Path(trabalho), usar_docker and d.get("docker", True) is not False, abre_link
        self.pasta = self.casa / self.repo
        self.itens = []

    def anota(self, item, situacao, detalhe=""):
        self.itens.append((item, situacao, detalhe))
        print("[%s] %s%s" % (situacao, item, ": " + detalhe if detalhe else ""), flush=True)
        return situacao == OK

    def rodar(self, comando, pasta=None, tempo=900):
        """(código, texto) num HOME só da prova."""
        try:
            p = subprocess.run(["bash", "-c", comando], cwd=str(pasta or self.pasta), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=tempo, env=dict(os.environ, HOME=str(self.casa), GIT_TERMINAL_PROMPT="0"))
        except subprocess.TimeoutExpired as e:
            return 124, (e.stdout or b"").decode("utf-8", "replace")
        return p.returncode, ANSI.sub("", p.stdout.decode("utf-8", "replace"))

    def clonar(self):
        cod, saida = self.rodar("git clone --depth 1 %s %s" % (self.d["repo"], self.repo), self.casa)
        if not self.anota("clone como o app faz", OK if cod == 0 else FALHOU, "" if cod == 0 else ultima(saida)):
            return False
        textos = [(self.pasta / "README.md").read_text(encoding="utf-8")]
        etapas = (self.d.get("avaliacao") or {}).get("etapas") or []
        roteiro = self.pasta / (etapas[0].get("roteiro") or "-") if etapas else None
        if roteiro and roteiro.is_file():
            textos.append(roteiro.read_text(encoding="utf-8"))
        clone, self.passos = instalacao(textos, self.repo)
        if clone is None:
            self.anota("git clone do README", NAO_PROVADO, "o README não ensina o clone: conta com o botão Instalar da Jornada")
        else:
            (self.casa / "pelo_readme").mkdir()
            cod, saida = self.rodar(clone, self.casa / "pelo_readme")
            self.anota("git clone do README", OK if cod == 0 else FALHOU, clone if cod == 0 else ultima(saida))
        return True

    def instalar(self):
        if self.docker and not any(p.split()[1] in SOBE for p in self.passos):
            return self.anota("instala pelo README", FALHOU, "nem o README nem o roteiro da etapa 1 ensinam a subir")
        for p in self.passos:
            cod, saida = self.rodar(p, tempo=3600)
            if cod:
                print(saida[-4000:])
                limite = re.search(r"toomanyrequests|rate limit|no space left on device|i/o timeout", saida)
                return self.anota("instala pelo README", NAO_PROVADO if limite else FALHOU, "%s: %s" % (p, limite.group(0) if limite else ultima(saida)))
        self.anota("instala pelo README", OK, ", ".join(self.passos) or "nada para instalar")
        if self.docker:
            _, saida = self.rodar("docker compose ps -a --format '{{.Name}} {{.Status}}'")
            linhas = [x for x in saida.splitlines() if x.strip()]
            ruins = [x for x in linhas if re.search(r"Exited \((?!0\))|Restarting|Dead|unhealthy", x)]
            no_ar = [x for x in linhas if " Up" in x]
            return self.anota("está no ar", FALHOU if ruins or not no_ar else OK, "; ".join(ruins or no_ar) or "nenhum contêiner no ar")
        return True

    def tem_que_reprovar(self, comando):
        """None se reprovou por falta de trabalho; senão (situação, por quê)."""
        cod, saida = self.rodar(comando)
        if cod == 0:
            return FALHOU, "passou sem trabalho nenhum"
        quebrou = re.search(r"Traceback \(most recent|No rule to make target|command not found|No module named|"
                            r"Cannot connect to the Docker daemon|^\s*uso:", saida, re.M | re.I)
        if cod == 124 or quebrou:
            return NAO_PROVADO, "reprovou, mas a conferência quebrou: " + (quebrou.group(0).strip() if quebrou else "passou do tempo")
        return None

    def sem_trabalho(self):
        etapas = [str(x["e"]) for x in (self.d.get("avaliacao") or {}).get("etapas", [])]
        if not etapas:
            self.anota("reprova sem trabalho", NAO_PROVADO, "o curso não tem etapas no catálogo")
        for e in etapas:
            r = self.tem_que_reprovar("make conferir e=" + e)
            self.anota("etapa %s reprova sem trabalho" % e, *(r or (OK,)))
        for c in CHAMADOS:
            if not (self.pasta / "cenarios" / c / "chamado.md").is_file():
                continue
            cod, saida = self.rodar("make cenario c=" + c)
            if cod:
                self.anota("chamado %s reprova sem trabalho" % c, NAO_PROVADO, "não abre sem a trilha: " + ultima(saida))
                continue
            r = self.tem_que_reprovar("make conferir c=" + c)
            self.anota("chamado %s reprova sem trabalho" % c, *(r or (OK,)))
            self.rodar("make cenario c=0")

    def conferir_links(self):
        roteiros = [x.get("roteiro") or "" for x in (self.d.get("avaliacao") or {}).get("etapas", [])]
        faltam, fora = links(self.pasta, ["README.md"] + [r for r in roteiros if r])
        self.anota("links entre os arquivos", FALHOU if faltam else OK, "; ".join(faltam))
        with ThreadPoolExecutor(8) as varios:
            situacoes = dict(zip(fora, varios.map(self.abre_link, fora)))
        for s, texto in ((FALHOU, "não existem mais"), (NAO_PROVADO, "não responderam a um robô")):
            achados = [u for u in fora if situacoes[u] == s]
            if achados:
                self.anota("links da internet", s, "%s: %s" % (texto, " ".join(achados)))
        self.anota("links da internet que abrem", OK if fora and OK in situacoes.values() else NAO_PROVADO,
                   "%d de %d" % (list(situacoes.values()).count(OK), len(fora)))

    def tudo(self):
        if self.clonar():
            self.conferir_links()
            if self.instalar():
                self.sem_trabalho()
            else:
                self.anota("reprova sem trabalho", NAO_PROVADO, "o curso não subiu")
        return not any(s == FALHOU for _, s, _ in self.itens)

    def tabela(self):
        linhas = ["### " + self.d["id"], "", "| item | situação | detalhe |", "|---|---|---|"]
        return "\n".join(linhas + ["| %s | %s | %s |" % (i, s, d.replace("|", "/")[:600]) for i, s, d in self.itens]) + "\n"


def ultima(texto):
    linhas = [x.strip() for x in texto.splitlines() if x.strip() and not re.match(r"make(\[\d+\])?: ", x)]
    return linhas[-1][:200] if linhas else ""


def main(argv):
    if argv[:1] == ["lista"]:
        print(json.dumps(lista(argv[1:])))
        return 0
    if argv[:1] != ["provar"] or len(argv) != 2 or argv[1] not in disciplinas():
        print(__doc__)
        return 2
    p = Prova(disciplinas()[argv[1]], tempfile.mkdtemp(prefix="curso_aluno_"))
    if p.docker and os.environ.get("CI") != "true":  # os contêineres têm nome fixo: aqui pararia os de quem estuda
        print("esta prova sobe e apaga os contêineres do curso: rode numa máquina de teste, com CI=true")
        p.casa.rmdir()
        return 2
    try:
        certo = p.tudo()
    finally:
        if p.docker and p.pasta.is_dir():  # só o que este clone subiu
            p.rodar("docker compose down -v --remove-orphans")
        shutil.rmtree(str(p.casa), ignore_errors=True)
    resumo = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumo:
        with open(resumo, "a", encoding="utf-8") as f:
            f.write(p.tabela())
    return 0 if certo else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
