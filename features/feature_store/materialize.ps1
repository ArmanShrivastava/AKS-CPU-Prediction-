# materialize.ps1
# Full 30-day backfill materialization — use for first-time setup or backfills
# For regular incremental runs, use materialize.py instead

Set-Location $PSScriptRoot

$START = (Get-Date).AddDays(-30).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ss")
$END   = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ss")

Write-Host "[materialize] Materializing from $START to $END"

feast materialize $START $END

if ($LASTEXITCODE -ne 0) {
    Write-Error "[materialize] feast materialize failed with exit code $LASTEXITCODE"
    exit 1
}

Write-Host "[materialize] Done. Verifying features in Redis..."

python verify_feast.py