@echo off
setlocal
pushd "%~dp0"

echo Starting DocuMind local workspace...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\documind-launcher.ps1" -Action start
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo DocuMind could not start. Review the error message above.
    if not "%DOCUMIND_NO_PAUSE%"=="1" pause
)

popd
exit /b %EXIT_CODE%
