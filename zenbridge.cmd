@echo off
rem ZenBridge: jeden program. Bez argumentow otwiera GUI w przegladarce; "serve" i "stdio" to tryby dla agentow AI.
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%runtime\python\python.exe"
if not exist "%PY%" set "PY=%ROOT%build\tools\python\python.exe"
if not exist "%PY%" set "PY=python"
if not exist "%SystemRoot%\System32\msvcp140.dll" echo Brak bibliotek Microsoft Visual C++ x64. Zainstaluj: https://aka.ms/vs/17/release/vc_redist.x64.exe 1>&2
set "PYTHONPATH=%ROOT%src\app"
set "PYTHONIOENCODING=utf-8"
"%PY%" -m zenbridge %*
exit /b %ERRORLEVEL%
