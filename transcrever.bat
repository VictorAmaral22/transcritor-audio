@echo off
chcp 65001 >nul
set "PASTA=%~dp0"

if not exist "%PASTA%.venv\Scripts\python.exe" (
    echo O transcritor ainda nao foi instalado. Rode o instalar.bat primeiro.
    pause
    exit /b 1
)

if "%~1"=="" (
    echo Arraste um ou mais arquivos de audio ^(ou uma pasta^) para cima deste arquivo.
    echo Ou use no terminal:  transcrever.bat arquivo.mp3 --formatos txt,srt
    echo.
    "%PASTA%.venv\Scripts\python.exe" "%PASTA%transcrever.py" --help
    pause
    exit /b 0
)

"%PASTA%.venv\Scripts\python.exe" "%PASTA%transcrever.py" %*
echo.
pause
