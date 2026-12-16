[CmdletBinding(PositionalBinding = $false)]
param(
    [switch]$All,
    [switch]$NoClaudeCommands,
    [switch]$ClaudeCommands,
    [switch]$Help
)
$ErrorActionPreference = "Stop"

$Python = $null
$PythonArguments = @()
foreach ($cmd in Get-Command py, python, python3 -All -ErrorAction SilentlyContinue) {
    $versionArguments = @()
    if ($cmd.Name -eq "py.exe") { $versionArguments = @("-3") }
    try { & $cmd.Source @versionArguments -c "import sys; sys.exit(sys.version_info < (3, 9))" *> $null } catch { continue }
    if ($LASTEXITCODE -eq 0) { $Python = $cmd.Source; $PythonArguments = $versionArguments; break }
}
if (-not $Python) { Write-Error "Python 3.9 or later is required to install hawk-skills. Install it and run again."; exit 1 }

$Arguments = @(Join-Path $PSScriptRoot "install.py")
if ($All) { $Arguments += "--all" }
if ($NoClaudeCommands) { $Arguments += "--no-claude-commands" }
if ($ClaudeCommands) { $Arguments += "--claude-commands" }
if ($Help) { $Arguments += "--help" }
& $Python @PythonArguments @Arguments
exit $LASTEXITCODE
