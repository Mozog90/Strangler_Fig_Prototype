# Run from repository root. Inventory requests switch to the modern service.
$ErrorActionPreference = 'Stop'
Copy-Item -Path .\gateway\modern.conf -Destination .\gateway\active.conf -Force
docker compose exec gateway nginx -t
if ($LASTEXITCODE -ne 0) { throw 'Invalid nginx configuration; do not reload' }
docker compose exec gateway nginx -s reload
if ($LASTEXITCODE -ne 0) { throw 'Nginx reload failed' }
Write-Host 'Cutover complete. Refresh http://localhost:8080 and verify inventory is modern.'
