# CLAUDE.md

Guia para quem (pessoa ou modelo) vai mexer na **Jornada** (este repositório, `jornada_app`) ou
criar o repositório de uma disciplina para ela. Responda e escreva em **português do Brasil**.

## O que é

A Jornada é um app local que junta as disciplinas da Liga Sudoers numa tela: o roteiro (o Markdown
do repositório da disciplina), os vídeos, os terminais e os comandos do `Makefile`. Na tela **Meu
trabalho**, quem é da Liga Sudoers (Os escolhidos) confere etapas, resolve chamados, ganha 🪙 moedas
da Liga e gera a chave de entrega que cola no chat do Cogno.

Quem usa: alunos de MBA e mentorandos, a maioria **iniciante** e no **Windows** (WSL2). Por isso:
tudo explicado e desenhado, nada que exija instalar coisa além de `git`, `python3`, Docker e `make`.

## Regras do app

* **Só a biblioteca padrão do Python, 3.8 ou mais novo.** Nada de `pip install`. Sem anotações que
  quebram no 3.8 em tempo de execução (`list[str]` fora de `from __future__ import annotations`, `match`).
* **Front sem build:** JavaScript puro em `jornada/web/app.js`. Bibliotecas de terceiros só em
  `jornada/web/vendor/` (marked, DOMPurify, xterm.js), com licença.
* **Simples.** Não complicar o app. Preferir o que o repositório da disciplina já tem a inventar
  configuração nova.
* **Segurança:** o servidor executa comandos na máquina do aluno. Só escuta em `127.0.0.1`, exige o
  token de `~/.jornada/token` (novo a cada início; o navegador abre com um convite de uso único, `?c=`),
  confere `Host` e `Origin` (no WSL, o endereço é `jornada.localhost`); a página escolhe um comando da
  lista, nunca manda o texto dele; o Markdown passa pelo DOMPurify.
* **Texto para o aluno:** português claro, frases curtas, sem jargão sem explicação.
* **Moedas não são dinheiro e não são nota.** O app não calcula nota, e o Cogno não dá nota: ele confere
  e confirma as moedas. As moedas só entram no saldo pelo Cogno: o app calcula o que o aluno fez
  ("a confirmar"), o Cogno recalcula a partir da chave e devolve um crédito (`CREDITO-…`) com o total
  confirmado do nível. Para o trabalho vale o maior total colado; pergunta e extra somam. O limite de 3
  extras por nível fica no Cogno. O crédito da Liga (disciplina 0) soma no saldo total, em nenhuma disciplina; o nível dele é ignorado e só a classe extra vale.
* **No texto para o aluno, «moedas» chama-se «tokens de conhecimento»** (ou «tokens», em espaço apertado): o rótulo e o ícone ficam numa constante só no `app.js` (`TOKENS`, `TOKENS_CURTO`, `TOKEN_ICONE` — hoje 🪙). Os nomes internos não mudam: campo `moedas`, função `trabalho.moedas()`, classe `moedas`, os códigos `CREDITO-` e a rota `#/moedas` (que `#/tokens` também abre). O guia `#/como` explica de onde vêm e para onde vão em «A economia do conhecimento» (ainda *em implantação*).
* **Os formatos são contrato com o Cogno:** o código de abertura (`OS-…`; e-mail 0 = código da turma),
  o crédito (`CREDITO-…`; a disciplina 0, `LIGA_ID`, é reservada para o crédito de uma tarefa da Liga: o nível é ignorado e só a classe extra vale), a chave de entrega (`LIGA2-…`, curta, só letras e números, com o código de
  herói, o progresso e o brasão), o código de herói (`LIGA-…`; nas redes, `#LIGA…` sem o traço), o token do certificado
  (`CERT-…`: o código de herói, a disciplina e o dia em que a trilha fechou, com 16 bits de conferência; o título de Mestre dos Dados, o `BRASAO-` regra 25, também vira um `CERT-`, com a disciplina reservada `0xFFFFF`; a versão 2 é o certificado de aluno e os títulos, logo abaixo) e o
  `BRASAO-…` (insígnia, pontos de resiliência ou borda, com a frase do Cogno entre « » conferida por 16
  bits; os números das insígnias em `INSIGNIAS` e `_SO_COGNO`, no `trabalho.py`, também são contrato, inclusive os badges das jornadas, de 20 a 24 e o 26 (DBRE), a Base própria, 27, a GitHub, 28 e a Bilíngue, 33 (provisória: ver «Os vídeos do roteiro e a dica de apoio»); o `BRASAO-` tipo regra com valor de 29 a 32 é um fragmento (1 a 4) do Pergaminho Sagrado, em `PERGAMINHO`: acende o mural da sala A lenda, não é insígnia (fica fora da lista e da contagem) e não dá moedas; que insígnia
  cumpre cada mandamento está em `MANDAMENTOS`, no `app.js`). `tests/cogno_teste.py` é uma
  implementação independente do lado do Cogno. Mudou um formato ou a conta das moedas: mude os dois
  lados, os testes, a seção "Meu trabalho" do README, e avise quem cuida do Cogno.
* **A lista de etapas do `catalogo.json` só cresce no fim** enquanto houver turma: a chave confere as
  etapas pela ordem (`conferencia` de 8 bits sobre os ids). Mudar a ordem ou tirar uma etapa invalida
  as chaves já entregues. Para tirar uma etapa da nota **sem** quebrar as chaves, marque-a com
  `"extra": true` no lugar dela (não some, não reordena): ela continua na chave e na `conferencia`, mas
  fica fora da nota, das moedas, da trilha completa e do certificado, e o placar a mostra como «extra,
  opcional». O Cogno também precisa **pular as etapas `extra`** ao refazer as moedas do Iniciante.

### O título do aluno no `BRASAO-`

