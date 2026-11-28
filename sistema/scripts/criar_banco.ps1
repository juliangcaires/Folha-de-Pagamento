<#
 Cria o banco do zero: Folha_pagamento.sql (v2) + database\02_ajustes_v2_1.sql + dados mockados (seed).
 Pré-requisitos: MySQL 8 rodando e sistema\.env configurado (DB_USER, DB_PASSWORD).
 Uso:  .\scripts\criar_banco.ps1            (recria tudo, apaga os dados atuais)
       .\scripts\criar_banco.ps1 -SemSeed   (só o schema)
#>
param([switch]$SemSeed)
. "$PSScriptRoot\_comum.ps1"
Garantir-Venv
Garantir-Env
Push-Location $Backend
try {
    if ($SemSeed) { & $Py scripts\criar_banco.py } else { & $Py scripts\seed.py }
    if ($LASTEXITCODE -ne 0) { throw "Falha ao criar o banco (veja a mensagem acima)." }
} finally { Pop-Location }
Write-Host "Banco pronto." -ForegroundColor Green
