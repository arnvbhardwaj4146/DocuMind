@echo off
setlocal
pushd "%~dp0"

echo Stopping DocuMind local workspace...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\documind-launcher.ps1" -Action stop
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo Unable to stop DocuMind cleanly. Review the message above.
    if not "%DOCUMIND_NO_PAUSE%"=="1" pause
) else (
    if not "%DOCUMIND_NO_PAUSE%"=="1" timeout /t 2 >nul
)

popd
exit /b %EXIT_CODE%
