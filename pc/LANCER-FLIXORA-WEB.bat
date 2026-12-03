@echo off
chcp 65001 >nul
title FLIXORA web
cd /d "%~dp0"

set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python n'est pas installe. Installation automatique...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo C'est fait. Ferme cette fenetre et relance LANCER-FLIXORA-WEB.bat
  pause
  exit /b
)

:boucle
%PY% pont.py
if "%ERRORLEVEL%"=="42" goto boucle
echo.
echo FLIXORA web s'est arrete.
pause
