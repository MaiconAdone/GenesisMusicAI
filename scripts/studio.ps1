# Genesis Studio: compila a interface (se preciso) e sobe a API local em http://127.0.0.1:8765
#   .\scripts\studio.ps1            # usa studio\dist se existir
#   .\scripts\studio.ps1 -Build     # recompila a interface antes
#   .\scripts\studio.ps1 -Dev       # apenas a API; rode "npm run dev" em studio\ (Vite em :5173, proxy /api)
param([switch]$Build, [switch]$Dev, [int]$Port = 8765)
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
$studio = Join-Path $root "studio"

& $py -c "import importlib.util as u, sys; sys.exit(0 if u.find_spec('fastapi') and u.find_spec('uvicorn') else 1)"
$ErrorActionPreference = "Stop"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Instalando dependencias do Studio no .venv (fastapi, uvicorn, httpx)..."
    & $py -m pip install -e "$root[studio]" --cache-dir (Join-Path $root ".cache\pip")
}
if (-not $Dev -and ($Build -or -not (Test-Path (Join-Path $studio "dist\index.html")))) {
    Push-Location $studio
    try {
        if (-not (Test-Path "node_modules")) { npm install --cache (Join-Path $root ".cache\npm") --no-fund --no-audit }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "falha ao compilar a interface" }
    } finally { Pop-Location }
}
Write-Host "Genesis Studio em http://127.0.0.1:$Port"
& $py -m uvicorn api.server:app --app-dir $root --host 127.0.0.1 --port $Port
