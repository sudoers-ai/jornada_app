# Jornada

As disciplinas da Liga Sudoers num lugar só. Você instala uma vez, escolhe a
disciplina e estuda numa única tela: o roteiro, os vídeos e o terminal.

Tudo roda na sua máquina. Cada disciplina continua sendo um repositório git
comum, que você pode abrir no seu editor.

## Instalar

Para instalar a Jornada não precisa de Docker: ele entra no primeiro laboratório.

### Linux e Mac

Precisa de `git` e `python3` (3.8 ou mais novo). Os laboratórios usam também o `make`;
a Jornada confere e diz o que falta.

No Ubuntu:

```bash
sudo apt update && sudo apt install -y git python3 make
```

No Mac, `xcode-select --install` traz `git`, `python3` e `make`.

Depois, no Ubuntu ou no Mac:

```bash
git clone https://github.com/sudoers-ai/jornada_app.git ~/.local/share/jornada
bash ~/.local/share/jornada/install.sh
```

Se aparecer «jornada: command not found», o comando está instalado em
`~/.local/bin/jornada`. Rode por esse caminho:

```bash
~/.local/bin/jornada
```

Para usar só `jornada`, feche e abra o terminal; se não funcionar, ponha
`~/.local/bin` no seu `PATH`.

### Windows

A Jornada roda dentro do **Ubuntu (WSL2)**, como os laboratórios, mas você a abre
pelo Windows. No PowerShell:

```powershell
irm https://raw.githubusercontent.com/sudoers-ai/jornada_app/main/install.ps1 -OutFile "$env:TEMP\jornada.ps1"
powershell -ExecutionPolicy Bypass -File "$env:TEMP\jornada.ps1"
```

Se faltar `git`, `python3` ou `make` no Ubuntu, o script instala (ele pode pedir a
senha do seu usuário do Ubuntu).

Se faltar o WSL ou o Ubuntu, o script diz o que fazer e para:

1. Abra o PowerShell **como administrador** e rode:

   ```powershell
   wsl --install -d Ubuntu
   ```

2. Reinicie o computador.
3. Abra o **Ubuntu** pelo menu Iniciar e crie o usuário e a senha que ele pede.
4. Rode de novo os dois comandos acima, no PowerShell.

No fim, feche e abra o PowerShell: o comando `jornada` e o atalho na área de trabalho
estão prontos. Se o script avisar «Falta o Docker no Ubuntu», a Jornada foi instalada assim
mesmo. Para os laboratórios, instale o **Docker Desktop** e ligue
*Settings → Resources → WSL integration*.

## Usar

```bash
jornada
```

O navegador abre sozinho. Se não abrir, copie o endereço que aparece no
terminal, inteiro. Deixe o terminal aberto enquanto estuda; `Ctrl+C` encerra
a Jornada e os terminais dela (os containers continuam no ar, e ela avisa quais).

| Na tela | O que faz |
|---|---|
| **Instalar** | baixa a disciplina para `~/jornada` |
| **▶ links de vídeo** | tocam ao lado do roteiro |
| **Comandos** | os alvos do `Makefile` da disciplina, com um clique |
| **no terminal / no psql** | cola o bloco de código; você confere e aperta Enter |
| **Marcar como concluída** | guarda o seu progresso em `~/.jornada` |

Na tela inicial, as disciplinas estão em **jornadas**: comece pelos Fundamentos e escolha a sua
(Data Engineer, Analytics Engineer, Data Analyst, Data Scientist, Machine Learning ou DBRE). Quem é da Liga
ganha o **badge da jornada** quando conclui o passo a passo de todas as disciplinas dela, confirmado pelo
Cogno. As disciplinas que ainda estão sendo construídas aparecem com 🔒 em breve.

### Uma disciplina por vez

Rode **uma disciplina por vez**. Juntas, elas disputam a memória e podem usar
as mesmas portas. A Jornada não proíbe, mas mostra o que está acontecendo:

* o botão no topo diz o que está no ar e abre a lista de containers, com os
  endereços e o botão **Parar** (parar mantém os seus dados);
* antes de subir a segunda, ela avisa e oferece parar a primeira. Também avisa
  de porta ocupada e de pouca memória livre;
