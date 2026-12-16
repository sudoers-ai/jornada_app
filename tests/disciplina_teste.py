"""Uma disciplina de mentira, que segue o combinado dos repositórios com a tela Meu trabalho.

Tem 3 etapas e os 9 chamados (j1 a s3), cada um com 3 dicas. A conferência é
um arquivo: a etapa 2 está certa quando feito/2 existe; o chamado j1, quando
solucao/j1 existe. Não precisa de Docker.
"""
import json
from pathlib import Path

ID = "liga_teste"
ETAPAS = [("1", "Conhecer o banco"), ("2", "A primeira consulta"), ("3", "A tabela de treino")]
QUEM = {"j": "Marta, do antifraude", "p": "Rui, da logística", "s": "Bia, a diretora de dados"}
PEDIDO = {
    "j1": "Tem cliente aparecendo duas vezes no relatório", "j2": "Quantos clientes compraram 3 vezes no dia 1º?",
    "j3": "O gráfico de peso por dia tem buracos", "p1": "O modelo erra em produção",
    "p2": "Cliente comprando rápido demais", "p3": "A previsão erra toda segunda",
    "s1": "A fraude nova some da conta", "s2": "A tabela demora horas para atualizar", "s3": "Ninguém percebeu o dado errado",
}

MAKEFILE = """\
.PHONY: conferir cenario dica ajuda
ajuda:       ## mostra os comandos
\t@grep -E '^[a-z]+:.*##' Makefile
# ---------------------------------------------------------------- trilha
conferir:    ## fiz certo? uma etapa (make conferir e=1) ou um chamado (make conferir c=j1)
\t@if [ -n "$(c)" ]; then \\
\t  if [ -f "solucao/$(c)" ]; then echo "Chamado $(c) resolvido."; \\
\t  else echo "Ainda não: falta o arquivo solucao/$(c)."; exit 1; fi; \\
\telif [ -n "$(e)" ]; then \\
\t  if [ -f "feito/$(e)" ]; then echo "Etapa $(e) certa."; \\
\t  else echo "Falta a etapa $(e): o arquivo feito/$(e) não existe."; exit 1; fi; \\
\telse echo "uso: make conferir e=1"; exit 1; fi
# ---------------------------------------------------------------- chamados
cenario:     ## abre um chamado (make cenario c=j1) ou desfaz (make cenario c=0)
\t@test -n "$(c)" || (echo "uso: make cenario c=j1" && exit 1)
\t@printf '{"aberto": "%s"}\\n' "$(c)" > .cenarios.json
\t@echo "Chamado $(c) aberto."
dica:        ## mostra a próxima dica de um chamado (make dica c=j1)
\t@cat cenarios/$(c)/dica1.md
"""

PEDIDOS = """id,cliente,uf,valor,dia
1,Ana,SP,120.50,2026-12-01
2,Bruno,MG,89.90,2026-12-01
3,Ana,SP,45.00,2026-12-01
4,Carla,RJ,310.00,2026-12-01
5,Ana,SP,15.90,2026-12-01
6,Davi,SP,72.30,2026-12-02
7,Bruno,MG,150.00,2026-12-02
8,Elisa,RJ,64.00,2026-12-02
9,Davi,SP,72.30,2026-12-02
10,Fabio,MG,230.10,2026-12-03
11,Carla,RJ,99.00,2026-12-03
12,Gil,SP,18.00,2026-12-03
"""

LEIAME = """# Liga de treino

> A Liga Sudoers recebe você no time de dados. Antes das disciplinas de verdade, um treino curto:
> três etapas e alguns chamados, para aprender o caminho **sem Docker e sem pressa**.

Os dados ficam em ~~~dados/pedidos.csv~~~: os pedidos de três dias da loja. Cada etapa pede uma coisa,
você faz no terminal da bancada e clica em **Conferir**.

| Etapa | O que você treina |
|---|---|
| 1 · Conhecer o banco | olhar os dados antes de tudo |
| 2 · A primeira consulta | contar o que interessa |
| 3 · A tabela de treino | montar uma tabela nova a partir dos dados |

Nesta disciplina de treino, o **Conferir** só vê se o arquivo da resposta existe. Nas disciplinas de verdade,
ele confere item por item e diz exatamente o que falta.

## ➡️ Comece em [trilha/1/README.md](./trilha/1/README.md)
"""

