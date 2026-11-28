<# Para os 7 serviços do back-end (e qualquer uvicorn deste projeto nas portas 8001-8007). #>
. "$PSScriptRoot\_comum.ps1"
$arquivo = Join-Path $PastaLogs "pids.txt"
if (Test-Path $arquivo) {
    foreach ($id in Get-Content $arquivo) { Stop-Process -Id ([int]$id) -Force -ErrorAction SilentlyContinue }
    Remove-Item $arquivo -Force
}
foreach ($porta in $Servicos.Values) {
    Get-NetTCPConnection -LocalPort $porta -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
}
Write-Host "Serviços parados." -ForegroundColor Green
