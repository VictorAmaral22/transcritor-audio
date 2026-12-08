#!/usr/bin/env bash
PASTA="$(cd "$(dirname "$0")" && pwd)"
if [ ! -x "$PASTA/.venv/bin/python" ]; then
    echo "O transcritor ainda não foi instalado. Rode ./instalar.sh primeiro."
    exit 1
fi
exec "$PASTA/.venv/bin/python" "$PASTA/transcrever.py" "$@"
