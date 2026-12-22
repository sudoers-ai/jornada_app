#!/usr/bin/env bash
# Prova, sem Docker, o que roda na maquina do aluno no Windows (no Ubuntu do
# WSL): instalacao da Jornada, clone, make, os scripts que rodam fora de
# container e os cursos sem Docker inteiros. So usa repositorios publicos e nao
# aplica solucao de chamado nenhuma. O laboratorio em si nao e provado aqui.
#
#   ALUNO_REF=macwin      prova este ramo (ou tag) nos cursos que o tem; nos
#                         outros, o ramo padrao
#   ALUNO_JA_INSTALADO=1  a Jornada ja esta no $HOME (Windows: install.ps1)
#   ALUNO_PATH=...        o PATH do sistema do "aluno" (prova local)
#   ALUNO_PORTA=4747      a porta da Jornada
set -uo pipefail

REPO_APP=$(cd "$(dirname "$0")/../.." && pwd)
ORG=https://github.com/sudoers-ai
PORTA=${ALUNO_PORTA:-4747}
# um curso de cada familia de imagens: base, jupyter, spark/ia, airflow, linux
FAMILIAS="jornada_dados_governanca jornada_dados_ds_python jornada_dados_spark jornada_dados_dataops jornada_linux_do_zero"

# so o que vem com o sistema: o que o aluno tem sem instalar nada a mais
SISTEMA_PATH=${ALUNO_PATH:-/usr/local/bin:/usr/bin:/bin}
if [ "${ALUNO_JA_INSTALADO:-}" != 1 ]; then
  HOME=$(mktemp -d "${RUNNER_TEMP:-/tmp}/aluno.XXXXXX") || exit 1
  export HOME
fi
export PATH="$HOME/.local/bin:$SISTEMA_PATH"
export GIT_TERMINAL_PROMPT=0
export LANG=C.UTF-8 LC_ALL=C.UTF-8 # o terminal do aluno e UTF-8
unset JORNADA_HOME JORNADA_CONFIG JORNADA_APP JORNADA_CATALOGO XDG_CONFIG_HOME
TMP=$(mktemp -d "${RUNNER_TEMP:-/tmp}/prova.XXXXXX") || exit 1
LOG=$TMP/passo.log
CURSOS=$HOME/jornada
ESC=$(printf '\033')
FALHAS=0
RESUMO=""
ONDE=""
PID=""
trap '[ -z "$PID" ] || kill "$PID" 2>/dev/null; rm -rf "$TMP"' EXIT

