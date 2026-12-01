# Jornada

As disciplinas da Liga Sudoers num lugar só. Você instala uma vez, escolhe a
disciplina e estuda numa única tela: o roteiro, os vídeos e o terminal.

Tudo roda na sua máquina. Cada disciplina continua sendo um repositório git
comum, que você pode abrir no seu editor.

## Instalar

Precisa de `git` e `python3`. Para subir os laboratórios, também de Docker e
`make` (a Jornada confere e diz o que falta).

No Windows, use o terminal do **Ubuntu (WSL2)**, nunca o PowerShell.

```bash
git clone https://github.com/sudoers-ai/jornada_app.git ~/.local/share/jornada
bash ~/.local/share/jornada/install.sh
```

## Usar

```bash
jornada
```

O navegador abre sozinho. Se não abrir, copie o endereço que aparece no
terminal, inteiro. Deixe o terminal aberto enquanto estuda; `Ctrl+C` encerra
a Jornada e os terminais dela (os containers continuam como estão).

| Na tela | O que faz |
|---|---|
| **Instalar** | baixa a disciplina para `~/jornada` |
| **▶ links de vídeo** | tocam ao lado do roteiro |
| **Comandos** | os alvos do `Makefile` da disciplina, com um clique |
| **no terminal / no psql** | cola o bloco de código; você confere e aperta Enter |
| **Marcar como concluída** | guarda o seu progresso em `~/.jornada` |

Também dá para usar sem navegador:

```bash
jornada lista
jornada instalar jornada_dados_sql
jornada atualizar
jornada doutor
```

## Para quem mantém as disciplinas

Não é preciso mudar nada nos repositórios. A Jornada lê o que já existe:

| No repositório | Vira |
|---|---|
| `README.md` e os `.md` ligados a ele | o roteiro |
| link do YouTube em qualquer `.md` | vídeo ao lado do roteiro |
| `alvo: ## descrição` no `Makefile` | botão em Comandos |
| `$(e)`, `$(t)`… (minúsculas) na receita | campo para preencher |
| descrição que diz que **apaga** algo | pedido de confirmação |
| bloco `bash` / `sql` | botão "no terminal" / "no psql" |

Para incluir uma disciplina, acrescente um item em
[`catalogo.json`](./catalogo.json). `"repo": null` mostra "Em breve".

### Segurança

O servidor executa comandos na máquina do aluno, por isso: só escuta em
`127.0.0.1`, exige o token de `~/.jornada/token`, confere `Host` e `Origin`, e
a página escolhe um comando da lista, sem enviar o texto dele. O Markdown
passa pelo DOMPurify antes de ir para a tela.

### Testes

```bash
python3 -m unittest discover -s tests
```

Bibliotecas incluídas em `jornada/web/vendor`, com as suas licenças: marked,
DOMPurify e xterm.js. O servidor usa só a biblioteca padrão do Python.
