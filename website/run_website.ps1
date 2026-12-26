# MHsoy2 Web Server Launcher
Write-Host "========================================================" -ForegroundColor Green
Write-Host "  Starting MHsoy2 Live Disease Recognition Server" -ForegroundColor Cyan
Write-Host "  Serving web application at http://localhost:8000" -ForegroundColor Yellow
Write-Host "========================================================" -ForegroundColor Green

Set-Location -Path $PSScriptRoot
$PyExe = "C:\Users\NITRO\ml-global-env\Scripts\python.exe"
if (-not (Test-Path $PyExe)) { $PyExe = "python" }
Start-Process "http://localhost:8000"
& $PyExe "server.py"