* com duas no ar, uma faixa fica na tela até você parar uma delas;
* se um container cair, ela mostra qual e com que código.

Isso vale também para o que você subir direto no terminal.

Também dá para usar sem navegador:

```bash
jornada lista
jornada instalar jornada_dados_sql
jornada atualizar
jornada agora        # o que está no ar
jornada parar        # para tudo da Jornada (mantém os dados)
jornada doutor
```

## Meu trabalho (Liga Sudoers — Os escolhidos)

Os escolhidos da Liga Sudoers (alunos e mentorandos) clicam em **Entrar na Liga (Os escolhidos)**, na tela inicial, e cadastra o nome
e o e-mail. A partir daí, cada disciplina com entrega ganha a tela **Meu trabalho**:

* o **código de abertura** (`OS-…`), que o Cogno manda no chat, libera um nível
  (Iniciante, Júnior, Pleno, Sênior) e traz o prazo;
* **Conferir** roda `make conferir e=N` e registra a etapa certa, com a data;
* os **chamados** (`c=j1` a `c=s3`) têm relógio, 3 dicas (a 1ª grátis) e valem
  🪙 tokens de conhecimento da Liga, que não são dinheiro e não mudam a nota;
* o que o aluno resolve aparece como **a confirmar**;
* **Entregar** gera a **chave de entrega** (`LIGA2-…`, curta, sem nome nem e-mail),
  que o aluno cola no [chat do Cogno](https://chat.whatsapp.com/H4YLXAEe17L5ZasNJ1jmXf), o grupo da Liga no WhatsApp,
  onde ele também pega os códigos de abertura. O Cogno confere a chave;
* o **crédito** (`CREDITO-…`) que o Cogno devolve confirma os tokens de conhecimento do nível;
  perguntas certas no chat rendem créditos extras, que somam;
* o **crédito da Liga** (`CREDITO-…` com a disciplina 0, só da classe extra) vem de uma tarefa da
  Liga, fora das disciplinas: cola-se no campo Código do Cogno de qualquer disciplina ou na sala
  Missões da página da Liga, e soma no saldo total sem entrar em nenhuma disciplina;
* o **brasão** (emblema e cor, escolhidos no cadastro) e as **insígnias** ficam no
  topo da página da Liga, com o cartão para baixar. O escudo no topo da tela e a
  linha "Seu brasão e suas insígnias", na tela inicial, levam até lá. Clicar numa
  insígnia mostra a tarefa que a conquista:
  * as de **resiliência** acendem depois que o Cogno confirma o nível. A **Humildade**
    (começou do zero) pede o passo a passo inteiro das duas disciplinas do zero, SQL do zero
    e Python do zero;
  * as das **redes da Liga** (YouTube, Medium, LinkedIn, X, Facebook, Instagram e
    TikTok) pedem um comentário com o **# de herói** (`#LIGA` e os 6 caracteres do
    código de herói); o aluno manda o link ao Cogno, que confere e responde com um
    código `BRASAO-…`;
  * na página da Liga, cada **mandamento do Guardião** pede uma insígnia (o 4 pede as
    7 das redes), e todas são obrigatórias para se tornar Mestre dos Dados. O primeiro é
    selado, um segredo: a insígnia 18 aparece fechada, sem tarefa, até o Cogno entregar;
  * as **dos professores** são raras por natureza: chegam quando professores de duas
    disciplinas diferentes, ou mais, indicam o mesmo aluno;
* o **`BRASAO-…`** entrega insígnias, insígnias dos professores, pontos de
  resiliência e a borda do brasão; a mensagem do Cogno vem entre « » e aparece na
  insígnia. Sem ele, a borda muda quando o aluno fecha um nível e cola o crédito;
* o **Pergaminho Sagrado**, na sala A lenda da página da Liga, tem 4 fragmentos. Cada um se revela numa
  missão da Liga, quando o Cogno manda o `BRASAO-…` do fragmento. Os fragmentos não são insígnias e não
  valem tokens de conhecimento;
* a trilha inteira certa e confirmada pelo Cogno vira um **certificado** de conclusão, na
  sala Certificados da página da Liga, com o código de herói do aluno e um **token único**
  (`CERT-…`). Quem quiser conferir cola o token no chat do Cogno.
