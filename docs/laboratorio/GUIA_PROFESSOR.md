# Instalação em sala sem travar no limite do Docker Hub

## O problema em três linhas

- Sem conta, o Docker Hub deixa baixar **100 imagens** por endereço de internet. A sala toda no mesmo Wi-Fi conta como um endereço só.
- A documentação fala em janela de 6 horas. Em 23/12, num teste nosso, o Docker Hub respondeu com janela de 1 hora. Planeje pelas 6 horas.
- Só o Docker Hub tem esse limite. As imagens da Liga (ghcr.io) e o Debezium (quay.io) ficam de fora, assim como o `git clone` no GitHub.

Veja em [IMAGENS.md](IMAGENS.md) quantas imagens do Hub o seu curso tem. Cursos com **zero** (Linux do Zero, Spark, Ingestão e outros) não travam por esse motivo. Os mais expostos: NoSQL, Liga Sudoers, Jornada de Dados, DataOps e MLOps.

## Antes da aula

**1. Peça que o aluno instale em casa.** É o que mais resolve: cada casa tem o seu limite e a rede da faculdade fica livre. Mensagem pronta:

> Antes da aula, instale o curso em casa, com internet boa: clique em Instalar na Jornada (ou faça o `git clone`), entre na pasta do curso e rode `make instalar` e depois `make subir`. São alguns GB. Se aparecer «Too Many Requests», siga o GUIA_ALUNO.

Nem todo curso tem esses comandos. Ajuste a mensagem:

- **Liga Sudoers, SQL (`jornada_dados_sql`), SQL do Zero e System Design:** não há `make instalar`. Basta o `make subir`.
- **Python do Zero e Primeiros Passos:** não precisam de nada disto (não usam imagens).

No NoSQL e no MLOps parte das imagens só é baixada durante a aula. Peça também, em casa, na pasta do curso:

```bash
docker compose --profile tudo pull              # NoSQL: todos os bancos
docker compose --profile observabilidade pull   # MLOps
docker compose --profile azulverde pull proxy   # MLOps
```

**2. Ligue o espelho antes do erro.** Os passos do [GUIA_ALUNO.md](GUIA_ALUNO.md) podem ser feitos antes de instalar. Nos computadores do laboratório, peça à TI para acrescentar `"registry-mirrors": ["https://mirror.gcr.io"]` ao `daemon.json` da imagem dos computadores (no Linux sem root, o arquivo é `~/.config/docker/daemon.json`).

**3. Teste a rede da faculdade**, de um notebook ligado nela:

```bash
for u in mirror.gcr.io ghcr.io quay.io registry-1.docker.io; do echo "$u $(curl -s -o /dev/null -m 15 -w '%{http_code}' https://$u/v2/)"; done
```

`401` ou `200` quer dizer que a rede chega lá. `000`, `403` ou uma página de bloqueio: fale com a TI.

Para ver quanto resta do limite (esta consulta não gasta download):

```bash
T=$(curl -s "https://auth.docker.io/token?service=registry.docker.io&scope=repository:ratelimitpreview/test:pull" | sed 's/.*"token":"\([^"]*\)".*/\1/')
curl -s --head -H "Authorization: Bearer $T" https://registry-1.docker.io/v2/ratelimitpreview/test/manifests/latest | grep -i ratelimit
```

**4. Prepare o pendrive** (opcional, veja abaixo).

## No dia

1. Pergunte quem já instalou. Só os outros precisam baixar.
2. Antes de qualquer download, os outros ligam o espelho ([GUIA_ALUNO.md](GUIA_ALUNO.md)).
3. Quem tem internet fraca ou bloqueada usa o pendrive.
4. Não deixe a turma inteira baixando GB ao mesmo tempo no Wi-Fi: o espelho resolve o limite, não a velocidade da rede.

## Se der erro 429 («Too Many Requests»)

Ninguém apaga nada e ninguém reinstala o Docker. Na ordem:

| Tentativa | Quando usar |
|---|---|
| Ligar o espelho e repetir o comando | primeira opção, sem cadastro |
| `docker login` com conta grátis (200 downloads por conta a cada 6 horas) | o espelho está bloqueado ou o erro continuou |
| Pendrive ou rede local | vários alunos parados |
| Internet do celular do aluno | só se o curso for leve: conte os GB no IMAGENS.md |
| Instalar em casa | se nada acima der |

