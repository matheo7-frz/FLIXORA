@echo off
chcp 65001 >nul
title FLIXORA - serveur (fait par math_0235)
cd /d "%~dp0"

set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python n'est pas installe sur ce PC. Installation automatique...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo C'est fait. Ferme cette fenetre et relance LANCER-FLIXORA.bat
  pause
  exit /b
)

where ffmpeg >nul 2>nul || (
  echo Installation de ffmpeg pour les images automatiques des videos (une seule fois^)...
  winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements >nul 2>nul
)

set PREMIER=1
:boucle
if "%PREMIER%"=="1" (%PY% serveur.py) else (%PY% serveur.py --sans-navigateur)
set CODE=%ERRORLEVEL%
set PREMIER=0
if "%CODE%"=="42" goto boucle
echo.
echo Flixora s'est arrete.
pause
