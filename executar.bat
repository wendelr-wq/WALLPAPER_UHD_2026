@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
title UHDPaper Wallpaper Downloader

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "VENV_PYTHON=%~dp0.venv\Scripts\python.exe"
set "APP_SCRIPT=%~dp0downloader.py"

if not exist "%VENV_PYTHON%" (
    echo Ambiente virtual .venv nao encontrado.
    echo Iniciando instalacao automatica via instalar.bat...
    echo.
    call "%~dp0instalar.bat" --no-pause
    if errorlevel 1 (
        echo.
        echo [ERRO] A instalacao automatica falhou.
        pause
        exit /b 1
    )
    if not exist "%VENV_PYTHON%" (
        echo.
        echo [ERRO] Ambiente virtual nao encontrado apos a instalacao.
        pause
        exit /b 1
    )
)

if not exist "%APP_SCRIPT%" (
    echo [ERRO] Arquivo principal nao encontrado:
    echo        "%APP_SCRIPT%"
    pause
    exit /b 1
)

"%VENV_PYTHON%" "%APP_SCRIPT%" %*
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [ERRO] O programa encerrou com codigo de erro %EXIT_CODE%.
    pause
)

exit /b %EXIT_CODE%
