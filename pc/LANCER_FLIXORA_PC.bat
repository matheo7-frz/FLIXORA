@echo off
cd /d "%~dp0"
where pythonw >NUL 2>NUL
if errorlevel 1 (
  echo Python n'est pas installe. Installe-le depuis python.org
  echo et coche "Add Python to PATH" pendant l'installation.
  start https://www.python.org/downloads/
  pause
  exit /b
)
start "" pythonw "%~dp0FLIXORA_PC.pyw"
