@echo off
REM Asegura SQL Server encendido antes de abrir SSMS
sc query MSSQLSERVER | find "RUNNING" >nul
if errorlevel 1 (
  echo Encendiendo SQL Server... ACEPTA la ventana de permisos (boton Si).
  powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -Wait -ArgumentList '/c net start MSSQLSERVER'"
)
start "" "D:\Programas\SSMS 22\Common7\IDE\SSMS.exe" -S localhost -d AgenciaRenacer -E
