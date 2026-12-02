@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Uso: iniciar.bat [porta]   (padrao 8000; use outra porta se a outra conta ja estiver com o app aberto)
set PORT=%1
if "%PORT%"=="" set PORT=8000

if not exist .venv\Scripts\python.exe (
  echo Ambiente nao encontrado. Rode o instalar.bat primeiro.
  pause & exit /b 1
)

tasklist /fi "imagename eq rekordbox.exe" 2>nul | find /i "rekordbox.exe" >nul && echo Aviso: o Rekordbox esta aberto; o app le uma COPIA do banco, mas feche-o antes de recarregar a biblioteca se der erro.

start "" /b cmd /c "timeout /t 4 /nobreak >nul & start http://127.0.0.1:%PORT%"
echo DJ Assistant em http://127.0.0.1:%PORT%  (feche esta janela para encerrar)
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port %PORT%
pause
