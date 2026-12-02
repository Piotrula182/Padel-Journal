# Podglad strony na Windows (bez make, Postgresa i R2):
#   powershell -ExecutionPolicy Bypass -File dev.ps1
# Otwiera dwa okna: API (http://localhost:8000/docs) i strone (http://localhost:3000).
$root = $PSScriptRoot
Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$root\apps\api'; uv run python scripts/preview.py"
Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$root'; pnpm dev"
