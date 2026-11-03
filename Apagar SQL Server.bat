@echo off
echo Apagando SQL Server... acepta la ventana de permisos.
powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -Wait -ArgumentList '/c net stop MSSQLSERVER'"
