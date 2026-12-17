@echo off
rem Instalator ZenBridge: uruchamia Install-ZenBridge.ps1 bez zmiany polityki wykonywania na stale (tylko dla tego procesu).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-ZenBridge.ps1" %*
if errorlevel 1 ( echo. & echo Instalacja nie powiodla sie. & pause & exit /b 1 )
echo. & pause
