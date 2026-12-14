# One-line install of clickedu-mcp for Windows (PowerShell):
#   powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/elehmanndev/clickedu-mcp/main/install.ps1 | iex"
# It installs uv if missing, installs clickedu-mcp as a tool (no git needed),
# runs the setup (school, login, pass file) and connects your AI apps.
# Run it again any time to update.
$ErrorActionPreference = "Stop"

$Source = if ($env:CLICKEDU_MCP_SOURCE) { $env:CLICKEDU_MCP_SOURCE } else { "https://github.com/elehmanndev/clickedu-mcp/archive/refs/heads/main.zip" }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "`n==> Installing uv (the Python runner clickedu-mcp needs)"
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
}
$env:Path = "$env:USERPROFILE\.local\bin;" + [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv was not found after installing it. Open a new PowerShell window and run this again."
    exit 1
}

Write-Host "`n==> Installing clickedu-mcp"
uv tool install --force --reinstall --refresh-package clickedu-mcp --python 3.14 "clickedu-mcp @ $Source"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
uv tool update-shell *> $null

$Bin = Join-Path (uv tool dir --bin) "clickedu-mcp.exe"
Write-Host "`n==> Setup"
& $Bin setup
