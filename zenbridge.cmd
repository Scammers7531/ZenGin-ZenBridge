@echo off
rem ZenBridge: jeden program. Bez argumentow otwiera GUI w przegladarce; "serve" i "stdio" to tryby dla agentow AI.
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%runtime\python\python.exe"
if not exist "%PY%" set "PY=%ROOT%build\tools\python\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONPATH=%ROOT%src\app"
set "PYTHONIOENCODING=utf-8"
"%PY%" -m zenbridge %*
exit /b %ERRORLEVEL%
