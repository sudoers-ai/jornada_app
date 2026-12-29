#!/bin/sh
# Leva as imagens Docker dos cursos da Jornada num pendrive ou pela rede local.
#
#   sh levar_imagens.sh listar   CURSO...            mostra as imagens (nao baixa nada)
#   sh levar_imagens.sh salvar   PASTA CURSO...      professor: grava as imagens na PASTA
#   sh levar_imagens.sh carregar [PASTA]             aluno: carrega as imagens da PASTA
#
# CURSO e o nome (jornada_dados_rag), procurado em ~/jornada e na pasta atual, ou o
# caminho da pasta do curso. Este script nao apaga nem sobrescreve imagem ou arquivo seu.
set -eu

morre() { echo "ERRO: $*" >&2; exit 1; }
uso() { sed -n '2,11p' "$0"; exit 1; }

precisa_docker() {
  command -v docker >/dev/null 2>&1 || morre "o Docker nao foi encontrado."
  docker info >/dev/null 2>&1 || morre "o Docker nao esta respondendo. Ele esta aberto?"
}

pasta_do_curso() {
  for p in "$1" "${JORNADA_DIR:-$HOME/jornada}/$1" "./$1"; do
    if [ -d "$p" ]; then (cd "$p" && pwd); return 0; fi
  done
  return 1
}

# Imagens de UM curso: as que se baixam, mais a base das que sao montadas no computador.
imagens_do_curso() (
  cd "$1"
  yaml=$(docker compose --profile '*' config) || exit 1
  familia=$(sed -n 's/^FAMILIA=//p' liga.versao 2>/dev/null | head -n 1)
  printf '%s\n' "$yaml" | awk '
    function fim() {
      if (montada) { if (contexto != "") print "BASE " contexto "/" (receita == "" ? "Dockerfile" : receita) }
      else if (imagem != "" && !nunca) print "IMG " imagem
      imagem = ""; contexto = ""; receita = ""; montada = 0; nunca = 0
    }
    /^[^ ]/                          { fim(); servicos = ($0 == "services:"); next }
    !servicos                        { next }
    /^  [^ ]/                        { fim(); next }
    /^    image: /                   { imagem = $2 }
    /^    build:/                    { montada = 1 }
    /^    pull_policy: never/        { nunca = 1 }
    montada && /^      context: /    { contexto = substr($0, index($0, ": ") + 2) }
    montada && /^      dockerfile: / { receita = substr($0, index($0, ": ") + 2) }
    END { fim() }
  ' | while read -r tipo valor; do
    if [ "$tipo" = IMG ]; then
      printf '%s\n' "$valor"
    elif [ -f "$valor" ]; then
      awk '$1 == "FROM" { print ($2 ~ /^--/ ? $3 : $2) }' "$valor" |
        sed "s/\${FAMILIA}/${familia:-2027.1}/g" | grep ':' || true
    fi
  done | sed -e 's#^docker\.io/##' -e 's#^library/##' |
    # imagens feitas pelo proprio curso nao existem em registro nenhum
    grep -v -e '^jornada_[a-z_]*/' -e '^liga_sudoers/' || true
)

# Deixa em $LISTA as imagens de todos os cursos pedidos, sem repetir.
montar_lista() {
  [ $# -gt 0 ] || uso
  LISTA=""
  for curso in "$@"; do
    dir=$(pasta_do_curso "$curso") ||
      morre "nao achei o curso '$curso'. Baixe com: git clone https://github.com/sudoers-ai/$curso.git ~/jornada/$curso"
    if [ ! -f "$dir/docker-compose.yml" ]; then echo "$curso nao usa imagens (sem docker-compose.yml)." >&2; continue; fi
    echo "Lendo $dir" >&2
    imagens=$(imagens_do_curso "$dir") || morre "o docker compose nao conseguiu ler $dir"
    [ -n "$imagens" ] || echo "  (nenhuma imagem para baixar)" >&2
    LISTA="$LISTA
$imagens"
  done
  LISTA=$(printf '%s\n' "$LISTA" | sed '/^$/d' | sort -u)
  [ -n "$LISTA" ] || morre "os cursos pedidos nao tem imagem para levar."
}

soma() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"
  elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1"
  else return 1; fi
}

