@echo off
rem ======================================================================
rem  Certus - abre la interfaz grafica con doble clic
rem  1. Arranca un servidor local con Python (solo accesible desde este PC)
rem  2. Abre la interfaz en el navegador
rem  Para cerrar Certus, cierra esta ventana.
rem ======================================================================
title Certus - interfaz grafica
cd /d "%~dp0"

rem --- Buscar Python ---------------------------------------------------
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py"
if not defined PY (
    echo No se ha encontrado Python. Instalalo desde https://www.python.org y vuelve a intentarlo.
    pause
    exit /b 1
)

rem --- Elegir un puerto libre (8000, 8001, ...) ------------------------
set PUERTO=8000
:buscar_puerto
netstat -ano | findstr /r /c:"127.0.0.1:%PUERTO% .*LISTENING" /c:"0.0.0.0:%PUERTO% .*LISTENING" >nul
if not errorlevel 1 (
    set /a PUERTO+=1
    goto buscar_puerto
)

set "URL=http://localhost:%PUERTO%/interfaz/interfaz.html"

echo.
echo   CERTUS - Gestor de credenciales cifrado
echo   ---------------------------------------
echo   Abriendo %URL%
echo.
echo   Deja esta ventana abierta mientras uses la interfaz.
echo   Para cerrar Certus, cierra esta ventana o pulsa Ctrl+C.
echo.

rem Abre el navegador cuando el servidor ya este escuchando (2 segundos)
start "" /min cmd /c "timeout /t 2 /nobreak >nul & start %URL%"

rem --bind 127.0.0.1: el servidor solo acepta conexiones de este mismo equipo
%PY% -m http.server %PUERTO% --bind 127.0.0.1
