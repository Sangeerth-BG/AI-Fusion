$ErrorActionPreference = 'Stop'
Write-Host 'Node:'
node --version
Write-Host 'npm:'
npm.cmd --version
Write-Host 'Git:'
git --version
Write-Host 'PostgreSQL services:'
Get-Service -Name '*postgres*' -ErrorAction SilentlyContinue | Select-Object Name,Status
Write-Host 'PostgreSQL local port:'
Test-NetConnection localhost -Port 5432 -InformationLevel Quiet
Write-Host 'Python: select Python 3.12 in VS Code, then follow README setup.'