secao() { ONDE=$1; echo; echo "== $1"; }
ok()    { echo "  ok      $*"; }
erro()  { echo "  FALHOU  $*"; FALHAS=$((FALHAS + 1)); RESUMO="$RESUMO
  - $ONDE: $*"; }
semcor() { sed "s/$ESC\[[0-9;]*m//g"; }
# mensagens de ferramenta do sistema que denunciam um script quebrado no Ubuntu.
# "docker: command not found" fica de fora: aqui nao ha Docker de proposito.
erros_de_ferramenta() {
  semcor < "$LOG" | grep -E '^(sed|awk|date|mktemp|readlink|grep|cp|mv|rm|ln|tr|wc|stat|xargs|find|sort|head|tail|cut|ls|chmod|touch|cksum): |illegal option|invalid option|unrecognized option|bad substitution|unbound variable|syntax error|illegal byte sequence|command not found' \
    | grep -v 'docker: command not found' | head -5
}

# passo "nome" 0|falha|tanto "regex esperado na saida (ou vazio)" comando...
passo() {
  local nome=$1 quer=$2 padrao=$3 rc motivo="" ferr
  shift 3
  "$@" > "$LOG" 2>&1 < /dev/null; rc=$?
  if [ "$quer" = 0 ] && [ "$rc" != 0 ]; then motivo="saiu com $rc"; fi
  if [ "$quer" = falha ] && [ "$rc" = 0 ]; then motivo="devia recusar e saiu com 0"; fi
  if [ -z "$motivo" ] && [ -n "$padrao" ] && ! semcor < "$LOG" | grep -E "$padrao" > /dev/null; then
    motivo="faltou na saida: $padrao"
  fi
  ferr=$(erros_de_ferramenta)
  [ -z "$ferr" ] || motivo="${motivo:+$motivo; }erro de ferramenta"
  if [ -z "$motivo" ]; then ok "$nome"; return 0; fi
  erro "$nome: $motivo"
  semcor < "$LOG" | tail -25 | sed 's/^/        | /'
  [ -z "$ferr" ] || printf '%s\n' "$ferr" | sed 's/^/        ! /'
  return 1
}
m() { local c=$1; shift; make -C "$CURSOS/$c" --no-print-directory "$@"; }
ref_de() {   # ref_de <curso>: ALUNO_REF, se o curso a tem; senao vazio (o ramo padrao)
  [ -n "${ALUNO_REF:-}" ] || return 0
  ! git ls-remote --exit-code --heads --tags "$ORG/$1.git" "$ALUNO_REF" > /dev/null 2>&1 || echo "$ALUNO_REF"
}

# a Jornada instala o ramo padrao: troca para a ref pedida, se o curso a tem
na_ref() {   # na_ref <curso>
  local d=$CURSOS/$1 ref
  ref=$(ref_de "$1")
  [ -n "$ref" ] || return 0
  [ "$(git -C "$d" symbolic-ref --short HEAD 2>/dev/null)" != "$ref" ] || return 0
  git -C "$d" fetch -q --depth 1 origin "$ref" && git -C "$d" checkout -q -B "$ref" FETCH_HEAD
}

# a ajuda (grep + awk) tem de listar todo alvo documentado no Makefile
ajuda_completa() {   # ajuda_completa <curso>
  local d=$CURSOS/$1 saida alvo faltou=0
  saida=$(m "$1" ajuda 2>&1) || { printf '%s\n' "$saida"; return 1; }
  printf '%s\n' "$saida"
  for alvo in $(cat "$d"/Makefile "$d"/*.mk 2>/dev/null | grep -E '^[a-zA-Z0-9_-]+:.*## ' | cut -d: -f1); do
    printf '%s\n' "$saida" | grep -- "$alvo" > /dev/null || { echo "a ajuda nao lista o alvo $alvo"; faltou=1; }
  done
  return $faltou
}

chamado_como_o_aluno() {   # chamado_como_o_aluno <curso>
  local c=$1
  passo "make cenarios" 0 "Chamados do dia a dia" m "$c" cenarios
  passo "make cenario c=j1" 0 "Chamado j1 aberto" m "$c" cenario c=j1
  passo "make dica c=j1" 0 "dica 1 de 3" m "$c" dica c=j1
  passo "make conferir c=j1 reprova antes de resolver" falha "Ainda não" m "$c" conferir c=j1
  passo "make cenario c=0" 0 "Desfeito" m "$c" cenario c=0
}

# ---------------------------------------------------------- a maquina
secao "a maquina do aluno"
echo "  sistema: $(uname -s) $(uname -r) $(uname -m)"
echo "  bash do make: $(/bin/bash --version | head -1)"
echo "  bash dos scripts: $(bash --version | head -1)"
echo "  make: $(make --version 2>/dev/null | head -1)"
echo "  git: $(git --version 2>/dev/null)"
echo "  python3: $(command -v python3) $(python3 --version 2>&1)"
if command -v docker > /dev/null 2>&1; then
  echo "Há um docker no PATH ($(command -v docker)): esta prova é a da máquina sem Docker."; exit 2
fi

# ---------------------------------------------------------- instalacao
secao "instalacao da Jornada"
APP=$HOME/.local/share/jornada
if [ "${ALUNO_JA_INSTALADO:-}" != 1 ]; then
  # instala o que esta neste checkout (o catalogo.json em prova), nao o do GitHub
  passo "bash install.sh" 0 "Jornada instalada" env JORNADA_REPO="$REPO_APP" bash "$REPO_APP/install.sh" || exit 1
fi
# aqui a Jornada veio de uma pasta (o checkout em prova); o aluno a baixa do GitHub, e a
# etapa 1 de Primeiros passos confere essa origem
case "$(git -C "$APP" remote get-url origin)" in
  /*) git -C "$APP" remote set-url origin "$ORG/jornada_app.git" ;;
esac
passo "jornada --versao" 0 "^jornada " jornada --versao
passo "jornada lista" 0 "jornada_primeiros_passos" jornada lista
passo "jornada doutor" tanto "Docker" jornada doutor
jornada --sem-navegador --porta "$PORTA" > "$TMP/jornada.log" 2>&1 < /dev/null &
PID=$!
codigo=000
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  sleep 1
  [ -s "$HOME/.jornada/token" ] || continue
  codigo=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORTA/?t=$(head -1 "$HOME/.jornada/token")")
  [ "$codigo" = 000 ] || break
done
kill "$PID" 2>/dev/null; wait "$PID" 2>/dev/null; PID=""
case "$codigo" in
  2*|3*) ok "a Jornada abre e responde ($codigo)" ;;
  *) erro "a Jornada nao respondeu ($codigo)"; tail -10 "$TMP/jornada.log" ;;
esac

# os cursos sem Docker sao os que o catalogo instalado marca com docker=false
SEM_DOCKER=$(python3 -c 'import json, sys
for d in json.load(open(sys.argv[1], encoding="utf-8"))["disciplinas"]:
    if d.get("docker") is False:
        print(d["id"])' "$APP/catalogo.json" | tr '\n' ' ')
[ -n "$SEM_DOCKER" ] || erro "o catalogo nao deu nenhum curso sem Docker"

# ---------------------------------------------------------- clones
secao "clone dos cursos"
[ -z "${ALUNO_REF:-}" ] || echo "  ref pedida: $ALUNO_REF (curso que nao a tem fica no ramo padrao)"
for c in $SEM_DOCKER; do
  passo "jornada instalar $c" 0 "" jornada instalar "$c" && passo "$c na ref da prova" 0 "" na_ref "$c"
done
for c in $FAMILIAS; do
  ref=$(ref_de "$c")
  passo "git clone $c (${ref:-ramo padrao})" 0 "" git clone -q ${ref:+--branch "$ref"} "$ORG/$c.git" "$CURSOS/$c"
done

# ---------------------------------------------------------- todos: a ajuda
secao "make ajuda"
for c in $SEM_DOCKER $FAMILIAS; do passo "$c" 0 "" ajuda_completa "$c"; done

# ---------------------------------------------------------- sem Docker, inteiros
for c in $SEM_DOCKER; do
  secao "sem Docker: $c"
  case "$c" in
  jornada_primeiros_passos)
    d=$CURSOS/$c
    passo "make status (antes)" 0 "Próximo passo: a etapa" m $c status
    passo "make conferir e=1 (a Jornada instalada)" 0 "Etapa 1 conferida" m $c conferir e=1
    for e in 2 3 4 5; do passo "make conferir e=$e reprova sem nada feito" falha "ainda não" m $c conferir e=$e; done
    passo "make verificar" 0 "Terreno pronto" m $c verificar
    passo "etapa 2 conferida" 0 "Etapa 2 conferida" m $c conferir e=2
    mkdir -p "$d/meu" && echo "Olá, eu sou um aluno de prova." > "$d/meu/apresentacao.md"
    passo "etapa 3 conferida" 0 "Etapa 3 conferida" m $c conferir e=3
    passo "make saudacao nome=\"Ana Lima\"" 0 "gravado" m $c saudacao nome="Ana Lima"
    passo "etapa 4 conferida" 0 "Etapa 4 conferida" m $c conferir e=4
    git config --global user.name "Aluno de Prova"
    git config --global user.email "aluno@example.com"
    # os comandos do roteiro da etapa 5, na ordem
    (
      mkdir -p "$d/meu/meu-repo" && cd "$d/meu/meu-repo" && git init -q -b main &&
      echo "# Minhas notas da Jornada" > notas.md && git add notas.md && git commit -q -m "Começa as minhas notas" &&
      echo "- Hoje aprendi git status, diff e commit." >> notas.md && git add notas.md &&
      git commit -q -m "Anota o que aprendi" && git init -q --bare ../nuvem.git &&
      git remote add origin ../nuvem.git && git push -q -u origin main
    ) > "$LOG" 2>&1 || { erro "os comandos do roteiro da etapa 5"; tail -10 "$LOG"; }
    passo "etapa 5 conferida" 0 "Etapa 5 conferida" m $c conferir e=5
    passo "make status (depois)" 0 "Trilha concluída" m $c status
    chamado_como_o_aluno $c ;;
  jornada_python_do_zero)
    passo "make verificar" 0 "" m $c verificar
    passo "make status" 0 "" m $c status
    passo "make conferir e=1 reprova sem nada feito" falha "" m $c conferir e=1
    chamado_como_o_aluno $c
    passo "make status (depois do chamado)" 0 "" m $c status ;;
  system_design_banco)
    passo "make verificar" 0 "Tudo certo" m $c verificar
    passo "make equipe nome=equipe-1" 0 "arquivo\(s\) criado" m $c equipe nome=equipe-1
    passo "make conferir nome=equipe-1 lab=1" tanto "equipe-1" m $c conferir nome=equipe-1 lab=1
    passo "verificacoes/autoteste.py" 0 "" python3 "$CURSOS/$c/verificacoes/autoteste.py" ;;
  *)
    passo "make status" tanto "" m "$c" status
    erro "curso sem Docker novo no catalogo, sem roteiro nesta prova" ;;
  esac
done

# ---------------------------------------------------------- familias, sem Docker
# O aluno que ainda nao tem (ou nao abriu) o Docker: cada comando diz o que falta.
for c in $FAMILIAS; do
  secao "sem Docker instalado: $c"
  case "$c" in
    jornada_linux_do_zero)
      passo "make status" 0 "Docker não está respondendo" m $c status
      passo "make cenarios" 0 "Chamados do dia a dia" m $c cenarios
      passo "make subir recusa" falha "Docker não encontrado" m $c subir
      passo "make conferir e=1 recusa" falha "Docker" m $c conferir e=1
      passo "make conferir c=j1 recusa" falha "j1" m $c conferir c=j1 ;;
    jornada_dados_spark)
      passo "make verificar avisa" tanto "Docker não respondeu" m $c verificar
      passo "make status recusa" falha "Docker não está respondendo" m $c status
      passo "make conferir e=1 recusa" falha "make subir" m $c conferir e=1 ;;
    *)
      passo "make verificar avisa" tanto "Docker" m $c verificar
      passo "make status recusa" falha "Docker n.{1,3}o est" m $c status
      passo "make conferir e=1 recusa" falha "Docker n.{1,3}o est" m $c conferir e=1
      passo "make conferir c=j1 recusa" falha "Docker n.{1,3}o est" m $c conferir c=j1 ;;
  esac
done

# ---------------------------------------------------------- familias, scripts do host
# Com um docker de mentira: prova o make, o sed, o awk e o bash que rodam na
# maquina do aluno em volta dos containers. Nao prova o laboratorio.
mkdir -p "$TMP/mentira"
cp "$REPO_APP/tests/aluno_windows/docker_de_mentira.sh" "$TMP/mentira/docker" && chmod +x "$TMP/mentira/docker"
PATH_SEM_DOCKER=$PATH
export PATH="$TMP/mentira:$PATH"
export STUB_LOG=$TMP/docker.chamadas
env_com_a_versao() {   # o .env (e a trava, se o subir a grava) tem a versao do liga.versao
  local d=$CURSOS/$1 par
  for par in $(grep -E '^(FAMILIA|MOMENTO)=' "$d/liga.versao"); do
    grep -x "$par" "$d/.env" > /dev/null || { echo "o .env nao tem $par"; return 1; }
    ! grep -E '^subir:.*liga\.lock' "$d/Makefile" > /dev/null ||
      grep -x "$par" "$d/.liga.lock" > /dev/null || { echo "o .liga.lock nao tem $par"; return 1; }
  done
}
# o diagnostico despeja o que achar (inclusive "nao existe"): vale so a saida dele
calado() { "$@" > /dev/null 2>&1; }
passwd_do_spark() {   # passwd.sh: UID 1000 usa o versionado; outro UID gera o local
  [ "$(id -u)" = 1000 ] && return 0
  grep -x "ligarun:x:$(id -u):$(id -g)::/tmp:/bin/bash" "$CURSOS/jornada_dados_spark/ferramentas/.passwd.local"
}
for c in $FAMILIAS; do
  secao "scripts do host (docker de mentira): $c"
  : > "$STUB_LOG"
  [ "$c" = jornada_linux_do_zero ] || passo "make verificar" 0 "" m $c verificar
  passo "make subir" 0 "" m $c subir
  passo "liga-env: .env e .liga.lock" 0 "" env_com_a_versao $c
  passo "make status" 0 "" m $c status
  if [ "$c" = jornada_linux_do_zero ]; then
    passo "make cenario c=j1" 0 "Chamado j1 aberto" m $c cenario c=j1
    passo "make dica c=j1" 0 "dica 1 de 3" m $c dica c=j1
    passo "make cenario c=0" 0 "Desfeito" m $c cenario c=0
    passo "make conferir e=1 (laboratorio vazio reprova)" falha "ainda não" m $c conferir e=1
  else
    passo "make conferir e=1" 0 "" m $c conferir e=1
    passo "make cenarios" 0 "" m $c cenarios
    passo "make diagnostico" 0 "" calado m $c diagnostico
  fi
  [ "$c" != jornada_dados_spark ] || passo "passwd.sh com o UID $(id -u)" 0 "" passwd_do_spark
  passo "os scripts chegaram ao container" 0 "exec" cat "$STUB_LOG"
done
export PATH="$PATH_SEM_DOCKER"

echo
if [ "$FALHAS" -gt 0 ]; then
  echo "RESUMO: $FALHAS falha(s)$RESUMO"
  exit 1
fi
echo "RESUMO: tudo passou."