* o título de **Mestre dos Dados**, que só o Cogno entrega (quando o coordenador confirma as insígnias dos
  8 mandamentos), também vira certificado, com o mesmo token `CERT-…`.
* no [site da Jornada](https://sudoers-ai.github.io/), **Entrar na Liga** gera o **certificado de aluno** (`CERT-…`,
  título Recruta) sem instalar nada: o aluno cola a mensagem no grupo da Liga, e o Cogno responde com o código de
  abertura de Primeiros passos. O nome e o e-mail ficam só no navegador.

Tudo fica em `~/.jornada/trabalho.json`. Só conta o que passa pela tela: um
`make conferir` digitado num terminal comum não é registrado. Quem não se
cadastra não vê nada disso.

Para testar sem o Cogno, `tests/cogno_teste.py` gera os códigos e lê a chave:

```bash
python3 tests/cogno_teste.py abertura --email ana@email.com --disciplina jornada_dados_modelagem_ds --nivel iniciante --prazo 2027-05-24
python3 tests/cogno_teste.py abertura --turma --disciplina jornada_dados_modelagem_ds --nivel junior --prazo 2027-06-07
python3 tests/cogno_teste.py credito --email ana@email.com --disciplina jornada_dados_modelagem_ds --nivel junior --classe pergunta --valor 20
python3 tests/cogno_teste.py credito --email ana@email.com --nivel iniciante --classe extra --valor 15   # da Liga: sem disciplina
python3 tests/cogno_teste.py brasao --email ana@email.com --tipo regra --valor 11 --frase "Comentário certeiro, Guardiã!"
python3 tests/cogno_teste.py ler LIGA2-...
python3 tests/cogno_teste.py certificado CERT-... --disciplina jornada_dados_modelagem_ds
```

### O combinado com os repositórios

| Peça | O que é |
|---|---|
| `avaliacao` no `catalogo.json` | as etapas que contam, com título e roteiro |
| `make conferir e=3` e `make conferir c=j1` | sai sem erro quando está certo; a última linha diz, em português, o que falta |
| `make cenario c=j1` e `make cenario c=0` | abre o chamado (o relógio começa) e desfaz |
| `cenarios/j1/chamado.md` | o pedido, com `# Título` e `**De:** quem pediu` |
| `cenarios/j1/dica1.md` a `dica3.md` | as dicas: onde olhar, o que está errado, como resolver |
| `make dica c=j1` | para quem usa sem o app; no app, a dica sai pela tela do chamado, com o preço antes |

## Ajude a evoluir

A Jornada e as disciplinas são abertas. Na Jornada, **Ajude-nos a evoluir** (no rodapé e no
fim da tela inicial) mostra os jeitos de ajudar: apontar um erro, testar no seu sistema,
corrigir, criar um chamado, propor ou construir uma disciplina. O padrão de uma disciplina está
no [`CLAUDE.md`](./CLAUDE.md), em "Como criar o repositório de uma disciplina". Tudo entra por
pull request.

## Para quem mantém as disciplinas

Não é preciso mudar nada nos repositórios. A Jornada lê o que já existe:

| No repositório | Vira |
|---|---|
| `README.md` e os `.md` ligados a ele | o roteiro |
| link do YouTube em qualquer `.md` | vídeo ao lado do roteiro |
| `alvo: ## descrição` no `Makefile` | botão em Comandos |
| `$(e)`, `$(t)`… (minúsculas) na receita | campo para preencher |
| descrição que diz que **apaga** algo | pedido de confirmação |
| receita com `docker compose up` (ou script em `scripts/` que faça isso) | aviso antes de subir a segunda disciplina |
| `make conferir` que sai com erro | resultado com pendências (**!**), não falha |
| `<!-- rodar: oltp -->` antes do bloco | botão que cola no lugar certo: o alvo com esse nome, `psql-oltp`, ou o nó (`replica1` abre `make psql n=replica1`; `bash-replica1`, `make bash n=replica1`) |
| bloco `bash` / `sql` | botão "no terminal" / "no psql" |
| `narrativa.json` na raiz (opcional) | a história no alto do roteiro da etapa e, depois do Conferir, as perguntas |

