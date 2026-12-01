#!/usr/bin/env bash
# Instala a Jornada em ~/.local/share/jornada e cria o comando `jornada`.
# Rodar de novo atualiza. Nao usa sudo e nao instala pacote nenhum.
set -euo pipefail

REPO="${JORNADA_REPO:-https://github.com/sudoers-ai/jornada_app.git}"
DESTINO="${JORNADA_APP:-$HOME/.local/share/jornada}"
BIN="$HOME/.local/bin"

falta() { echo "jornada: falta instalar $1. $2" >&2; exit 1; }

case "$(uname -s)" in
  Linux|Darwin) ;;
  *) echo "jornada: no Windows, rode isto no terminal do Ubuntu (WSL2)." >&2; exit 1 ;;
esac
command -v git >/dev/null || falta git "No Ubuntu: sudo apt install git"
command -v python3 >/dev/null || falta python3 "No Ubuntu: sudo apt install python3"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' || falta "Python 3.8 ou mais novo" ""

if [ -d "$DESTINO/.git" ]; then
  git -C "$DESTINO" pull --ff-only
else
  mkdir -p "$(dirname "$DESTINO")"
  git clone --depth 1 "$REPO" "$DESTINO"
fi

mkdir -p "$BIN"
cat > "$BIN/jornada" <<EOF
#!/usr/bin/env bash
PYTHONPATH="$DESTINO" exec python3 -m jornada "\$@"
EOF
chmod +x "$BIN/jornada"

echo
echo "  Jornada instalada."
case ":$PATH:" in
  *":$BIN:"*) echo "  Para abrir: jornada" ;;
  *) echo "  Para abrir: $BIN/jornada"
     echo "  (para usar so \`jornada\`, feche e abra o terminal; se nao funcionar, ponha $BIN no seu PATH)" ;;
esac
echo
