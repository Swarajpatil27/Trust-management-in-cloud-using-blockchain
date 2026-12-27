$ErrorActionPreference = "Continue"
$Root = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

Write-Host "1. Checking optional Docker containers (PostgreSQL / Redis)..." -ForegroundColor Cyan
try {
    docker compose up -d postgres redis 2>$null
} catch {}

Write-Host "2. Starting Hardhat Local EVM Blockchain Node on http://127.0.0.1:8545..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\contracts'; npx hardhat node"
Start-Sleep -Seconds 5

Write-Host "3. Deploying TrustCloudRegistry Smart Contract..." -ForegroundColor Cyan
Push-Location "$Root\contracts"
npx hardhat run scripts/deploy.js --network localhost
Pop-Location

Write-Host "4. Starting FastAPI Backend on http://localhost:8000..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

Write-Host "5. Starting React + Vite Frontend on http://localhost:5173..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\frontend'; npm run dev"

Write-Host "All services launched! Open http://localhost:5173 in your browser." -ForegroundColor Green
