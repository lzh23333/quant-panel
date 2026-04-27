# Quant-Panel Daily Task Installer (PowerShell Version)
# Run as Administrator

$TASK_NAME = "QuantPanel-Daily"
$SCRIPT_DIR = "F:\Project\quant-panel"
$TASK_TIME = "15:10"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Quant-Panel Daily Task Installer" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# Check admin rights
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "[ERROR] This script MUST be run as Administrator!" -ForegroundColor Red
    Write-Host ""
    Write-Host "Please right-click this file and select 'Run with PowerShell' as Administrator" -ForegroundColor Yellow
    pause
    exit 1
}

Write-Host "[OK] Running as Administrator" -ForegroundColor Green
Write-Host ""

# Delete existing task
Write-Host "[1/3] Removing old task (if exists)..." -ForegroundColor Yellow
schtasks /Delete /TN $TASK_NAME /F >$null 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "    Old task removed." -ForegroundColor Green
} else {
    Write-Host "    No old task found (this is fine)." -ForegroundColor Gray
}
Write-Host ""

# Create task
Write-Host "[2/3] Creating new task..." -ForegroundColor Yellow
Write-Host "    Task: $TASK_NAME"
Write-Host "    Schedule: Every weekday (Mon-Fri) at $TASK_TIME"
Write-Host "    Action: cmd.exe /c cd /d `"$SCRIPT_DIR`" && python scheduler.py --daily"
Write-Host ""

$command = "cmd.exe /c cd /d `"$SCRIPT_DIR`" && python scheduler.py --daily"
schtasks /Create /TN $TASK_NAME /TR $command /SC WEEKLY /MO 1 /D MON,TUE,WED,THU,FRI /ST $TASK_TIME /RU $env:USERNAME /RL HIGHEST /F

if ($LASTEXITCODE -eq 0) {
    Write-Host "[OK] Task created successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "[3/3] Verifying task..." -ForegroundColor Yellow

    schtasks /Query /TN $TASK_NAME /FO LIST | Select-String "TaskName|Status"

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "SUCCESS! Task is ready." -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "To run manually (test):" -ForegroundColor Cyan
    Write-Host "  schtasks /Run /TN `"$TASK_NAME`""
    Write-Host ""
    Write-Host "To view task history:" -ForegroundColor Cyan
    Write-Host "  schtasks /Query /TN `"$TASK_NAME`" /V /FO LIST"
    Write-Host ""
} else {
    Write-Host ""
    Write-Host "[FAILED] Error code: $LASTEXITCODE" -ForegroundColor Red
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host "FAILED to create task" -ForegroundColor Red
    Write-Host "============================================================" -ForegroundColor Red
}

pause
