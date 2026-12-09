@echo off
rem Remove o spdf deste usuario: tira a entrada do PATH do usuario e apaga
rem %LOCALAPPDATA%\Programs\spdf. A configuracao e o cache do OCR ficam no perfil.
rem Veja LEIA-ME.txt.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0spdf-path.ps1" -Uninstall
set "SPDF_CODE=%ERRORLEVEL%"
echo.
pause
exit /b %SPDF_CODE%
