@echo off
title Agencia Renacer - Lanzador
echo ============================================================
echo    AGENCIA RENACER  -  Iniciando el sistema
echo ============================================================
echo.

REM --- 1) Encender SQL Server si esta apagado ---
sc query MSSQLSERVER | find "RUNNING" >nul
if errorlevel 1 (
  echo [1/3] Encendiendo SQL Server...
  echo       ACEPTA la ventana de permisos de Windows ^(boton Si^).
  powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -Wait -ArgumentList '/c net start MSSQLSERVER'"
) else (
  echo [1/3] SQL Server ya estaba encendido.
)
echo.

REM --- 2) Arrancar la aplicacion web en su propia ventana ---
echo [2/3] Iniciando la aplicacion web...
cd /d "D:\repositorios\pruebas\AED Proyecto\Agencia Renacer"
start "Agencia Renacer - SERVIDOR (no cerrar)" cmd /k "venv\Scripts\python.exe run.py"
echo.

REM --- 3) Esperar a que el servidor responda y abrir el navegador ---
echo [3/3] Esperando a que el servidor este listo...
powershell -NoProfile -Command "$u='http://127.0.0.1:5000/auth/login'; for($i=0;$i -lt 40;$i++){ try{ if((Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200){ exit 0 } }catch{}; Start-Sleep -Milliseconds 500 }; exit 1"

set "OPERA=C:\Users\claud\AppData\Local\Programs\Opera GX\opera.exe"
if exist "%OPERA%" (
  start "" "%OPERA%" http://127.0.0.1:5000/auth/login
) else (
  start "" http://127.0.0.1:5000/auth/login
)

echo.
echo ============================================================
echo    LISTO. El sistema esta corriendo.
echo.
echo    Usuario:  admin      Contrasena:  admin123
echo.
echo    - NO cierres la ventana negra del SERVIDOR durante la
echo      defensa (es la que mantiene la pagina encendida).
echo    - Al terminar: cierra esa ventana y ejecuta
echo      "Apagar SQL Server.bat".
echo ============================================================
timeout /t 8 >nul
