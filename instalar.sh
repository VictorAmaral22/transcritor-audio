#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "=== Instalando o Transcritor de Áudio ==="

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 não encontrado. Instale em https://www.python.org/downloads/"
    echo "(no macOS também dá para usar: brew install python)"
    exit 1
fi

if [ ! -d .venv ]; then
    echo "Criando ambiente virtual..."
    python3 -m venv .venv
fi

echo "Instalando dependências (pode levar alguns minutos)..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

chmod +x transcrever.sh
echo
echo "=== Instalação concluída! ==="
echo "Use:  ./transcrever.sh caminho/do/audio.mp3"
