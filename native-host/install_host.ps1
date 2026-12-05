param(
    [string]$ExtensionId = "njmepdefmpliafoaonjpgmgbblnhiaaa"
)

$ErrorActionPreference = "Stop"

$HostName = "com.hackathon.link_saver"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatPath = Join-Path $ScriptDir "host.bat"
$ManifestPath = Join-Path $ScriptDir "$HostName.json"
$DbPath = Join-Path (Split-Path -Parent $ScriptDir) "links.txt"

# Cari python.exe asli (hindari stub WindowsApps bila ada Python terpasang)
$PythonExe = $null
$Candidates = Get-Command python -All -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
foreach ($c in $Candidates) {
    if ($c -notlike "*\WindowsApps\*") {
        $PythonExe = $c
        break
    }
}
if (-not $PythonExe) {
    $PythonExe = "python"
}

$BatContent = "@echo off`r`n`"$PythonExe`" -B -u `"%~dp0host.py`"`r`n"
[System.IO.File]::WriteAllText($BatPath, $BatContent, [System.Text.Encoding]::ASCII)

$ManifestObj = [ordered]@{
    name = $HostName
    description = "Native Messaging Host untuk ekstensi Simpan Link TXT"
    path = $BatPath
    type = "stdio"
    allowed_origins = @("chrome-extension://$ExtensionId/")
}
$ManifestJson = $ManifestObj | ConvertTo-Json -Depth 4
[System.IO.File]::WriteAllText($ManifestPath, $ManifestJson, (New-Object System.Text.UTF8Encoding($false)))

$RegRoots = @(
    "HKCU:\Software\Google\Chrome\NativeMessagingHosts\$HostName",
    "HKCU:\Software\Microsoft\Edge\NativeMessagingHosts\$HostName",
    "HKCU:\Software\BraveSoftware\Brave-Browser\NativeMessagingHosts\$HostName",
    "HKCU:\Software\Chromium\NativeMessagingHosts\$HostName"
)

foreach ($RegPath in $RegRoots) {
    New-Item -Path $RegPath -Force | Out-Null
    Set-ItemProperty -Path $RegPath -Name "(Default)" -Value $ManifestPath
}

if (-not (Test-Path $DbPath)) {
    New-Item -Path $DbPath -ItemType File -Force | Out-Null
}

Write-Host "Berhasil mendaftarkan Native Messaging Host: $HostName" -ForegroundColor Green
Write-Host "Extension ID : $ExtensionId"
Write-Host "Python       : $PythonExe"
Write-Host "Manifest     : $ManifestPath"
Write-Host "Database TXT : $DbPath"