Um `BRASAO-` do tipo decisão com valor de 16377 a 16382 (`trabalho.VALOR_TITULO` + n) é o título n de `TITULOS` (1 a 6); de 1 a 4
o aluno lê «Aspirante …». Não é insígnia de professor. O nível ao lado do posto (`resumo.nivel_titulo`) é o maior entre a borda do
brasão e o título; a borda não muda. O 16382 (Mestre dos Dados) é guardado, mas o posto e o certificado de Mestre continuam só da
insígnia 25.

### O `CERT-` versão 2: o certificado de aluno e os títulos

O texto é igual ao da versão 1, `CERT-XXXXXX-XXXX-XXXX-XXX`: n tem 67 bits, herói(30) | versão(3) | campo(20) | dia(14),
e a conferência é `_crc('CERT', n, 67)`, de 16 bits. O dia conta a partir de `CERT_EPOCA` (1º/1/2026). Na versão 1 o
campo é a disciplina; na versão 2, título(5) | faixa(3) | reservado(12, sempre 0), com os números de `trabalho.py`:

* `TITULOS`: 0 Recruta, 1 Iniciante, 2 Júnior, 3 Pleno, 4 Sênior, 5 Mestre da jornada, 6 Mestre dos Dados;
* `FAIXAS` (de idade): 0 não informada, 1 até 12 anos, 2 de 13 a 17, 3 de 18 a 24, 4 de 25 a 34, 5 de 35 a 44,
  6 de 45 a 59, 7 60 anos ou mais.

O primeiro, o certificado de aluno (Recruta), sai do cadastro no site da Jornada, calculado no navegador (`app.js`);
só o Cogno sobe o título. `token_aluno(email, titulo, faixa, dia)` gera o token; `ler_certificado` lê as duas
versões (`tipo` `disciplina` ou `titulo`) e recusa, como versão mais nova, título fora da lista, reservado diferente
de 0 e versão de 3 a 7. O `tests/cogno_teste.py` faz o mesmo (`certificado_titulo`). Os vetores, que o app, o
navegador e o Cogno precisam bater:

| e-mail | título | faixa | dia | token |
|---|---|---|---|---|
| ana.souza@email.com | 0 | 4 | 2026-12-17 | `CERT-F5VBE7-8200-02QH-SB0` |
| bruno.lima@email.com | 0 | 2 | 2027-04-12 | `CERT-7GC25T-8100-03MG-Q60` |
| ana.souza@email.com | 3 | 4 | 2027-05-02 | `CERT-F5VBE7-8E00-03SQ-NWM` |
| versão 1: ana.souza@email.com, `jornada_primeiros_passos` | | | 2026-12-17 | `CERT-F5VBE7-67XJ-G2QH-HK8` |

## Mapa do código

| Arquivo | O que faz |
|---|---|
| `jornada/servidor.py` | o servidor HTTP e as rotas `/api/…` |
| `jornada/trabalho.py` | Meu trabalho: cadastro, códigos, moedas, chamados, dicas, missões, chave de entrega |
| `jornada/disciplinas.py` | o catálogo, a instalação (`git clone` em `~/jornada`) e a leitura do `Makefile` |
| `jornada/atualizacao.py` | o Atualizar (botão e `jornada atualizar`), sem perder o que o aluno preencheu (ver abaixo) |
| `jornada/sessoes.py` | os terminais (PTY), com os eventos por SSE |
| `jornada/noar.py` | o que está no ar (containers de cada disciplina) |
| `jornada/site.py` | o site da Jornada: a vitrine estática, só de leitura, para a internet (ver abaixo) |
| `jornada/caminhos.py` | `JORNADA_HOME` (disciplinas), `JORNADA_CONFIG` (estado do aluno), `JORNADA_CATALOGO` |
| `jornada/web/` | a página: `index.html`, `app.js`, `app.css`, `como_funciona.md` (a fonte da página "Como a Jornada funciona", publicada na raiz do site para o Cogno ler) e `mapa_em_breve.json` (os cartões «em breve» do Mapa) |
| `jornada/videos.py`, `videos.json` | os shorts e artigos por etapa e por chamado (ver «Os vídeos do roteiro e a dica de apoio») |
| `jornada/linhagem.json` | a estrutura das 5 Eras de A Linhagem (capítulo 6 do Mapa): títulos fixos, texto vazio, itens `lenda` ou `historia`; só sai para quem pode abrir |
| `catalogo.json` | as disciplinas (cada uma com um campo `jornada` opcional, a vitrine do Mapa da Jornada), as jornadas da tela inicial (`trilhas`), as que vêm em breve (`em_breve`) e os artigos |
| `install.sh`, `install.ps1`, `abrir.py` | instalação no Linux, Mac e Windows (WSL) |
| `tests/disciplina_teste.py` | uma disciplina falsa, com etapas e os 9 chamados, para os testes |

## Rodar e testar

```bash
python3 -m unittest discover -s tests          # os testes de unidade
python3 tests/navegador_trabalho.py            # o caminho do aluno num Chrome (precisa do playwright)

# uma Jornada de teste, sem tocar na sua: disciplinas de ~/git, estado numa pasta temporária
JORNADA_HOME=~/git JORNADA_CONFIG=/tmp/jornada-teste python3 -m jornada --porta 8766
```

Para testar a tela inteira em minutos, sem Docker, use a disciplina `jornada_primeiros_passos`: 5 etapas e os 9 chamados se conferem em segundos.
Para gerar códigos sem o Cogno: `python3 tests/cogno_teste.py abertura --email … --disciplina … --nivel junior --prazo 2027-05-24`.
Numa Jornada de teste apontada para `~/git`, não clique em **Atualizar**: ele atualiza os clones de verdade, como um `git pull`.

O GitHub Actions roda os testes em Linux (Python 3.8 e 3.13), Mac (3.9 e 3.13) e o caminho do aluno em
Linux, Mac e Windows (WSL). Mudanças entram por pull request; o histórico usa merge commits.

