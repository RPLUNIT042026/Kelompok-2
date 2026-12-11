# Jalankan Canonian Camera untuk demo di jaringan lokal (Wi-Fi/LAN yang sama).
# Akun demo HANYA untuk demo lokal. Jangan dipakai di deploy publik.
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) { py -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -q -r requirements.txt

$env:FLASK_SECRET_KEY      = "demo-secret-ganti-bila-perlu-0123456789abcdef"
$env:DEMO_OWNER_EMAIL      = "owner@canonian.test"
$env:DEMO_OWNER_PASSWORD   = "OwnerDemo#2026-Canon"
$env:DEMO_BUYER_EMAIL      = "pembeli@canonian.test"
$env:DEMO_BUYER_PASSWORD   = "PembeliDemo#2026"
$env:DEMO_MODE           = "1"   # tombol "Masuk sebagai Customer/Admin" tanpa login
$env:APP_HOST              = "0.0.0.0"
$env:PORT                  = "5000"

$ips = Get-NetIPAddress -AddressFamily IPv4 |
  Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
  Select-Object -ExpandProperty IPAddress
Write-Host "`n=== CANONIAN CAMERA DEMO ===" -ForegroundColor Yellow
foreach ($ip in $ips) { Write-Host "Buka dari laptop lain : http://${ip}:5000" -ForegroundColor Green }
Write-Host "Akun pembeli : pembeli@canonian.test / PembeliDemo#2026"
Write-Host "Akun owner   : owner@canonian.test   / OwnerDemo#2026-Canon`n"

# Izinkan port 5000 di Windows Firewall (butuh PowerShell sebagai Administrator, cukup sekali)
if (-not (Get-NetFirewallRule -DisplayName "Canonian Demo 5000" -ErrorAction SilentlyContinue)) {
  try { New-NetFirewallRule -DisplayName "Canonian Demo 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Private | Out-Null }
  catch { Write-Host "Firewall belum dibuka. Jalankan skrip ini sekali sebagai Administrator." -ForegroundColor Red }
}
python app.py
