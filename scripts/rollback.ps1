# Run from repository root. Inventory requests switch back to legacy.
$ErrorActionPreference = 'Stop'
Copy-Item -Path .\gateway\legacy.conf -Destination .\gateway\active.conf -Force
docker compose exec gateway nginx -t
if ($LASTEXITCODE -ne 0) { throw 'Invalid nginx configuration; do not reload' }
docker compose exec gateway nginx -s reload
if ($LASTEXITCODE -ne 0) { throw 'Nginx reload failed' }
Write-Host 'Rollback complete. Refresh http://localhost:8080 and verify inventory is legacy.'
