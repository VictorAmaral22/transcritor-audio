@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Instalando o Transcritor de Audio ===
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado.
    echo Instale em https://www.python.org/downloads/ e marque a opcao
    echo "Add python.exe to PATH" durante a instalacao. Depois rode este arquivo de novo.
    pause
    exit /b 1
)

if not exist ".venv" (
    echo Criando ambiente virtual...
    python -m venv .venv || goto erro
)

echo Instalando dependencias (pode levar alguns minutos)...
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto erro
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto erro

echo.
echo === Instalacao concluida! ===
echo Para transcrever, arraste um arquivo de audio (ou uma pasta) para cima do
echo arquivo transcrever.bat, ou leia o LEIAME.md para mais opcoes.
pause
exit /b 0

:erro
echo.
echo Ocorreu um erro na instalacao. Veja a mensagem acima.
pause
exit /b 1
