@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === DJ Assistant: instalacao (rode uma vez por usuario do Windows) ===

set PY=
py -3.13 --version >nul 2>nul && set PY=py -3.13
if not defined PY ( python --version 2>nul | findstr /b "Python 3.13" >nul && set PY=python )
if not defined PY (
  echo.
  echo Python 3.13 nao encontrado. Instale em https://www.python.org/downloads/ ^(marque "Add python.exe to PATH"^)
  echo e rode este arquivo de novo.
  pause & exit /b 1
)

if exist .venv rmdir /s /q .venv
%PY% -m venv .venv || ( echo Falha ao criar o ambiente. & pause & exit /b 1 )
.venv\Scripts\python -m pip install --upgrade pip >nul
.venv\Scripts\python -m pip install -r requirements-lock.txt || ( echo Falha ao instalar as dependencias. & pause & exit /b 1 )

where ffmpeg >nul 2>nul || echo AVISO: ffmpeg nao encontrado. Arquivos .m4a podem nao ser analisados. Instale com: winget install Gyan.FFmpeg

echo.
echo Pronto. Use o iniciar.bat para abrir o app.
pause
