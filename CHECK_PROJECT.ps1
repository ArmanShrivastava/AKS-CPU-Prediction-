# MLOps Project Health Check Script
# Run this to verify everything is working

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  MLOps Project Health Check" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# Check 1: Local Services
Write-Host "[1] Checking Local Services..." -ForegroundColor Yellow

$services = @(
    @{name="MLflow"; port=4000; url="http://localhost:4000"},
    @{name="Airflow"; port=7080; url="http://localhost:7080"},
    @{name="Grafana"; port=3000; url="http://localhost:3000"},
    @{name="Prometheus"; port=9090; url="http://localhost:9090"}
)

$localOK = $true
foreach ($service in $services) {
    $connection = Test-NetConnection -ComputerName 127.0.0.1 -Port $service.port -WarningAction SilentlyContinue
    if ($connection.TcpTestSucceeded) {
        Write-Host "  ✓ $($service.name) - Port $($service.port) listening" -ForegroundColor Green
    } else {
        Write-Host "  ✗ $($service.name) - NOT accessible on port $($service.port)" -ForegroundColor Red
        $localOK = $false
    }
}

# Check 2: Git Repository
Write-Host "`n[2] Checking Git Repository..." -ForegroundColor Yellow

$gitStatus = & git status --short 2>&1
$gitBranch = & git branch --show-current 2>&1

Write-Host "  Branch: $gitBranch" -ForegroundColor Cyan
if ([string]::IsNullOrWhiteSpace($gitStatus)) {
    Write-Host "  ✓ Git repository clean (all changes committed)" -ForegroundColor Green
} else {
    Write-Host "  ⚠ Uncommitted changes:" -ForegroundColor Yellow
    $gitStatus | ForEach-Object { Write-Host "    $_" -ForegroundColor Gray }
}

# Check 3: Project Files
Write-Host "`n[3] Checking Critical Project Files..." -ForegroundColor Yellow

$files = @(
    "azure-pipelines.yaml",
    "monitoring/evidently/drift_detector.py",
    "monitoring/evidently/cronjob.yaml",
    "AUTOMATION_SETUP.md",
    "serving/kserve/keda-scaler.yaml",
    "infra/helm-values/prometheus-values.yaml",
    "requirements.txt"
)

$filesOK = $true
foreach ($file in $files) {
    $path = Join-Path -Path (Get-Location) -ChildPath $file
    if (Test-Path $path) {
        Write-Host "  ✓ $file" -ForegroundColor Green
    } else {
        Write-Host "  ✗ $file - MISSING" -ForegroundColor Red
        $filesOK = $false
    }
}

# Check 4: AKS Cluster (via SSH)
Write-Host "`n[4] Checking AKS Cluster..." -ForegroundColor Yellow

try {
    $aks_check = & ssh -i "C:\Users\ArmanShrivastava\Downloads\SMS-Non-Prod-1_key.pem" smsagent@74.177.201.248 "kubectl get nodes --no-headers | wc -l" 2>&1
    if ($aks_check -match '^\d+$') {
        Write-Host "  ✓ AKS cluster accessible - $aks_check nodes" -ForegroundColor Green
    }
} catch {
    Write-Host "  ⚠ AKS cluster check skipped (SSH may not be available)" -ForegroundColor Yellow
}

# Check 5: Docker Image
Write-Host "`n[5] Checking Docker Image..." -ForegroundColor Yellow

$dockerfile = Test-Path "docker/Dockerfile"
if ($dockerfile) {
    Write-Host "  ✓ Dockerfile exists" -ForegroundColor Green
} else {
    Write-Host "  ✗ Dockerfile missing" -ForegroundColor Red
}

# Check 6: Python Environment
Write-Host "`n[6] Checking Python Environment..." -ForegroundColor Yellow

$condaEnv = & conda env list 2>&1 | Select-String "mlopspoc"
if ($condaEnv) {
    Write-Host "  ✓ Conda environment 'mlopspoc' exists" -ForegroundColor Green
} else {
    Write-Host "  ✗ Conda environment 'mlopspoc' not found" -ForegroundColor Red
}

# Summary
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Summary" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

if ($localOK -and $filesOK) {
    Write-Host ""
    Write-Host "✓ PROJECT STATUS: READY FOR DEPLOYMENT" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Cyan
    Write-Host "  1. Go to Azure DevOps: https://dev.azure.com/Apps0445" -ForegroundColor Cyan
    Write-Host "  2. Create new pipeline from azure-pipelines.yaml" -ForegroundColor Cyan
    Write-Host "  3. Queue the first build" -ForegroundColor Cyan
    Write-Host "  4. Monitor pipeline stages complete" -ForegroundColor Cyan
} else {
    Write-Host ""
    Write-Host "⚠ PROJECT STATUS: NEEDS ATTENTION" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Issues to resolve:" -ForegroundColor Cyan
    if (-not $localOK) { Write-Host "  - Some local services not running (start SSH tunnels)" -ForegroundColor Yellow }
    if (-not $filesOK) { Write-Host "  - Some project files missing (check repository)" -ForegroundColor Yellow }
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