Dois sinais que confundem:

- **«vou construir da copia local» e erro em `apache/airflow`**, mesmo em curso sem Airflow: o `make instalar` não conseguiu baixar e tentou montar as imagens. A causa é o mesmo limite.
- **Erro citando `ghcr.io`**: não é o limite do Docker Hub, e o espelho não ajuda. Verifique a rede.

## Levar as imagens no pendrive

O script [levar_imagens.sh](levar_imagens.sh) roda no Linux, no Mac e no Ubuntu do WSL. Ele lê as imagens do `docker-compose.yml` dos cursos, baixa as que faltam, grava tudo num arquivo e não apaga nada.

**Professor, em casa** (com os cursos em `~/jornada/`):

```bash
sh levar_imagens.sh listar jornada_dados_rag jornada_dados_ds_eda
sh levar_imagens.sh salvar ~/pacote-aula jornada_dados_rag jornada_dados_ds_eda
```

Copie a pasta `pacote-aula` para um pendrive em **exFAT** (32 GB dá folga). FAT32 não serve, porque não aceita arquivo com mais de 4 GB, e no Mac o script não avisa. O arquivo pode ficar 2 a 3 vezes maior que o download do IMAGENS.md.

Se a gravação for interrompida, pode sobrar na pasta um arquivo oculto `.tmp-jornada-imagens-*`. Ele pode ser apagado.

**Aluno** (depois de baixar o curso pelo Git ou pelo botão Instalar):

```bash
sh /caminho/da/pacote-aula/levar_imagens.sh carregar
cd ~/jornada/NOME_DO_CURSO
make subir
```

No Windows, o pendrive `E:` costuma aparecer no Ubuntu em `/mnt/e`. Se não aparecer, copie a pasta para o Ubuntu pelo Explorador de Arquivos.

**Cuidados**

- **Depois de carregar, não rode `make instalar`.** Ele consulta o Docker Hub de novo. Num dos nossos testes, baixou outra vez imagens que já tinham sido carregadas, gastando o limite. Vá direto ao `make subir`.
- **NoSQL e Liga Sudoers precisam de internet mesmo com o pendrive**, porque montam as próprias ferramentas no computador do aluno (bibliotecas Python).
- O pacote vale para um tipo de processador. O feito em computador Intel/AMD não serve para Mac com chip Apple (M1 em diante): esse aluno usa o espelho. Nada foi testado em Mac com chip Apple.
- A imagem `python:3-slim`, do chamado j3 do MLOps, não entra no pendrive.
- Se o aluno já tinha uma imagem com o mesmo nome, o nome passa a apontar para a do pendrive. A antiga não é apagada.
- O aluno ainda precisa de internet para o `git clone` e, em alguns cursos, para bibliotecas Python.

**Pela rede local, sem pendrive** (computador do professor com Linux ou Mac; não funciona de dentro do WSL): no computador do professor, `cd ~/pacote-aula && python3 -m http.server 8000`; os alunos abrem `http://IP-DO-PROFESSOR:8000`, baixam os quatro arquivos para uma pasta e rodam o `carregar`. Encerre com Ctrl+C ao terminar. Muitas redes de faculdade não deixam um computador falar com outro: teste antes.

## O que o espelho é e o que não é

- `mirror.gcr.io` é o cache público do Google para imagens do Docker Hub. Quando tem a imagem, o download não conta no limite do Docker Hub.
- O Google **não garante** que uma imagem continue no cache. Quando não tem, o Docker busca no Docker Hub e aí conta. Em 23/12 ele tinha todas as imagens do Hub usadas pelos cursos.
- O espelho só vale para o Docker Hub. Pode deixar ligado depois da aula.

## Fontes

- [Limites de download do Docker Hub](https://docs.docker.com/docker-hub/usage/pulls/)
- [Imagens do Docker Hub em cache (Google)](https://docs.cloud.google.com/artifact-registry/docs/pull-cached-dockerhub-images)
- [Espelho do Docker Hub (Docker)](https://docs.docker.com/docker-hub/image-library/mirror/)
- [dockerd: o que o reload relê](https://docs.docker.com/reference/cli/dockerd/) e [onde fica o daemon.json](https://docs.docker.com/engine/daemon/)
- [docker image save](https://docs.docker.com/reference/cli/docker/image/save/)
