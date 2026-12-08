@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

set "NO_PAUSE=0"
if /I "%~1"=="--no-pause" set "NO_PAUSE=1"

set "VENV_DIR=%~dp0.venv"
set "VENV_PYTHON=%VENV_DIR%\Scripts\python.exe"
set "REQ_FILE=%~dp0requirements.txt"

echo ==================================================
echo   UHDPaper Wallpaper Downloader - Instalacao
echo ==================================================
echo.

echo [1/5] Verificando instalacao do Python 3.10+...
set "PYTHON_CMD="
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=python"

if not defined PYTHON_CMD (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)

if not defined PYTHON_CMD (
    echo [ERRO] Python 3.10 ou superior nao encontrado no sistema.
    echo.
    echo Baixe e instale em: https://www.python.org/downloads/
    echo Durante a instalacao, marque a opcao "Add Python to PATH".
    echo.
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)

for /f "delims=" %%V in ('%PYTHON_CMD% -c "import sys; print(sys.version.split()[0])"') do set "PY_VER=%%V"
echo     Python %PY_VER% encontrado (%PYTHON_CMD%).

if not exist "%REQ_FILE%" (
    echo [ERRO] Arquivo requirements.txt nao encontrado em:
    echo        "%REQ_FILE%"
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)

echo.
echo [2/5] Configurando ambiente virtual (.venv)...
if exist "%VENV_PYTHON%" (
    echo     Ambiente virtual ja existe e sera atualizado.
) else (
    %PYTHON_CMD% -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo [ERRO] Falha ao criar o ambiente virtual em "%VENV_DIR%".
        if "%NO_PAUSE%"=="0" pause
        exit /b 1
    )
    if not exist "%VENV_PYTHON%" (
        echo [ERRO] O interpretador "%VENV_PYTHON%" nao foi criado corretamente.
        if "%NO_PAUSE%"=="0" pause
        exit /b 1
    )
    echo     Ambiente virtual criado com sucesso.
)

echo.
echo [3/5] Atualizando pip no ambiente virtual...
"%VENV_PYTHON%" -m pip install --upgrade pip
if errorlevel 1 (
    echo [AVISO] Nao foi possivel atualizar o pip. Continuando com a versao atual...
)

echo.
echo [4/5] Instalando dependencias de requirements.txt...
"%VENV_PYTHON%" -m pip install -r "%REQ_FILE%"
if errorlevel 1 (
    echo.
    echo [ERRO] Falha ao instalar as dependencias do projeto.
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)

echo.
echo [5/5] Verificando dependencias instaladas...
"%VENV_PYTHON%" -c "import requests, bs4, PIL"
if errorlevel 1 (
    echo [ERRO] Falha ao importar requests, bs4 ou Pillow no ambiente virtual.
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)

echo.
echo ==================================================
echo   Instalacao concluida com sucesso!
echo   Execute "executar.bat" para iniciar o programa.
echo ==================================================
echo.
if "%NO_PAUSE%"=="0" pause
exit /b 0
