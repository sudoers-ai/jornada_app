# Deu «Too Many Requests»?

Na instalação (ou ao subir um curso) aparece `toomanyrequests: You have reached your pull rate limit` ou `429 Too Many Requests`. Às vezes vem depois de «vou construir da copia local»: é o mesmo problema.

**Não é erro seu.** O Docker Hub limita os downloads de quem não entra com conta, e a conta é por internet: a turma toda no mesmo Wi-Fi divide o mesmo limite.

**Não apague nada.** Não desinstale o Docker, não rode `docker system prune` nem «Reset». O que já baixou continua valendo.

A saída é ligar o **espelho** (uma cópia pública do Google, sem cadastro) e rodar de novo o comando que deu erro.

## Onde digitar e qual parte seguir

Os comandos vão no terminal. No **Windows**, abra o **Ubuntu** (menu Iniciar, digite Ubuntu). No Mac e no Linux, abra o Terminal. Digite:

```bash
docker info | grep "Operating System"
```

Se aparecer **Docker Desktop**, siga a parte A. Se aparecer outra coisa, a parte B.

## A. Docker Desktop (Windows ou Mac)

1. Abra o **Docker Desktop**, clique na engrenagem (**Settings**) e em **Docker Engine**.
2. Há um texto entre chaves `{ }`. **Não apague o que está lá.** Acrescente esta linha logo depois da primeira `{`, com a vírgula no fim:

```
  "registry-mirrors": ["https://mirror.gcr.io"],
```

   Se o texto for só `{}`, a linha vai **sem** a vírgula. Se já existir `registry-mirrors`, só coloque `"https://mirror.gcr.io"` dentro da lista.
3. Clique em **Apply & restart** (ou **Apply**) e espere o Docker voltar. Os seus contêineres param e podem ser ligados de novo com `make subir`.

No Windows, a mudança é feita no programa Docker Desktop, não dentro do Ubuntu. Em Mac com chip Apple (M1 em diante) estes passos ainda não foram testados.

Para desfazer, apague a linha que você acrescentou e clique em **Apply & restart**.

## B. Linux, ou Ubuntu do Windows sem Docker Desktop

Primeiro rode este comando **sozinho** e digite a sua senha (nada aparece enquanto você digita):

```bash
sudo -v
```

Depois copie o bloco inteiro e cole. Ele guarda uma cópia do arquivo atual (se houver um), só acrescenta o espelho e não para os seus contêineres.

```bash
if sudo test -f /etc/docker/daemon.json && ! sudo grep -q mirror.gcr.io /etc/docker/daemon.json; then
  sudo cp -n /etc/docker/daemon.json /etc/docker/daemon.json.antes-espelho
fi
sudo python3 - <<'FIM'
import json, os
arq = os.path.realpath('/etc/docker/daemon.json')
cfg = {}
antes = None
if os.path.exists(arq):
    antes = os.stat(arq)
    if open(arq).read().strip():
        cfg = json.load(open(arq))
lista = cfg.setdefault('registry-mirrors', [])
if 'https://mirror.gcr.io' not in lista:
    lista.append('https://mirror.gcr.io')
os.makedirs(os.path.dirname(arq), exist_ok=True)
novo = arq + '.novo'
with open(novo, 'w') as f:
    json.dump(cfg, f, indent=2)
os.chmod(novo, antes.st_mode & 0o7777 if antes else 0o644)
if antes:
    os.chown(novo, antes.st_uid, antes.st_gid)
os.replace(novo, arq)
print('ok')
FIM
sudo systemctl reload docker || sudo kill -HUP "$(pidof dockerd)"
```

Se aparecer um erro antes do `ok`, o arquivo não foi alterado: chame o professor. Se depois do `ok` aparecer um aviso do `systemctl`, é normal em alguns Ubuntu do Windows: o segundo comando da última linha resolve.

Para desfazer (só se existir a cópia; os contêineres param):

```bash
sudo test -f /etc/docker/daemon.json.antes-espelho && sudo cp /etc/docker/daemon.json.antes-espelho /etc/docker/daemon.json && { sudo systemctl restart docker || sudo service docker restart; }
```

## Confira e tente de novo

```bash
docker info | grep -A1 "Registry Mirrors"
cd ~/jornada/NOME_DO_CURSO
```

Troque `NOME_DO_CURSO` pelo nome da pasta do seu curso. O primeiro comando tem que mostrar `https://mirror.gcr.io/`. Agora **rode de novo o comando que deu erro**.

## Se ainda der o erro

Entre com uma conta grátis do Docker (o limite passa a ser seu, e não da sala): crie em <https://hub.docker.com/signup>, rode `docker login`, siga o que aparecer na tela e rode de novo o comando que deu erro. Em computador da faculdade, rode `docker logout` ao terminar.

Sem conta, a outra saída é esperar (pode levar até 6 horas) ou instalar em casa.