ROTEIRO = {
    "1": """# Etapa 1 · Conhecer o banco

> **Marta, do antifraude:** "Bem-vindo à Liga! Antes de qualquer análise, a regra aqui é uma só: **olhe os dados primeiro.**"

## O que você vai fazer

- ver onde estão os dados;
- olhar as primeiras linhas;
- contar quantos pedidos existem e guardar a resposta.

## Passo a passo

**1.** Veja o que tem na pasta de dados. Clique em **no terminal** e aperte Enter:

~~~bash
ls dados
~~~

**2.** Olhe as primeiras linhas do arquivo de pedidos:

~~~bash
head -5 dados/pedidos.csv
~~~

A primeira linha é o cabeçalho: ~~~id,cliente,uf,valor,dia~~~. Cada linha depois dela é um pedido.

**3.** Conte as linhas e guarde a resposta em ~~~feito/1~~~ (a conta tira o cabeçalho):

~~~bash
mkdir -p feito && echo $(( $(wc -l < dados/pedidos.csv) - 1 )) | tee feito/1
~~~

O terminal deve mostrar **12**.

## Fiz certo?

Em **Meu trabalho**, clique em **Conferir** na etapa 1. Ou rode:

~~~bash
make conferir e=1
~~~

Certo, você vê ~~~Etapa 1 certa.~~~ e as moedas entram na hora. Errado, a última linha diz o que falta.

## O que você treinou

- **Olhar antes de mexer:** ~~~ls~~~ e ~~~head~~~ mostram o terreno.
- **Guardar a resposta num arquivo:** é assim que o Conferir enxerga o seu trabalho.

Próxima: **Etapa 2 · A primeira consulta**.
""",
    "2": """# Etapa 2 · A primeira consulta

> **Marta:** "A diretoria quer saber: quantos pedidos vieram de **São Paulo**?"

## Passo a passo

**1.** Filtre só as linhas de SP. A coluna ~~~uf~~~ é a terceira:

~~~bash
grep ",SP," dados/pedidos.csv
~~~

**2.** Agora só conte, e guarde em ~~~feito/2~~~:

~~~bash
mkdir -p feito && grep -c ",SP," dados/pedidos.csv | tee feito/2
~~~

O terminal deve mostrar **6**.

> Em SQL, a mesma pergunta seria ~~~SELECT count(*) FROM pedidos WHERE uf = 'SP';~~~. Você vai fazer muito disso nas disciplinas.

## Fiz certo?

~~~bash
make conferir e=2
~~~

Próxima: **Etapa 3 · A tabela de treino**.
""",
    "3": """# Etapa 3 · A tabela de treino

> **Bia, a diretora de dados:** "Preciso da lista de clientes, sem repetir ninguém, para a campanha de Natal."

## Passo a passo

**1.** Pegue só a coluna ~~~cliente~~~ (a segunda), sem o cabeçalho:

~~~bash
tail -n +2 dados/pedidos.csv | cut -d, -f2
~~~

Repare: a Ana aparece três vezes.

**2.** Tire as repetições e guarde a tabela nova em ~~~feito/3~~~:

~~~bash
mkdir -p feito && tail -n +2 dados/pedidos.csv | cut -d, -f2 | sort -u | tee feito/3
~~~

Devem sair **7 clientes**, de Ana a Gil.

## Fiz certo?

~~~bash
make conferir e=3
~~~

Terminou as três? O passo a passo está feito. Volte em **Meu trabalho**: com o código do Cogno do nível júnior,
os **chamados** abrem. Neles ninguém diz o passo a passo, só o problema.
""",
}

INVESTIGA = "Os dados estão em ~~~dados/pedidos.csv~~~. Quando achar a resposta, guarde em ~~~solucao/{c}~~~ e clique em **Conferir**."
DICAS = (
    "Olhe primeiro o arquivo inteiro: ~~~cat dados/pedidos.csv~~~. O problema costuma estar à vista.",
    "Compare as linhas parecidas. ~~~sort~~~ e ~~~uniq -d~~~ mostram o que se repete.",
    "{solucao}",
)
SOLUCAO = {
    "j1": "O pedido repetido é o do Davi. Para achar e guardar: ~~~mkdir -p solucao && cut -d, -f2- dados/pedidos.csv | sort | uniq -d | tee solucao/j1~~~",
    "j2": "Só a Ana comprou 3 vezes no dia 1º: ~~~mkdir -p solucao && grep 2026-12-01 dados/pedidos.csv | cut -d, -f2 | sort | uniq -c | tee solucao/j2~~~",
}
TREINO = "Nesta disciplina de treino, qualquer resposta guardada resolve: ~~~mkdir -p solucao && echo 'minha resposta' > solucao/{c}~~~"


def _crases(texto):
    """Os textos usam ~~~ no lugar das crases (para caberem nas strings): bloco no começo da linha, código em linha no resto."""
    linhas = []
    for linha in texto.split("\n"):
        if linha.startswith("~~~"):
            linhas.append(chr(96) * 3 + linha[3:])
        else:
            linhas.append(linha.replace("~~~", chr(96)))
    return "\n".join(linhas)


def criar(casa):
    raiz = Path(casa) / ID
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / "README.md").write_text(_crases(LEIAME), encoding="utf-8")
    (raiz / "dados").mkdir(exist_ok=True)
    (raiz / "dados" / "pedidos.csv").write_text(PEDIDOS, encoding="utf-8")
    (raiz / "Makefile").write_text(MAKEFILE, encoding="utf-8")
    for e, titulo in ETAPAS:
        (raiz / "trilha" / e).mkdir(parents=True, exist_ok=True)
        (raiz / "trilha" / e / "README.md").write_text(_crases(ROTEIRO[e]), encoding="utf-8")
    for c, pedido in PEDIDO.items():
        pasta = raiz / "cenarios" / c
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "chamado.md").write_text(
            _crases("# %s\n\n**De:** %s\n\n> %s. Consegue olhar isso hoje?\n\n%s\n" % (pedido, QUEM[c[0]], pedido, INVESTIGA.format(c=c))),
            encoding="utf-8")
        for n, texto in enumerate(DICAS, 1):
            (pasta / ("dica%d.md" % n)).write_text(_crases("**Dica %d.** %s\n" % (n, texto.format(c=c, solucao=SOLUCAO.get(c, TREINO.format(c=c))))), encoding="utf-8")
    return raiz


def catalogo(real, destino):
    """O catálogo de verdade, com a disciplina de mentira no começo."""
    cat = json.loads(Path(real).read_text(encoding="utf-8"))
    cat["disciplinas"].insert(0, {
        "id": ID, "trilha": "fundamentos", "titulo": "Liga de teste", "resumo": "Uma disciplina de mentira para testar o Meu trabalho.",
        "repo": None, "docker": False,
        "avaliacao": {"etapas": [{"e": e, "titulo": t, "roteiro": "trilha/%s/README.md" % e} for e, t in ETAPAS]},
    })
    Path(destino).write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")
    return Path(destino)
