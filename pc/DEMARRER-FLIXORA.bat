@echo off
chcp 65001 >nul
title FLIXORA - serveur
cd /d "%~dp0"

rem --- Python (installé tout seul s'il manque)
set PY=
set PYW=
where py >nul 2>nul && (set PY=py -3& set PYW=pyw -3)
if not defined PY where python >nul 2>nul && (set PY=python& set PYW=pythonw)
if not defined PY (
  echo Installation de Python, patiente...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo Python est installe. Ferme cette fenetre et relance DEMARRER-FLIXORA.bat
  pause
  exit /b
)

rem --- 1) FLIXORA PC en mode serveur (caché : pas besoin de téléphone)
echo Demarrage du serveur FLIXORA...
start "" %PYW% FLIXORA_PC.pyw --sans-fenetre
timeout /t 6 /nobreak >nul

rem --- démarre tout seul avec Windows (une seule fois)
if not exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\FLIXORA serveur.lnk" (
  powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\FLIXORA serveur.lnk');$s.TargetPath='%~dp0DEMARRER-FLIXORA.bat';$s.WorkingDirectory='%~dp0';$s.WindowStyle=7;$s.Save()" >nul 2>nul
)

rem --- 2) le pont : met FLIXORA sur le site pour tout le monde
:boucle
%PY% pont.py
if "%ERRORLEVEL%"=="42" goto boucle
echo.
echo FLIXORA web s'est arrete.
pause
