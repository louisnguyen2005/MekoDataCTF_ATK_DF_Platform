@echo off
setlocal
cd /d "%~dp0..\.."
python -u tools\security_audit\live_audit.py %*
set "AUDIT_EXIT=%ERRORLEVEL%"
echo.
echo Log: artifacts\security-live
pause
exit /b %AUDIT_EXIT%