O `aluno-windows.yml` prova, no Ubuntu do WSL e **sem Docker**, o que roda na máquina do aluno
(`tests/aluno_windows/aluno.sh`): a instalação pelo `install.ps1`, o clone, `make ajuda`, os cursos sem Docker
(`docker: false` no catálogo) e um curso de cada família de imagens (governança, DS com Python, Spark, DataOps e
Linux do Zero), com o que cada comando diz sem Docker e os scripts em volta de um `docker` de mentira. O
laboratório em si não é provado, e nenhuma solução entra aqui. Curso sem Docker novo no catálogo precisa de um
roteiro no `aluno.sh`, ou a prova reprova. Ele roda a pedido e quando mudam a prova ou o `catalogo.json`; o
passo que liga o Ubuntu é o mesmo do `testes.yml` (`.github/actions/ubuntu-wsl`). O `ref` prova um ramo dos
cursos antes de ser mesclado:

```bash
gh workflow run aluno-windows.yml -f ref=macwin

# a mesma prova no Linux: ALUNO_PATH é uma pasta com atalhos para tudo de /usr/bin, menos o docker
HOME=$(mktemp -d) CI=true ALUNO_PATH="$SEM_DOCKER" bash tests/aluno_windows/aluno.sh
```

## O Atualizar, sem perder o que o aluno preencheu

O botão e o `jornada atualizar` chamam a mesma função, `atualizacao.atualizar`: o resultado e a saída do `git pull --ff-only`, mais isto:

- Arquivo do aluno (mudado, com `git add` ou novo, até em caminho ignorado) que o curso novo também mexe: vai uma cópia conferida para
  `JORNADA_HOME/copias_dos_seus_arquivos/<pasta>_<data>_<hora>/`, e o arquivo **não sai do lugar**. O git avança até um commit de passagem (o curso novo,
  menos nesses caminhos) e nem olha para eles; depois o índice e o HEAD vão para o curso novo. Quem salva no meio salva no arquivo de verdade.
  Sem arquivo assim, não há cópia, commit de passagem nem frase.
- O que é do aluno se decide pelos **bytes**, não só pelo `git diff`: um filtro (nbstripout) ou um `assume-unchanged` faz o git calar sobre o que ele mudou.
- O que era do curso ganha um segundo nome em `.git/jornada-atualizar/` (ou `.jornada-atualizar/` na pasta, se o `.git` mora noutro disco) antes de o git
  trocar. **Nada é apagado nem coberto no lugar**: sai por troca de nome, e só então se confere. Um guardado só é apagado se for igual, byte a byte,
  ao que está na pasta ou ao que o curso traz; na dúvida, vai para a pasta das cópias (`_limpar`, o único lugar que apaga guardados).
- Um arquivo que era do curso mudou com a atualização no meio: não se tenta juntar. Desfaz, fica a versão mais nova, e a frase diz isso.
- Falhou no meio: arquivos, índice e HEAD voltam ao que eram. Morreu no meio: `.git/jornada-atualizar/diario.json` fica, e a próxima execução
  (o `novidades` do botão ou o terminal) desfaz antes de tudo. O que o aluno salvou depois da morte nunca é sobrescrito; se ele fez um commit ou
  trocou de ramo, o que há na pasta fica como está (e o ramo do curso, se parou no commit de passagem, volta à versão velha). Com `fim.json` no lugar do diário, só falta limpar.
- Não atualiza, e nada muda: pasta com commit que o curso novo não tem (do aluno, ou porque o curso reescreveu o histórico), ramo apagado no GitHub,
  ou curso que precisa do lugar de um arquivo do aluno (arquivo onde ele tem pasta, e o contrário; no Mac, nome que só muda maiúsculas).
- Arquivo que o aluno só apagou volta na versão nova, como no `git pull` (o diálogo do botão o lista à parte, em `voltam`); o que ele tirou com
  `git rm` continua fora. O que ele tirou com `git mv` ou `git rm` e no curso novo virou pasta (ou o contrário) não conta como dele: o curso novo chega inteiro.
- Depois de atualizado, nada mais vira falha: arquivo que não dá para ler no fim não muda o código 0, e o que foi para as cópias é sempre dito.
- A página nova pode falar com um servidor aberto desde antes de atualizar o app: ele não manda `voltam`, e o botão dele ainda roda o `git pull`.
- `*.lock` do git só é removido depois de uma morte: numa falha viva, a trava é de outro programa.
- Passo novo no `_aplicar` ou no `_desfazer` ganha um `_etapa("nome")`, e `tests/test_atualizar.py` falha e mata o processo em cada um.
- Limite conhecido, igual ao do `git pull`: arquivo que ainda era igual ao do curso, salvo pela primeira vez enquanto o git troca os arquivos, é coberto
  por ele, se o programa grava outro arquivo e troca o nome (alguns editores). Quem grava no próprio arquivo, como o Jupyter, não perde, e o já
  preenchido não corre esse risco. Por isso o diálogo do botão pede para salvar e fechar os arquivos do curso antes.
- Quem roda `git pull` direto no terminal não passa por aqui.

O `cursos.yml` prova cada curso do `catalogo.json` como o aluno o recebe (`tests/curso_aluno.py`), um job por curso: clona,
instala pelos blocos do README, confere que está no ar, que cada etapa e cada chamado **reprova** sem trabalho e que os links
abrem. Só a pedido, porque baixa muitas imagens. Não aprova etapa nenhuma, e nenhuma solução entra aqui. O que não deu para
saber (chamado que só abre com a trilha feita, registro que não respondeu) sai «não provado», e o job só
passa com tudo «ok». Site que barra robô (403 ou 429 mesmo depois de 5 repetições) sai como «aviso», com a lista, e não derruba. Imagem montada na máquina não conta como baixada. Curso com Docker só roda no GitHub Actions, porque no fim
ele apaga os contêineres e os volumes do curso (`docker compose down -v`):

```bash
gh workflow run cursos.yml                                          # todos
gh workflow run cursos.yml -f cursos=jornada_dados_ml,liga_sudoers  # alguns
```

## Os vídeos do roteiro e a dica de apoio

