@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title GestionPro - Demarrage
echo ============================================
echo   GestionPro - Facturation ^& Gestion Stock
echo ============================================
echo.
echo Dossier de travail : %cd%
echo.

REM --- Detection de Python (python, sinon py) ---
set PYCMD=
where python >nul 2>nul
if %errorlevel%==0 (
    set PYCMD=python
) else (
    where py >nul 2>nul
    if !errorlevel!==0 (
        set PYCMD=py
    )
)

if "%PYCMD%"=="" (
    echo [ERREUR] Python n'est pas installe ou pas accessible dans le PATH.
    echo.
    echo Solution : installez Python depuis https://www.python.org/downloads/
    echo IMPORTANT : lors de l'installation, cochez la case "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

echo Python detecte : %PYCMD%
%PYCMD% --version

REM --- Creation / verification de l'environnement virtuel ---
if not exist venv\Scripts\python.exe (
    echo.
    echo [Premiere installation] Creation de l'environnement virtuel...
    %PYCMD% -m venv venv
    if not exist venv\Scripts\python.exe (
        echo [ERREUR] Impossible de creer l'environnement virtuel.
        echo Verifiez que Python est correctement installe.
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat
if errorlevel 1 (
    echo [ERREUR] Impossible d'activer l'environnement virtuel.
    pause
    exit /b 1
)

REM --- Installation des dependances si besoin ---
venv\Scripts\python.exe -c "import flask" >nul 2>nul
if errorlevel 1 (
    echo.
    echo Installation des dependances (peut prendre 1-2 minutes)...
    venv\Scripts\python.exe -m pip install --upgrade pip >nul
    venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [ERREUR] L'installation des dependances a echoue.
        echo Verifiez votre connexion internet et reessayez.
        pause
        exit /b 1
    )
)

echo.
echo ============================================
echo Demarrage du serveur local...
echo Adresse : http://127.0.0.1:5000
echo Identifiant admin par defaut : Admin / Admin123
echo (a changer immediatement depuis "Mon profil" une fois connecte)
echo.
echo Pour arreter le serveur : fermez cette fenetre ou Ctrl+C
echo ============================================
echo.

start "" http://127.0.0.1:5000
venv\Scripts\python.exe run.py

echo.
echo Le serveur s'est arrete. Consultez les messages ci-dessus en cas d'erreur.
pause
