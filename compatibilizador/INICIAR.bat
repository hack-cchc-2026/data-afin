@echo off
rem Levanta el sitio y su enlace publico. Deja esta ventana abierta.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1"
pause
