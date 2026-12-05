$ErrorActionPreference = 'Stop'

$backendDir = "D:\Network Automation Center\backend-py"
$frontendDir = "D:\Network Automation Center\frontend"

Write-Host "Starting MongoDB for local development..."
Start-Process powershell -ArgumentList "-NoExit","-Command","mongod --dbpath '$backendDir\data'" -WindowStyle Normal

Start-Sleep -Seconds 2

Write-Host "Starting backend API (Python FastAPI)..."
Start-Process powershell -ArgumentList "-NoExit","-Command","Set-Location '$backendDir'; .\venv\Scripts\Activate.ps1; uvicorn app.main:app --host 0.0.0.0 --port 5000 --reload" -WindowStyle Normal

Start-Sleep -Seconds 2

Write-Host "Starting frontend UI..."
Start-Process powershell -ArgumentList "-NoExit","-Command","Set-Location '$frontendDir'; npm run dev -- --host 0.0.0.0" -WindowStyle Normal

Write-Host ""
Write-Host "App is starting..."
Write-Host "Frontend: http://localhost:5173"
Write-Host "Backend:  http://localhost:5000/api/health"
Write-Host "Login:    http://localhost:5173/login"
Write-Host ""
Write-Host "If needed, stop the terminals with Ctrl+C in each window."