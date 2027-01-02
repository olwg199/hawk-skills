[CmdletBinding(PositionalBinding = $false)]
param(
    [ValidateSet("apply", "check")]
    [string]$Mode = "apply",
    [switch]$BrowserLocal,
    [switch]$Replace,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Items
)
# Installs the owner's agent environment, including Claude and Codex roles, via environment.py on Windows PowerShell 5.1 or later.
# -Replace backs up and replaces named CHANGED items during apply, or every CHANGED item if none are named.
# Linked parents reported as SETTINGS stay untouched even with -Replace.
$ErrorActionPreference = "Stop"
$Script = Join-Path $PSScriptRoot "environment.py"

$Python = $null
foreach ($candidate in @("py", "python", "python3")) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { $Python = $cmd.Source; break }
}
if (-not $Python) { Write-Error "Python 3.9 or later is required (the agent hooks run on it too). Install it and run again."; exit 1 }

$Arguments = @($Script, $Mode)
if ($BrowserLocal) { $Arguments += "--browser-local" }
if ($Replace) { $Arguments += "--replace"; if ($Items) { $Arguments += $Items } }
if ((Split-Path $Python -Leaf) -eq "py.exe") { & $Python -3 @Arguments } else { & $Python @Arguments }
exit $LASTEXITCODE
