$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (Test-Path -LiteralPath '.env') { throw 'An .env file already exists. Edit it without overwriting your settings.' }
$randomBytes = New-Object byte[] 48
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($randomBytes)
$rng.Dispose()
$jwtSecret = [Convert]::ToBase64String($randomBytes)
$template = Get-Content -Raw -LiteralPath '.env.example'
$template = $template.Replace('JWT_SECRET=', "JWT_SECRET=$jwtSecret")
[System.IO.File]::WriteAllText((Join-Path (Get-Location).Path '.env'), $template, (New-Object System.Text.UTF8Encoding($false)))
Write-Host 'Created .env with a cryptographically random JWT secret. Set your PostgreSQL password there.'
