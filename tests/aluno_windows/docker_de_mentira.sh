#!/bin/sh
# Docker de mentira, so para o aluno.sh: o runner de Windows do GitHub nao roda
# containers Linux. Ele registra cada chamada em $STUB_LOG e responde "tudo
# saudavel", para os scripts do curso que rodam na maquina do aluno (make,
# esperar, status, conferir, verificar) irem ate o fim. Nada roda em container:
# isto NAO prova o laboratorio.
printf '%s\n' "$*" >> "${STUB_LOG:?}"
case "$*" in
  "--version")              echo "Docker version 27.0.0, build 0000000" ;;
  "compose version --short") echo "2.29.0" ;;
  "compose version")        echo "Docker Compose version v2.29.0" ;;
  "compose config"*)        echo "name: simulado" ;;
  info*MemTotal*)           echo 8589934592 ;;
  inspect*"}}/{{"*)         echo "running/healthy" ;;
  inspect*)                 echo "healthy" ;;
esac
exit 0
