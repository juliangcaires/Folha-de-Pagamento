# Funções compartilhadas pelos scripts (carregado com ". $PSScriptRoot\_comum.ps1").
$ErrorActionPreference = "Stop"
$Script:Sistema = (Resolve-Path "$PSScriptRoot\..").Path
$Script:Backend = Join-Path $Sistema "backend"
$Script:Venv = Join-Path $Backend ".venv"
$Script:Py = Join-Path $Venv "Scripts\python.exe"
$Script:PastaLogs = Join-Path $Sistema ".logs"

function Garantir-Venv {
    if (-not (Test-Path $Py)) {
        Write-Host "Criando o ambiente virtual em backend\.venv ..." -ForegroundColor Cyan
        # Desenvolvido no 3.12; o 3.13 também serve. Sem nenhum dos dois, usa o Python padrão do launcher "py".
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $versoes = (& py -0 2>$null) -join " "
            $alvo = @("3.12", "3.13") | Where-Object { $versoes -match "V:$([regex]::Escape($_))\b" } | Select-Object -First 1
            if ($alvo) { & py "-$alvo" -m venv $Venv } else { & py -3 -m venv $Venv }
        } else { & python -m venv $Venv }
        if (-not (Test-Path $Py)) { throw "Não foi possível criar o venv. Instale o Python 3.12 ou 3.13 (python.org) e marque 'Add to PATH'." }
        Write-Host ("Python do venv: " + (& $Py --version)) -ForegroundColor Cyan
    }
    $marca = Join-Path $Venv ".dependencias_ok"
    $reqs = Join-Path $Backend "requirements.txt"
    if (-not (Test-Path $marca) -or ((Get-Item $reqs).LastWriteTime -gt (Get-Item $marca).LastWriteTime)) {
        Write-Host "Instalando dependências do back-end ..." -ForegroundColor Cyan
        Push-Location $Backend
        try { & $Py -m pip install --upgrade pip | Out-Null; & $Py -m pip install -r requirements.txt; if ($LASTEXITCODE -ne 0) { throw "Falha no pip install." } }
        finally { Pop-Location }
        Set-Content -Path $marca -Value (Get-Date)
    }
}

function Garantir-Env {
    $env_ = Join-Path $Sistema ".env"
    $novo = -not (Test-Path $env_)
    if ($novo) { Copy-Item (Join-Path $Sistema ".env.example") $env_ }
    # Gera as chaves que estiverem vazias ou com o valor de exemplo (vale também para o .env copiado à mão do .env.example).
    $linhas = @(Get-Content $env_ -Encoding UTF8)
    if ($linhas -match '^FERNET_KEY=\s*$') {
        $chave = & $Py -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
        $linhas = $linhas -replace '^FERNET_KEY=.*', "FERNET_KEY=$chave"
    }
    if ($linhas -match '^JWT_SECRET=(\s*|troque_por_um_segredo_longo_e_aleatorio)$') {
        $segredo = & $Py -c "import secrets; print(secrets.token_urlsafe(48))"
        $linhas = $linhas -replace '^JWT_SECRET=.*', "JWT_SECRET=$segredo"
    }
    # UTF-8 sem BOM: o python-dotenv lê o .env em UTF-8 (o Set-Content do PowerShell 5.1 gravaria em ANSI ou com BOM).
    [System.IO.File]::WriteAllLines($env_, [string[]]$linhas, (New-Object System.Text.UTF8Encoding $false))
    if ($novo -or ($linhas -match '^DB_PASSWORD=troque_esta_senha$')) {
        Write-Host "EDITE sistema\.env e informe DB_USER/DB_PASSWORD do seu MySQL, depois rode o script de novo." -ForegroundColor Yellow
        exit 1
    }
}

$Script:Servicos = [ordered]@{
    auth_service = 8001; cadastro_service = 8002; folha_service = 8003; portal_service = 8004
    documentos_service = 8005; integracao_service = 8006; auditoria_service = 8007
}