O `videos.json` (ao lado do `catalogo.json`) é lido pelo app (`GET /api/videos`) e pelo site (`dados/videos.json`, copiado pelo gerador): o mesmo
arquivo, sem build do front. Ele nasce do `videos.yml` de cada curso no ramo `unif/2027.1`, que só guarda ids; os **títulos vêm sempre do
catálogo do canal e do Medium** (os dois TSV dentro do curso), nunca daqui. Id que não está no catálogo é erro, não título inventado.

```bash
python3 -m jornada.videos                  # baixa do GitHub (ramo unif/2027.1) e reescreve videos.json; confira o diff antes do commit
python3 -m jornada.videos --de ~/pasta     # ou lê clones locais em ~/pasta/<curso>/ (use --ramo para só registrar o ramo)
python3 -m jornada.videos --conferir       # não escreve: sai com 1 se o videos.json está velho
```

- O `videos.json` traz todo curso que tem `videos.yml`; o que só tem apoio e aprofundar (sem vídeo de etapa nem de chamado) entra como `{}`.
- Cada **etapa** (a chave é o nome da pasta dela, `trilha/05_proveniencia`) mostra, logo abaixo do título do roteiro, o **short** dela (`curto`: origem
  `shorts` no catálogo) e os artigos do Medium, se houver. Sem short, sem bloco; os vídeos longos continuam só nos links do README.
- A tela do **chamado** (app) ganha «💡 Dica de apoio (grátis)» ao lado das 3 dicas de código: o short do chamado e o artigo. Não é dica: não custa
  tokens e não conta como vista. No site e no obstáculo (vitrine), o mesmo conteúdo abre dentro do chamado, na lista dos níveis.
- O vídeo é um cartão: o YouTube (`youtube-nocookie`) só carrega quando o aluno clica, ali mesmo, sem abrir a bancada e sem contar como vídeo visto.
  A política de segurança da página (`CSP_PAGINA`) já deixava o `frame-src` só para `youtube-nocookie.com` e `youtube.com`; nada além disso.
- A insígnia **🇬🇧 Bilíngue** (ler um artigo em inglês e conversar sobre ele com o Cogno, em inglês; só a insígnia, sem tokens) é **provisória**: o Cogno
  ainda vai fechar. Para trocar, mude `BILINGUE` no `trabalho.py` (id, nome, texto e número, hoje 33) e a arte em `ICONE_INSIGNIA.bilingue` no `app.js`;
  o site pega da mesma linha. Avise o Cogno do número que ficar. Enquanto o desafio não abre, `BILINGUE_ABERTA = False` (no `trabalho.py`, o único interruptor):
  a insígnia aparece «Em breve», o diálogo diz «Em breve: o Cogno avisa quando o desafio começar.» no lugar do pedido de código, e nem o Mestre do site a tem como ganha.
  Mude para `True` quando o Cogno abrir.

## O site da Jornada (a vitrine)

O site na internet é só para apresentação: mostra a Jornada de um Mestre dos Dados no nível máximo, para o aluno
ver a interface e ler o passo a passo de casa. O oficial continua sendo a Jornada instalada na máquina do aluno
(etapa 1 de Primeiros passos): é lá que roda o terminal, o Docker, o `make conferir` e a entrega.

```bash
JORNADA_CONFIG=<pasta com o cadastro do Mestre> python3 -m jornada.site --saida /tmp/site --fontes /tmp/site-fontes
python3 -m http.server -d /tmp/site 8800     # para olhar antes de publicar
```

- O gerador clona de novo cada disciplina do catálogo (raso, só roteiros, imagens e arquivos de texto): nada da
  pasta de trabalho de ninguém vai para o site.
- Cada geração leva um carimbo (UTC, ao segundo): o gerador põe `?v=<carimbo>` nos arquivos do `index.html` (app.js, CSS, vendor, logo) e em `JORNADA_SITE.v`,
  que o `app.js` usa nos JSON de `dados/`, no `mapa_em_breve.json` e no `como_funciona.md`. Sem isso o GitHub Pages deixa o navegador guardar a versão velha por 10 minutos. O app local não muda.
- O `app.js` tem o modo site (`SITE`), que só liga quando a página traz `window.JORNADA_SITE`, e só o gerador
  põe isso. Na Jornada instalada ele fica desligado e nada muda.
- No modo site as leituras vêm de `dados/*.json`; o que gravaria algo responde "No site da Jornada você só olha";
  não há terminal, comandos, eventos nem o que está no ar. A bancada só abre para os vídeos.
- O gerador tira o e-mail do cadastro e para se o e-mail ou as pastas da máquina aparecerem em `dados/`. O token
  do servidor nunca entra. Os certificados são só os de verdade (o do Mestre); o resto é o nível máximo, para mostrar.
