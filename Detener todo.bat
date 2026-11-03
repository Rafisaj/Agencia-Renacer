@echo off
title Agencia Renacer - Detener
echo Deteniendo la aplicacion web...
taskkill /FI "WINDOWTITLE eq Agencia Renacer - SERVIDOR*" /T /F >nul 2>&1
echo Apagando SQL Server... ACEPTA la ventana de permisos (boton Si).
powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -Wait -ArgumentList '/c net stop MSSQLSERVER'"
echo.
echo Listo. Todo quedo apagado (no consume recursos).
timeout /t 4 >nul
