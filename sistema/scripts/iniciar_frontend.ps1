<# Instala as dependências (1ª vez) e sobe o front-end em http://localhost:5173
   Obs.: se a pasta node_modules veio de outro sistema (ex.: WSL/Linux), ela é recriada automaticamente. #>
. "$PSScriptRoot\_comum.ps1"
$front = Join-Path $Sistema "frontend"
Push-Location $front
try {
    # No Windows o npm cria os atalhos .cmd em node_modules\.bin; sem eles, as dependências não são do Windows.
    if (-not (Test-Path "node_modules\.bin\vite.cmd")) {
        if (Test-Path "node_modules") { Write-Host "Recriando node_modules para o Windows ..." -ForegroundColor Yellow; Remove-Item node_modules -Recurse -Force }
        Write-Host "Instalando dependências do front-end ..." -ForegroundColor Cyan
        npm install
        if ($LASTEXITCODE -ne 0) { throw "Falha no npm install." }
    }
    npm run dev
} finally { Pop-Location }
