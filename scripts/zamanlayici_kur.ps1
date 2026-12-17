# Windows Gorev Zamanlayici kurulum betigi (oneri raporu 8).
# Kullanim:
#   powershell -ExecutionPolicy Bypass -File scripts\zamanlayici_kur.ps1
# Gorevleri kaldirmak icin:
#   powershell -ExecutionPolicy Bypass -File scripts\zamanlayici_kur.ps1 -Kaldir

param([switch]$Kaldir)

$ErrorActionPreference = "Stop"

$GeceGorevAdi = "BM201 Kutuphane - Gece isleri"
$HaftalikGorevAdi = "BM201 Kutuphane - Haftalik retrain"

if ($Kaldir) {
    Unregister-ScheduledTask -TaskName $GeceGorevAdi -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $HaftalikGorevAdi -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Zamanlanmis gorevler kaldirildi:"
    Write-Host " - $GeceGorevAdi"
    Write-Host " - $HaftalikGorevAdi"
    exit 0
}

$Repo = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Repo ".venv\Scripts\python.exe"
$Manage = Join-Path $Repo "backend\manage.py"
$BackendDir = Join-Path $Repo "backend"
$LogDir = Join-Path $env:LOCALAPPDATA "BM201Kutuphane"

if (-not (Test-Path $Python)) {
    Write-Error "Sanal ortam Python bulunamadi: $Python. Once proje kokunde .venv olusturun."
    exit 1
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

# cmd /c birden fazla tirnakta ilk ve son tirnagi siler; tum komut dis tirnakla sarilir.
$GeceAction = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c """"$Python"" ""$Manage"" gece_isleri >> ""$LogDir\gece_isleri.log"" 2>&1""" `
    -WorkingDirectory $BackendDir
$GeceTrigger = New-ScheduledTaskTrigger -Daily -At 2am

Register-ScheduledTask `
    -TaskName $GeceGorevAdi `
    -Action $GeceAction `
    -Trigger $GeceTrigger `
    -Description "BM201 Kutuphane gece isleri (update_suspensions, expire_reservations, refresh_recommendations)." `
    -Force | Out-Null

# cmd /c birden fazla tirnakta ilk ve son tirnagi siler; tum komut dis tirnakla sarilir.
$HaftalikAction = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c """"$Python"" ""$Manage"" retrain >> ""$LogDir\retrain.log"" 2>&1""" `
    -WorkingDirectory $BackendDir
$HaftalikTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 3am

Register-ScheduledTask `
    -TaskName $HaftalikGorevAdi `
    -Action $HaftalikAction `
    -Trigger $HaftalikTrigger `
    -Description "BM201 Kutuphane haftalik oneri modeli yeniden egitimi (retrain)." `
    -Force | Out-Null

Write-Host "Zamanlanmis gorevler kuruldu:"
Write-Host " - $GeceGorevAdi (her gun 02:00 -> gece_isleri)"
Write-Host " - $HaftalikGorevAdi (her pazar 03:00 -> retrain)"
Write-Host "Log klasoru: $LogDir"
