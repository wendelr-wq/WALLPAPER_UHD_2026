@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

set "NO_PAUSE=0"
if /I "%~1"=="--no-pause" set "NO_PAUSE=1"

set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"

set "VENV_PYTHON=%APP_DIR%\.venv\Scripts\python.exe"
set "ICON_FILE=%APP_DIR%\app_icon.ico"
set "ICON_SCRIPT=%APP_DIR%\create_icon.py"

echo ==================================================
echo   UHDPaper - Criando Atalho na Area de Trabalho
echo ==================================================
echo.

if not exist "%ICON_FILE%" (
    if not exist "%ICON_SCRIPT%" (
        echo [ERRO] Script create_icon.py nao encontrado em:
        echo        "%ICON_SCRIPT%"
        if "%NO_PAUSE%"=="0" pause
        exit /b 1
    )

    echo Gerando app_icon.ico...
    if exist "%VENV_PYTHON%" (
        "%VENV_PYTHON%" "%ICON_SCRIPT%"
    ) else (
        python "%ICON_SCRIPT%"
    )
    if errorlevel 1 (
        echo [ERRO] Falha ao gerar app_icon.ico.
        if "%NO_PAUSE%"=="0" pause
        exit /b 1
    )
)

set "UHD_APP_DIR=%APP_DIR%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); $appDir = $env:UHD_APP_DIR; $desktop = [Environment]::GetFolderPath('Desktop'); if (-not $desktop -or -not (Test-Path $desktop)) { throw 'Pasta Desktop nao encontrada.' }; $lnk = Join-Path $desktop 'UHDPaper Downloader.lnk'; $ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut($lnk); $sc.TargetPath = Join-Path $env:SystemRoot 'System32\cmd.exe'; $sc.Arguments = ('/c call ' + [char]34 + (Join-Path $appDir 'executar.bat') + [char]34); $sc.WorkingDirectory = $appDir; $sc.IconLocation = (Join-Path $appDir 'app_icon.ico') + ',0'; $sc.Description = 'UHDPaper Wallpaper Downloader'; $sc.Save(); Write-Output ('Atalho criado em: ' + $lnk)"
if errorlevel 1 (
    echo.
    echo [ERRO] Nao foi possivel criar o atalho na Area de Trabalho.
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)

echo.
echo Dica: clique com o botao direito no atalho e escolha
echo "Fixar na barra de tarefas" para fixa-lo permanentemente.
echo.
if "%NO_PAUSE%"=="0" pause
exit /b 0