O `narrativa.json` liga cada etapa que conta (as de `avaliacao`, no `catalogo.json`) a uma história:

```json
{"disciplina": "jornada_dados_exemplo", "titulo": "Nome da história",
 "etapas": {"1": {"titulo": "Capítulo", "historia": "Um parágrafo.\n\nOutro parágrafo.",
                  "perguntas": [{"id": "EX-E1-Q1", "texto": "A pergunta?", "alternativas": ["uma", "outra"]},
                                {"id": "EX-E1-Q2", "texto": "Quantos? (um número)"}],
                  "materiais": [{"tipo": "short", "url": "https://…", "titulo": "O vídeo"}],
                  "variacoes": {"leitura": "…", "conceito": "…", "sequencia": "…", "avancado": "…"}}}}
```

Cada pergunta tem um `id` no formato curso-etapa-número, o mesmo do gabarito do Cogno: é obrigatório, não se
repete no arquivo e não muda depois de publicado, porque o aluno responde citando o id. A história é texto simples; as alternativas vão sem a letra (a tela põe a), b), c)); o `tipo` é `video`,
`short` ou `medium`. O repositório é público, então o arquivo **nunca tem resposta**: quem confere é o
Cogno, e a Jornada ignora o arquivo inteiro se achar uma chave como `resposta`, `gabarito`, `correta` ou
`aceitas`, ou se ele estiver fora do formato. Essa barreira olha só os nomes das chaves: uma resposta
escrita dentro do texto (como «(correta)» numa alternativa) passa, e quem impede é a revisão de quem
escreve e de quem publica. No site, a história aparece e as perguntas não vão.
As perguntas abrem quando a etapa está feita no Meu trabalho (a mesma conta dos tokens); sem cadastro,
quando o Conferir da tela passa. Um `make conferir` digitado no terminal não é registrado pelo app.

As `variacoes` são pedaços da história conforme a dificuldade do aluno; só essas quatro chaves, todas
opcionais. Na etapa feita, a Jornada pergunta «Como foi esta etapa para você?»: `leitura` (travei para entender
o que estava pedido), `conceito` (travei na ideia), `sequencia` (errei a ordem ou um detalhe) e `avancado`
(fiz rápido). Ela mostra o pedaço, guarda a escolha na máquina do aluno (`estado.json`) e junta os pedaços
em **Meu trabalho**, em «A sua história». No site nada disso aparece.

Se uma mudança exige cuidado de quem já usa, ponha no `README.md` uma seção cujo
título tenha **"Já usava"**, **"Leia antes"** ou **"Já atualizei"**: ao atualizar, a
Jornada mostra essa seção e só continua depois que o aluno marca que leu.

Para incluir uma disciplina, acrescente um item em
[`catalogo.json`](./catalogo.json). `"repo": null` mostra "Em breve".

Os artigos do Medium da tela inicial ("Para ler") também ficam no
`catalogo.json`, em `artigos`: cada grupo tem os seus links, e cada link, em
`disciplinas`, os ids das disciplinas que o citam no roteiro.

### Segurança

O servidor executa comandos na máquina do aluno, por isso: só escuta em
`127.0.0.1`, exige o token de `~/.jornada/token` (novo a cada início), confere
`Host` e `Origin`, e a página escolhe um comando da lista, sem enviar o texto
dele. O navegador abre com um convite de uso único, e não com o token. No WSL, o
endereço é `jornada.localhost`, para o cookie não ir a outros serviços em
`localhost`. O Markdown
passa pelo DOMPurify antes de ir para a tela.

### Testes

```bash
python3 -m unittest discover -s tests
```

O GitHub Actions roda os testes em Linux, Mac e Windows (WSL), e também
`tests/navegador.py`, que faz o caminho do aluno num Chrome. Quando o
`catalogo.json` muda, ele também confere, no Windows e sem Docker, um curso de
cada família (veja o [CLAUDE.md](./CLAUDE.md)).

Bibliotecas incluídas em `jornada/web/vendor`, com as suas licenças: marked,
DOMPurify e xterm.js. O servidor usa só a biblioteca padrão do Python.
