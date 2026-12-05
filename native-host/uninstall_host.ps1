$HostName = "com.hackathon.link_saver"
$RegRoots = @(
    "HKCU:\Software\Google\Chrome\NativeMessagingHosts\$HostName",
    "HKCU:\Software\Microsoft\Edge\NativeMessagingHosts\$HostName",
    "HKCU:\Software\BraveSoftware\Brave-Browser\NativeMessagingHosts\$HostName",
    "HKCU:\Software\Chromium\NativeMessagingHosts\$HostName"
)

foreach ($RegPath in $RegRoots) {
    if (Test-Path $RegPath) {
        Remove-Item -Path $RegPath -Recurse -Force
        Write-Host "Dihapus: $RegPath"
    }
}
Write-Host "Native Messaging Host berhasil dihapus dari registry." -ForegroundColor Yellow
