@echo off
rem Instala o spdf para este usuario: copia a pasta "programa" para
rem %LOCALAPPDATA%\Programs\spdf e acrescenta essa pasta ao PATH do usuario.
rem Sem administrador. Veja LEIA-ME.txt.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0spdf-path.ps1" -Install
set "SPDF_CODE=%ERRORLEVEL%"
echo.
pause
exit /b %SPDF_CODE%