- O site publicado mora no repositório `sudoers-ai/sudoers-ai.github.io` (https://sudoers-ai.github.io/): um GitHub
  Actions gera e publica a cada push lá, todo dia e no botão "Run workflow". Ele não tem o e-mail do Mestre: usa o
  `mestre.json`, só com o que já é público, feito aqui com
  `JORNADA_CONFIG=<cadastro do Mestre> python3 -m jornada.site --exportar-mestre mestre.json`, e gera com `--mestre mestre.json`.
- O cadastro do aluno, só no modo site: a tela `#/entrar` pede nome, e-mail e faixa de idade (1 a 7, obrigatória), com as
  regras e mensagens do `cadastrar()`, e gera o certificado de aluno, o `CERT-` versão 2 com o título Recruta e o dia de
  hoje (o contrato está nas regras do app, acima). O navegador calcula tudo (o SHA-256 do código de herói com
  `crypto.subtle`, o CRC-32 do zlib e a base 32): nenhuma requisição leva o nome ou o e-mail. O e-mail não é guardado; o nome e o certificado ficam só no
  `localStorage` (`jornada.aluno_site`), longe do que é do Mestre. A tela mostra o cartão, a mensagem para colar no grupo
  da Liga (o Cogno responde com o código de abertura de Primeiros passos), o link do grupo e "Refazer o cadastro";
  até 12 anos, sem o grupo (nem na faixa do topo). O formulário tem ainda dois campos opcionais: o código do
  padrinho (`AFIL-XXXX-XXXX`, de uso único, gerado no Cogno; o `LIGA-XXXXXX` antigo é recusado) e o usuário do GitHub. A mensagem que o aluno cola para o Cogno
  termina sempre com `Padrinho: AFIL-XXXX-XXXX` (ou `Padrinho: nenhum`) e, só quando informado, `GitHub: usuario`; sem
  padrinho, a tela avisa que os grupos de curso são só por indicação. Todo "Entrar na Liga" do site leva a `#/entrar`, e a
  faixa do topo ganha "Entrar na Liga ▶", que vira "Meu certificado ▶". O resto do site continua a Jornada do Mestre, só de
  olhar. O teste de navegador é o `site_aluno`, no fim de `tests/navegador_trabalho.py`.
- O grupo da Liga no WhatsApp (`GRUPO_WHATSAPP` no `app.js`) aparece na faixa do site, no destaque de Primeiros passos
  e no convite "Entrar na Liga" da Jornada instalada. Ele é o chat do Cogno, onde o aluno pega os códigos de abertura e
  entrega a chave: cada "chat do Cogno" na tela é um link para ele (`chatCogno()` e `comChat()`).

## O capítulo 6 do Mapa e A Linhagem (só a estrutura)

- O cartão «⛔ Capítulo 6 — O final — e agora?» fica depois dos capítulos do Mapa (`#/` e `#/mapa`) e «⛔ A Linhagem» no topo da Cronologia (o prólogo, antes do Capítulo 1), no app e no
  site, sempre com «sem permissão — somente Guardiões»: apagado, sem clique, com uma varredura e um deslize leves no título (desligados com
  `prefers-reduced-motion`). Textos, ícone e o nome «Guardiões» ficam em `CAP5`, no `app.js`, num lugar só. A Cronologia do dono (o «Capítulo 5: O retorno com o elixir») não muda.
- **O interruptor é `CAPITULO5_ABERTO`, no `trabalho.py` (False).** Ligado, a página `#/capitulo6` («O final — e agora?», as 5 Eras) abre só para quem tem o
  título `TITULO_LINHAGEM` («Guardião da Linhagem», a única regra de acesso). Ninguém o tem hoje: ele não está no contrato com o Cogno (`TITULOS`, `CERT-`, `BRASAO-`),
  que se combina depois; até lá `tem_titulo` lê a lista `titulos` do estado do aluno, que nada escreve. O servidor diz em `/api/inicio` (`linhagem.liberada`) se abre e só
  entrega `/api/linhagem` a quem abre; o **site público fica sempre fechado** (`liberada = False` fixo em `_gerar`, o `dados/linhagem.json` nunca é gravado): o site não sabe quem é o visitante.
- **Antes de entrar texto real no `linhagem.json`** (hoje ele está vazio, então nada vaza): (1) o acesso tem de passar por um código assinado pelo Cogno, com o título no contrato `BRASAO-`/`CERT-`, e não pelo campo local `titulos`, que o aluno edita; (2) o conteúdo não pode ir dentro do pacote instalado (o `git clone` do app): tem de vir do Cogno ou de um lugar que só entrega a quem abriu.
- Sem texto de história aqui: o `linhagem.json` traz os títulos das Eras, `texto` vazio e `itens` vazios. Cada item é `{"tipo": "lenda" | "historia", "texto": …}`; o selo é
  «diz a árvore que...» (lenda) ou «documentado» (historia), e «continua na Jornada ▼» liga a Era 5 (a última) à Cronologia.
- **Numeração:** o Mapa mostra os capítulos de 1 a 5, com os mesmos títulos da Cronologia (1 «O mundo comum», 2 «O chamado», 3 «As provações», 4 «O caminho de volta», 5 «O retorno com o elixir»); o secreto é o 6. Só a **exibição** ganhou +1 (`numeroCap`, no `app.js`): o índice interno (`t.cap`, o id `cap0` da aba guardada no navegador) e o campo `modulo` do `catalogo.json` / `mapa_em_breve.json` (dado que o Cogno usa) continuam de 0 a 4 e não mudam. O nome do interruptor (`CAPITULO5_ABERTO`) também ficou.
- O aluno é **Aspirante** (carteira, certificado de curso, cartão para baixar; o certificado e o cartão de curso dizem «<posto> da Liga Sudoers», pela mesma `postoDe`); «Guardião» é conquista rara. O rótulo antes do nível («<posto> · Júnior») é o título mais alto que a pessoa tem,
  numa função só (`trabalho.posto`, vem em `resumo.posto`; no app, `postoDe`): «Guardião da Linhagem», depois «Mestre dos Dados» (insígnia 25), depois «Mestre da jornada» (título 5 do Cogno), senão «Aspirante»; a vitrine do site mostra «Mestre dos Dados». Ficam: «Procuram-se novos Guardiões», a central, os mandamentos do Guardião e os títulos do contrato.

## O Mapa da Jornada e "Como a Jornada funciona"

- A **tela inicial** (`#/`) tem duas visões da jornada, com um seletor no topo da lista de cursos (`painelVisoes`): o **Mapa da
  Jornada** (os capítulos como abas) e **A Jornada por perfis** (os perfis como abas: Fundamentos e as de carreira). As **duas mostram
  os mesmos cartões de trilha** (`cartao`/`cartaoEmBreve`) por uma só função, `painelGrupos`; só muda o agrupamento — por capítulo ou por
  perfil. A escolha e a aba aberta ficam no `localStorage` (`memoria`: `home_visao`, e `mapa_aberto`/`jornada_aberta`); quem chega pela
  primeira vez vê o Mapa. Os capítulos vêm de `mapaCapitulos()`; a tela os numera de 1 a 5, como a Cronologia: o 1 «O mundo comum» são os gratuitos (a trilha
  Fundamentos, na ordem dela); 2 a 5 saem do `modulo` 1 a 4 do `catalogo.json` (2 = «O chamado»; 3 = «As provações»; 4 = «O caminho de
  volta»; 5 = «O retorno com o elixir»). Por dentro, o índice e o `modulo` seguem de 0 a 4 (só a exibição ganhou +1, `numeroCap`).
- No **Mapa**, cada cartão ganha ainda (em `envolverMapa`) um número por capítulo, o nome da jornada por cima (quando há), um «▶ Comece
  aqui» no Primeiros passos (fora do site) e um link discreto «ver o obstáculo» para `#/mapa/<id>`; no topo, a frase de que a ordem é só
  uma sugestão. Os cursos «em breve» aparecem como o cartão «em breve» dos perfis.

- **`#/mapa`** é o Mapa inteiro (todos os capítulos, para os links dos READMEs) e **`#/mapa/<id>`** é a página do obstáculo de um curso:
  o nome da jornada como título, o obstáculo, a promessa e, logo abaixo, **o mesmo cartão de trilha**; depois as duas listas de negócio
  («O que você aprende» e «Os problemas que você resolve») e um botão «Ver o passo a passo ▶» para `#/d/<id>`. O cartão vem do campo
  `jornada` da disciplina no `catalogo.json` (`{nome, obstaculo, promessa, aprende[], problemas{junior,pleno,senior}}`); só o nome
  oficial aparece em letra menor. Os gratuitos do capítulo 1 (O mundo comum) abrem a mesma página (sem o campo `jornada`, caem no nome oficial e no
  `resumo`). Um curso ainda sem repositório vai em `em_breve` no `catalogo.json` e aparece nas duas visões com o cadeado.
- **A etiqueta de tokens** no cartão (centralizada em `etiquetaTokens`, com `TOKEN_ICONE`) mostra o teto do curso: quem não começou vê
  «🪙 até N tokens»; o aluno com crédito confirmado vê «🪙 X de N»; o site do Mestre vê «🪙 N de N». `N` é o teto do curso por
  `trabalho.maximo_por_etapas(etapas que contam)` (as etapas sem `extra`), exposto como `tokens` em cada disciplina do `inicio`; `X` é o
  saldo confirmado (o mesmo de «Seus tokens»). Os cartões «em breve» não têm etiqueta.
- **O saldo do Mestre** (a vitrine, no topo) sai de **`jornada/mestre_cursos.json`** (público: só `id` e `etapas`, sem gabarito) e nunca
  encolhe: por curso da lista, o site usa o maior número de etapas entre a lista e o catálogo (ou o em breve) de agora, pela mesma
  `trabalho.maximo_por_etapas` (`site._total_mestre`). Some um curso do catálogo ou mude as etapas e o total não cai; um curso novo só
  soma quando entra na lista — **quem acrescenta um curso atualiza `mestre_cursos.json` no mesmo commit** (um teste cobra isso). O total
  de hoje são 67.940, em 36 cursos (o total nunca encolhe). Os 3 cursos próprios da Jornada DBRE (`database_engineer`,
  `database_engineer_banco` e `system_design_banco`) têm entrega e `jornada.nome` (o título da página do obstáculo), mas ainda não têm `modulo` nem `sigla`: aparecem na
  trilha DBRE (visão por perfis) e no Meu trabalho, e ficam fora dos capítulos do Mapa, que agrupa pelo `modulo`. A entrega deles
  pede que o curso publicado confira por etapa (`make conferir e=N`, o mesmo N do catálogo). O grupo «em construção» da vitrine vem de
  **`jornada/web/mapa_em_breve.json`**, um arquivo à parte, **nunca** o `catalogo.json` (de que o Cogno depende); hoje ele está **vazio**
  (`cartoes: []`), porque todos os cursos da Fase 3 já foram liberados — o arquivo e o mecanismo ficam para a próxima disciplina em breve. Os
  textos de vitrine não têm jargão (nada de SQL, Spark, Kafka, Docker, modelo…), só o nome oficial.
- **`#/como`** é "Como a Jornada funciona": nota, títulos e certificados, moedas e insígnias, e os grupos, na voz da Liga e sem nomes
  técnicos. A página monta a partir de `jornada/web/como_funciona.md` com um leitor mínimo de Markdown (`##`/`###`, parágrafos, listas
  `- ` e `**negrito**`, em nós do DOM, sem biblioteca nem `innerHTML`). O mesmo `.md` é publicado na raiz do site (o gerador copia
  `jornada/web/` para a raiz), para o Cogno usar como documento das personas. Ele leva **só regras ao aluno**: nada de token, segredo
  (o Mandamento 1), gabarito nem resposta de etapa ou chamado.

## A Galeria dos Heróis e o modo Herói

- **`#/herois`** é a Galeria: os Guardiões fundadores da lenda (fixos no `app.js`, na lista `FUNDADORES` — nome,
  classe, título, brasão, frase, papel na lenda e `estado`: `ativo`, `aposentado`, `desaparecido` ou `memoria`; o dono troca ali) e,
  abaixo, os Heróis da Liga lidos do `herois.json`. Cada fundador tem a própria página de Herói em `#/herois/<slug>`
  (igual à do Mestre, sem progresso de aluno: no lugar dele, a classe e o papel). Sudoers é o Herói de origem e o card
  dele aponta para a página inicial; o de Aelthar (em memória) é sóbrio, sem selo, link nem apadrinhar.
- **O `herois.json`** é do Cogno: `{"versao":1,"atualizado_em":"AAAA-MM-DD","herois":[{codigo,nome,titulo,github,
  padrinho,selo,desde}]}`, publicado em `https://sudoers-ai.github.io/herois.json`. Para quem saiu, o registro pode vir
  **reduzido** (`{codigo, nome, status, estado}`): a Galeria mostra o `estado` como nos fundadores (`ROTULO_ESTADO`,
  `classeBrasaoEstado`), e em `memoria` sem link para página; sem a chave `estado`, o cartão fica como sempre. Não há campo `cert`: o `selo` são 8
  caracteres que só o Cogno reconhece. **A leitura fica num lugar só**, a `lerHerois()` do `app.js` (URL em `HEROIS_URL`,
  trocável por `window.JORNADA_HEROIS_URL` nos testes). Sem o arquivo, a galeria mostra só os fundadores.
- **O modo Herói** (um fork do site) liga com `window.JORNADA_HEROI`, que o gerador põe a partir de um `heroi.json`
  (nome, `titulo` da lista fechada dos títulos da Liga — `site.TITULOS_LIGA`, não os nomes de disciplina —,
  `brasao`, `frase` até 80, `codigo` e `selo`); ver
  `site.carregar_heroi` e o `--heroi`. A página inicial fica igual à do Mestre (o progresso vem do mesmo
  `mestre.json`), com a identidade do Herói e a faixa de linhagem (Sudoers no topo). No navegador, a página lê o
  `herois.json` central (que ganhou o campo `status`: `heroi` ou `aluno`) e, pelo dono do fork (o `<usuario>` de
  `<usuario>.github.io`, sem diferenciar maiúsculas), mostra um de quatro estados (ver `estadoDoFork` e `bannerHeroi`):
**✓ Herói validado pelo Cogno** (status heroi), **Aluno da Liga · afilhado de <padrinho>**, **Aluno da Liga · sem
  padrinho** (status aluno) e **Página não reconhecida pela Liga**. Em **todos** os estados o `github` do registro
  precisa ser o dono do fork; sem isso é não reconhecida. Só o estado de Herói diz «Herói» e mostra título — a faixa
  do topo, a abertura («Esta é a página…»/«nível máximo») e a carteira se ajustam ao estado (ver `estadoFork`,
  `textosFork`, `comEstadoFork`); nos de aluno, o texto é «um aluno da Liga Sudoers» e o título vem do registro, se
  houver; em não reconhecida, só o nome. Só o Cogno sobe o título (na página validada o título é o do registro, nunca
  o do `heroi.json`). A linha do padrinho mostra o nome e o título dele. A Galeria mostra só `status: "heroi"`. Os fundadores **não** vão no `herois.json` (gerado pelo Cogno,
  entra por PR que o dono aprova).
- **O Certificado de Herói** (rota `#/heroi`, só no site): quem o padrinho confirmou recebe do Cogno um **código de
  Herói**, que é um `BRASAO-` do tipo decisão (2), sem disciplina, com o valor reservado `trabalho.VALOR_HEROI` (16383).
  O site lê o código com `lerBrasao`/`ehCodigoHeroi` (o mesmo contrato `_BRASAO`), confere o CRC e que o código de herói
  dentro dele é o do cadastro guardado neste navegador (ou do e-mail pedido), e mostra o Certificado de Herói para baixar
  como imagem. Esse valor reservado **não** vira insígnia de professor nem conta para «Honra e dignidade», borda ou título
  (exclusão em `trabalho.insignias`); no mural, colar o código mostra «este é o seu código de Herói». Testes:
  `tests/test_site_heroi.py` e `test_trabalho.py` (o gerador e a exclusão), `site_heroi`/`site_heroi_cert` em
  `tests/navegador_trabalho.py` (os quatro estados e o certificado).

## Como criar o repositório de uma disciplina

Uma disciplina é um repositório git comum (organização `sudoers-ai`). A Jornada não exige nada
especial: ela lê o que o repositório já tem. Mas, para funcionar bem, ele precisa seguir isto.

### Princípios

1. **Autocontido.** Roda sozinho. Nunca depende de outro repositório para ser concluído. Dados,
   gerador, DDL e ETL ficam dentro dele (cópia, não submódulo). Integração com outro repositório é
   opcional, numa pasta `integracao/`.
2. **100% Docker.** Tudo roda em container. Na máquina do aluno, só Docker, `make` e `git`: scripts
   Python rodam num container de ferramentas, comandos de banco via `docker exec`.
3. **Windows primeiro.** O caminho WSL2 + Docker Desktop + `make` dentro do Ubuntu, com o repositório
   clonado em `~` (não em `/mnt/c`), é o principal na documentação, não uma nota.
4. **Passo a passo.** O README guia o aluno a fazer a tarefa inteira. Cada etapa explica o **porquê**
   antes do comando, e toda parada tem o comando, a saída esperada e "se deu errado".
5. **Portas só em `127.0.0.1`**, sem colidir com as outras disciplinas, e com troca por `.env`
   (o `Makefile` faz `-include .env`). Conflito na máquina de alguém (porta ocupada por outro programa)
   se resolve na máquina, nunca mudando o compose.
6. **Imagens com versão fixa**, nunca `latest`. Para S3 local, `pgsty/minio` (as imagens oficiais do
   MinIO saíram do ar em 2026).
7. **Números exatos.** Se os dados forem gerados, prefira uma foto fixa (data e semente), para o
   roteiro e as conferências poderem citar números. Se mudarem com o dia, as conferências não podem
   depender de data fixa.

### O que a Jornada lê

| No repositório | Vira |
|---|---|
| `README.md` e os `.md` ligados a ele | o roteiro |
| link do YouTube em qualquer `.md` | vídeo ao lado do roteiro |
| `alvo: ## descrição` no `Makefile` | botão em Comandos |
| `$(e)`, `$(t)`, `$(c)`… (minúsculas) na receita | campo para preencher |
| descrição que diz que **apaga** algo | pedido de confirmação |
| receita com `docker compose up` | aviso antes de subir a segunda disciplina |
| `<!-- rodar: oltp -->` antes de um bloco | botão que cola o bloco no lugar certo |
| seção do README com "Já usava", "Leia antes" ou "Já atualizei" | aviso que o aluno precisa ler ao atualizar |

### O mínimo

* `README.md`: o que se aprende, pré-requisitos (Windows primeiro), "Começando em 5 minutos", a trilha,
  "Onde eu parei? Fiz certo?", comandos do dia a dia, e no fim "➡️ Comece em …".
* Uma pasta por etapa (por exemplo `trilha/01_…/README.md`), cada roteiro com o número no título,
  "Anterior · README principal · Etapa N de M", "Antes de seguir" e "➡️ Continue em …".
* `Makefile` com `ajuda`, `verificar` (Docker, portas e memória antes de subir), `subir`, `status`
  (onde eu parei), `conferir e=N`, `derruba` ou `parar` (mantém os dados), `limpar` (apaga; pede
  confirmação), `logs s=…` e `diagnostico`.
* `make conferir e=N` olha o **estado do ambiente** (tabelas, arquivos, conectores), e não o que o aluno
  digitou. Não altera nada. Sai com 0 quando está certo, e a **última linha** diz, em português, o que
  falta: é ela que a Jornada mostra.
* `docs/checklist.md`, `docs/comandos.md` (o que cada `make` faz por baixo), desafios e FAQ.
* `.gitignore` com o que é do aluno (estado local, saídas).

### Avaliação (Meu trabalho)

No `catalogo.json`, `avaliacao.etapas` lista as etapas que contam, cada uma com `e`, `titulo` e
`roteiro` (e, opcional, `extra: true` para uma etapa que o aluno pode fazer mas **não conta** para a
nota, as moedas, a trilha completa nem o certificado). A conta das moedas é do app, a partir do código de
abertura; o repositório não sabe de moedas.

Os **chamados do dia a dia** são 9 por disciplina: 🟢 `j1` a `j3`, 🟡 `p1` a `p3` e 🔴 `s1` a `s3`.
Alguém da empresa pede algo, e o problema aparece no ambiente do aluno.

| Peça | O que é |
|---|---|
| `cenarios/j1/chamado.md` | `# Título`, `**De:** quem pediu`, o pedido, "Está resolvido quando" e "Como resolver" |
| `cenarios/j1/dica1.md` a `dica3.md` | onde olhar, o que está errado, como resolver |
| `make cenario c=j1` e `make cenario c=0` | cria o problema (o relógio do app começa) e desfaz os abertos |
| `make dica c=j1` | a próxima dica, para quem usa sem o app |
| `make cenarios` | abertos, resolvidos e as dicas vistas |
| `make conferir c=j1` | sai com 0 quando está resolvido; a última linha diz o que falta |

Regras dos chamados:

* **Nenhum atalho resolve.** Gabarito, recarga ou reiniciar os serviços não fecham chamado: o defeito fica
  numa peça nova, criada pelo chamado.
* **Só vale com o chamado aberto,** e sempre dá para desfazer sem perder o trabalho da trilha.
* **Sem estragar o resto:** a conferência reprova quem "resolve" mexendo nos dados de origem.
* **Sem solução no repositório,** que é público. As soluções ficam num lugar privado, e um alvo de
  manutenção (`make testar-cenarios s=PASTA`) abre, reprova, pede as dicas, aplica a solução e desfaz cada um.
* Pode ser lido por quem procurar: é um jogo, não uma prova.

Há dois motores prontos para copiar. Use o que combina com o repositório:

* **Python no container** (`jornada_dados_modelagem_ds`): `liga/cenarios.py`, com o defeito em
  `consulta.sql` e a conferência em `conferir.sql`, que devolve linhas `(ok, texto)`.
* **Bash puro** (`jornada_dados`): `scripts/cenario.sh`, com `abrir.sh`, `desfazer.sh` e
  `conferir.sh` (que chama `passou` e `falhou`) em cada pasta. Serve para repositórios sem Python
  em container.

O `cenarios/README.md` de cada um explica o contrato em detalhe.

### Entrada no catálogo

```json
{
  "id": "jornada_dados_exemplo",
  "sigla": "DE 4", "modulo": 1,
  "titulo": "Exemplo",
  "resumo": "Uma frase que vende a disciplina.",
  "repo": "https://github.com/sudoers-ai/jornada_dados_exemplo.git",
  "inicio": "README.md",
  "ram_gb": 2, "disco_gb": 2, "tempo": "4 a 6 horas", "docker": true,
  "avaliacao": {"etapas": [{"e": "3", "titulo": "…", "roteiro": "trilha/03_…/README.md"}]}
}
```

`disco_gb` menor que 1 aparece no cartão em MB (0.5 vira «~500 MB de disco»).

`"repo": null` mostra "Em breve". Uma etapa pode ter `insignia` (o id de uma das `INSIGNIAS`): a insígnia
acende quando a etapa é conferida. É assim que a etapa 1 de Primeiros passos, instalar a Jornada na própria
máquina com os próprios comandos, dá a Base própria.

Na tela inicial, a disciplina aparece pelas **jornadas** (`trilhas` no `catalogo.json`): Fundamentos, as
jornadas de carreira (Data Engineer, Analytics Engineer, Data Analyst, Data Scientist, Machine Learning e DBRE) e
Mais laboratórios. Cada jornada lista as suas disciplinas em `disciplinas`, e uma disciplina pode estar em
mais de uma. A jornada com `insignia` dá um badge quando o passo a passo de todas as disciplinas dela está
confirmado pelo Cogno. A disciplina que ainda não tem repositório vai em `em_breve` (`id`, `titulo`,
`resumo`, `sigla`, `modulo`) e aparece com cadeado; quando ela entra em `disciplinas`, a de `em_breve` sai
sozinha. `sigla` e `modulo` mostram o lugar da disciplina na grade do MBA.

### Antes de entrar no catálogo

1. A trilha inteira roda do zero (`make limpar` e seguir o README), com `make conferir e=N` certo em cada etapa.
2. Os testes do repositório passam (links e alvos `make` citados nos `.md` existem, quando houver um teste para isso).
3. Os chamados passam no `make testar-cenarios` com as soluções.
4. Alguém testa no Windows (WSL).
5. O professor da disciplina faz a trilha e os chamados.
6. Pull request para o coordenador aprovar; só então a disciplina entra no `catalogo.json`.

## O que não fazer

* Não pôr no repositório planos internos, documentos do MEC (PPC) nem dados pessoais. Os planos ficam fora dos repositórios.
* Não mudar o compose de uma disciplina para contornar um problema de uma máquina.
* Não fazer push direto no `main`: tudo por pull request.