salvar() {
  [ $# -ge 2 ] || uso
  destino=$1; shift
  precisa_docker
  mkdir -p "$destino" || morre "nao consigo criar $destino. Nada foi baixado."
  # grava um arquivo de prova antes de baixar qualquer coisa (e remove so ele)
  prova=$(mktemp "$destino/.prova-escrita.XXXXXX" 2>/dev/null) ||
    morre "nao consigo gravar em $destino. Nada foi baixado."
  echo ok > "$prova" || morre "nao consigo gravar em $destino. Nada foi baixado."
  rm -f "$prova"
  case "$(df -PT "$destino" 2>/dev/null | awk 'NR==2 {print $2}')" in
    vfat|msdos) morre "o pendrive esta em FAT32, que nao aceita arquivo com mais de 4 GB. Use um em exFAT ou NTFS." ;;
  esac
  arq=$(docker version -f '{{.Server.Arch}}')
  tar="$destino/jornada-imagens-$arq.tar"
  [ ! -e "$tar" ] || morre "$tar ja existe. Escolha outra pasta (nao sobrescrevo)."
  montar_lista "$@"

  total=0
  for i in $LISTA; do
    if ! docker image inspect "$i" >/dev/null 2>&1; then
      echo "Baixando $i"
      docker pull "$i" || morre "nao consegui baixar $i. Nada foi gravado."
    fi
    tam=$(docker image inspect -f '{{.Size}}' "$i")
    total=$((total + tam / 1048576))
  done
  livre=$(df -Pk "$destino" | awk 'NR==2 {print int($4 / 1024)}')
  echo "Imagens: ate $total MB. Espaco livre no destino: $livre MB."
  [ "$livre" -ge "$total" ] || echo "AVISO: pode faltar espaco."

  echo "Gravando $tar (pode levar varios minutos, sem mostrar nada)..."
  # shellcheck disable=SC2086
  docker save -o "$tar" $LISTA || morre "o docker save falhou. Nada foi apagado."
  chmod 644 "$tar" 2>/dev/null || true
  printf '%s\n' "$LISTA" > "$destino/jornada-imagens-$arq.lista"
  ( cd "$destino" && soma "jornada-imagens-$arq.tar" > "jornada-imagens-$arq.sha256" ) || true
  [ -e "$destino/levar_imagens.sh" ] || cp "$0" "$destino/levar_imagens.sh"
  echo "Pronto. Entregue a pasta $destino. No computador do aluno: sh levar_imagens.sh carregar"
}

carregar() {
  origem=${1:-$(cd "$(dirname "$0")" && pwd)}
  precisa_docker
  arq=$(docker version -f '{{.Server.Arch}}')
  nome="jornada-imagens-$arq"
  [ -f "$origem/$nome.tar" ] ||
    morre "nao ha $nome.tar em $origem. Este computador e $arq; o pacote precisa ser feito para ele."
  [ -s "$origem/$nome.lista" ] ||
    morre "falta o arquivo $nome.lista em $origem. Copie a pasta inteira."
  if [ -f "$origem/$nome.sha256" ]; then
    echo "Conferindo o arquivo..."
    esperado=$(awk '{print $1}' "$origem/$nome.sha256")
    obtido=$(cd "$origem" && soma "$nome.tar" | awk '{print $1}') || obtido=""
    [ -z "$obtido" ] || [ "$obtido" = "$esperado" ] ||
      morre "o arquivo veio incompleto ou corrompido. Copie de novo."
  fi
  echo "Carregando as imagens (pode levar varios minutos)..."
  docker load -i "$origem/$nome.tar" || morre "o docker load falhou."
  falta=0
  while read -r i; do
    docker image inspect "$i" >/dev/null 2>&1 || { echo "  faltou: $i"; falta=1; }
  done < "$origem/$nome.lista"
  [ "$falta" = 0 ] || morre "nem todas as imagens entraram."
  echo "Pronto. Agora, na pasta do curso, NAO rode 'make instalar': rode direto 'make subir'."
}

[ $# -gt 0 ] || uso
acao=$1; shift
case "$acao" in
  listar)   precisa_docker; montar_lista "$@"; printf '%s\n' "$LISTA" ;;
  salvar)   salvar "$@" ;;
  carregar) carregar "$@" ;;
  *)        uso ;;
esac
