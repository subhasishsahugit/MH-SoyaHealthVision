@echo off
title MHsoy2 Disease Recognition AI Server
echo ========================================================
echo   Starting MHsoy2 Live Disease Recognition Server
echo   Serving web application at http://localhost:8000
echo ========================================================
cd /d "%~dp0"

start "" http://localhost:8000
if exist "C:\Users\NITRO\ml-global-env\Scripts\python.exe" (
  "C:\Users\NITRO\ml-global-env\Scripts\python.exe" server.py
) else (
  python server.py
)
pause
