<# Sobe os 7 serviços FastAPI (uvicorn), cada um em seu processo e porta. Logs em sistema\.logs\ #>
. "$PSScriptRoot\_comum.ps1"
Garantir-Venv
Garantir-Env
New-Item -ItemType Directory -Force $PastaLogs | Out-Null
$pids = @()
foreach ($s in $Servicos.GetEnumerator()) {
    $log = Join-Path $PastaLogs "$($s.Key).log"
    $p = Start-Process -FilePath $Py -WindowStyle Hidden -PassThru `
        -ArgumentList @("-m", "uvicorn", "$($s.Key).main:app", "--app-dir", "services", "--port", $s.Value, "--host", "127.0.0.1") `
        -WorkingDirectory $Backend -RedirectStandardOutput $log -RedirectStandardError "$log.err"
    $pids += $p.Id
    Write-Host ("{0,-20} porta {1}  (PID {2})" -f $s.Key, $s.Value, $p.Id)
}
Set-Content -Path (Join-Path $PastaLogs "pids.txt") -Value $pids
Write-Host "`nServiços iniciados. Para parar: .\scripts\parar_tudo.ps1" -ForegroundColor Green
