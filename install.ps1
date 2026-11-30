[CmdletBinding(PositionalBinding = $false)]
param(
    [switch]$All,
    [switch]$NoClaudeCommands,
    [switch]$ClaudeCommands,
    [switch]$Help
)

$ErrorActionPreference = "Stop"

$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillsDir = Join-Path $RepoDir "skills"
$PublicRemoteUrl = "https://github.com/olwg199/hawk-skills.git"
$SshPushRemoteUrl = "git@github.com:olwg199/hawk-skills.git"
$ClaudeCommandsManifest = Join-Path $HOME ".hawk-skills-claude-commands"

function Ok {
    param([string]$Message)
    Write-Host "  [OK] $Message" -ForegroundColor Green
}

function Usage {
    Write-Host "Usage: .\install.ps1 [-All] [-NoClaudeCommands | -ClaudeCommands]"
    Write-Host ""
    Write-Host "  (default)          Detect installed agents (Claude Code, Codex, Antigravity) and install into each"
    Write-Host "  -All               Install into all agent directories even if an agent is not detected yet"
    Write-Host "  -NoClaudeCommands  Remove and skip legacy Claude command mirrors (default)"
    Write-Host "  -ClaudeCommands    Install legacy Claude command mirrors for older Claude Code versions"
}

function Save-RepoPath {
    Set-Content -Path (Join-Path $HOME ".hawk-skills-repo") -Value $RepoDir
    Ok "repo path saved to ~/.hawk-skills-repo"
}

function Normalize-OriginRemote {
    & git -C $RepoDir rev-parse --git-dir *> $null
    if ($LASTEXITCODE -ne 0) {
        return
    }

    $originUrl = (& git -C $RepoDir remote get-url origin 2>$null)

    if ($originUrl -eq "git@github.com:olwg199/hawk-skills.git" -or $originUrl -eq "ssh://git@github.com/olwg199/hawk-skills.git") {
        & git -C $RepoDir remote set-url origin $PublicRemoteUrl
        & git -C $RepoDir remote set-url --push origin $SshPushRemoteUrl
        Ok "origin fetch switched to HTTPS; push preserved over SSH"
    }
}

function Get-SkillNameFromTarget {
    param([string]$Target)

    $fullSkillsDir = [System.IO.Path]::GetFullPath($SkillsDir).TrimEnd('\', '/')
    $fullTarget = [System.IO.Path]::GetFullPath($Target)

    if (-not $fullTarget.StartsWith($fullSkillsDir + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) {
        return $null
    }

    $relative = $fullTarget.Substring($fullSkillsDir.Length).TrimStart('\', '/')
    return ($relative -split '[\\/]')[0]
}

function Test-SkillExists {
    param([string]$SkillName)
    return (Test-Path -LiteralPath (Join-Path (Join-Path $SkillsDir $SkillName) "SKILL.md") -PathType Leaf)
}

function Remove-Path {
    param(
        [string]$Path,
        [System.IO.FileSystemInfo]$Item = $null,
        [switch]$IgnoreMissing
    )

    if (-not $Path) {
        return
    }

    if ($null -eq $Item) {
        $Item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    }

    if ($null -eq $Item) {
        if ($IgnoreMissing) {
            return
        }
        Remove-Item -LiteralPath $Path -Force
        return
    }

    if ($Item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
        # PowerShell can fail on broken junctions; delete the reparse point directly.
        if ($Item.PSIsContainer) {
            [System.IO.Directory]::Delete($Item.FullName)
        } else {
            [System.IO.File]::Delete($Item.FullName)
        }
        return
    }

    Remove-Item -LiteralPath $Item.FullName -Force
}

function Remove-StaleSkillLinks {
    param(
        [string]$LinkDir
    )

    if (-not (Test-Path -LiteralPath $LinkDir -PathType Container)) {
        return
    }

    Get-ChildItem -LiteralPath $LinkDir -Force | ForEach-Object {
        if (-not ($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
            return
        }

        $target = $_.Target
        if ($target -is [array]) {
            $target = $target[0]
        }
        if (-not $target) {
            return
        }

        $skillName = Get-SkillNameFromTarget -Target $target
        if (-not $skillName) {
            return
        }

        if (-not (Test-SkillExists -SkillName $skillName)) {
            Remove-Path -Path $_.FullName -Item $_
        }
    }
}

function Remove-StaleCopiedCommands {
    param([string]$CommandsDir)

    if (-not (Test-Path -LiteralPath $ClaudeCommandsManifest -PathType Leaf)) {
        return
    }

    Get-Content -LiteralPath $ClaudeCommandsManifest | ForEach-Object {
        $skillName = $_.Trim()
        if (-not $skillName -or (Test-SkillExists -SkillName $skillName)) {
            return
        }

        $commandPath = Join-Path $CommandsDir "$skillName.md"
        if (-not (Test-Path -LiteralPath $commandPath -PathType Leaf)) {
            return
        }

        $item = Get-Item -LiteralPath $commandPath -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            return
        }

        Remove-Path -Path $commandPath -Item $item
    }
}

function Remove-LegacyCopiedCommands {
    param([string]$CommandsDir)

    if (-not (Test-Path -LiteralPath $CommandsDir -PathType Container)) {
        return
    }

    # TODO(next-commit): remove this temporary prefix migration cleanup.
    # One-time migration for old unprefixed and h-prefixed skill commands.
    @("quick-review", "hawk-skills-update", "h-quick-review", "h-skills-update") | ForEach-Object {
        $skillName = $_
        $commandPath = Join-Path $CommandsDir "$skillName.md"
        if (-not (Test-Path -LiteralPath $commandPath -PathType Leaf)) {
            return
        }

        $item = Get-Item -LiteralPath $commandPath -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            return
        }

        if (Select-String -LiteralPath $commandPath -Pattern "^name: ($skillName|Hawk Quick Review|Hawk Skills Update)$" -Quiet) {
            Remove-Path -Path $commandPath -Item $item
        }
    }
}

function Remove-ClaudeCommandMirrors {
    param([string]$CommandsDir)

    Remove-StaleSkillLinks -LinkDir $CommandsDir

    Get-ChildItem -LiteralPath $CommandsDir -Force | ForEach-Object {
        if (-not ($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
            return
        }

        $target = $_.Target
        if ($target -is [array]) {
            $target = $target[0]
        }
        if (-not $target) {
            return
        }

        $skillName = Get-SkillNameFromTarget -Target $target
        if (-not $skillName) {
            return
        }

        Remove-Path -Path $_.FullName -Item $_
    }

    # TODO(next-commit): remove this copied mirror cleanup after one migration cycle.
    Get-ChildItem -LiteralPath $SkillsDir -Directory | ForEach-Object {
        $skillFile = Join-Path $_.FullName "SKILL.md"
        if (-not (Test-Path -LiteralPath $skillFile -PathType Leaf)) {
            return
        }

        $skillName = $_.Name
        $commandPath = Join-Path $CommandsDir "$skillName.md"
        if (-not (Test-Path -LiteralPath $commandPath -PathType Leaf)) {
            return
        }

        $item = Get-Item -LiteralPath $commandPath -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            return
        }

        if (Select-String -LiteralPath $commandPath -Pattern "^name: $skillName$" -Quiet) {
            Remove-Path -Path $commandPath -Item $item
        }
    }

    if (Test-Path -LiteralPath $ClaudeCommandsManifest -PathType Leaf) {
        Get-Content -LiteralPath $ClaudeCommandsManifest | ForEach-Object {
            $skillName = $_.Trim()
            if (-not $skillName) {
                return
            }

            $commandPath = Join-Path $CommandsDir "$skillName.md"
            if (-not (Test-Path -LiteralPath $commandPath -PathType Leaf)) {
                return
            }

            $item = Get-Item -LiteralPath $commandPath -Force
            if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
                return
            }

            Remove-Path -Path $commandPath -Item $item
        }
    }

    Remove-Path -Path $ClaudeCommandsManifest -IgnoreMissing
}

function Set-DirectoryLink {
    param(
        [string]$Path,
        [string]$Target
    )

    if (Test-Path -LiteralPath $Path) {
        $item = Get-Item -LiteralPath $Path -Force
        if (-not ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
            throw "Refusing to replace non-link directory: $Path"
        }
        Remove-Path -Path $Path -Item $item
    }

    try {
        New-Item -ItemType Junction -Path $Path -Target $Target | Out-Null
    } catch {
        New-Item -ItemType SymbolicLink -Path $Path -Target $Target | Out-Null
    }
}

function Set-FileLinkOrCopy {
    param(
        [string]$Path,
        [string]$Target
    )

    if (Test-Path -LiteralPath $Path) {
        Remove-Path -Path $Path
    }

    try {
        New-Item -ItemType SymbolicLink -Path $Path -Target $Target | Out-Null
    } catch {
        Copy-Item -LiteralPath $Target -Destination $Path -Force
    }
}

function Install-ClaudeCode {
    Write-Host "Installing for Claude Code..."

    $commandsDir = Join-Path $HOME ".claude\commands"
    $claudeSkillsDir = Join-Path $HOME ".claude\skills"
    New-Item -ItemType Directory -Force -Path $commandsDir, $claudeSkillsDir | Out-Null
    Remove-StaleSkillLinks -LinkDir $claudeSkillsDir
    Remove-LegacyCopiedCommands -CommandsDir $commandsDir

    if ($NoClaudeCommands) {
        Remove-ClaudeCommandMirrors -CommandsDir $commandsDir
    } else {
        Remove-StaleSkillLinks -LinkDir $commandsDir
        Remove-StaleCopiedCommands -CommandsDir $commandsDir
    }

    $installedCommands = @()
    Get-ChildItem -LiteralPath $SkillsDir -Directory | ForEach-Object {
        $skillFile = Join-Path $_.FullName "SKILL.md"
        if (-not (Test-Path -LiteralPath $skillFile -PathType Leaf)) {
            return
        }

        $skillName = $_.Name
        if (-not $NoClaudeCommands) {
            $installedCommands += $skillName
            Set-FileLinkOrCopy -Path (Join-Path $commandsDir "$skillName.md") -Target $skillFile
            Ok "command: /$skillName"
        }
        Set-DirectoryLink -Path (Join-Path $claudeSkillsDir $skillName) -Target $_.FullName
        Ok "skill:   /$skillName (agent + slash command)"
    }

    if ($NoClaudeCommands) {
        Remove-Path -Path $ClaudeCommandsManifest -IgnoreMissing
    } else {
        Set-Content -Path $ClaudeCommandsManifest -Value $installedCommands
    }
}

function Install-SkillLinks {
    param(
        [string]$AgentName,
        [string]$TargetSkillsDir
    )

    Write-Host "Installing for $AgentName..."

    New-Item -ItemType Directory -Force -Path $TargetSkillsDir | Out-Null
    Remove-StaleSkillLinks -LinkDir $TargetSkillsDir

    Get-ChildItem -LiteralPath $SkillsDir -Directory | ForEach-Object {
        $skillFile = Join-Path $_.FullName "SKILL.md"
        if (-not (Test-Path -LiteralPath $skillFile -PathType Leaf)) {
            return
        }

        $skillName = $_.Name
        Set-DirectoryLink -Path (Join-Path $TargetSkillsDir $skillName) -Target $_.FullName
        Ok "skill: /$skillName"
    }
}

function Test-ClaudeCodeInstalled {
    return (Test-Path -LiteralPath (Join-Path $HOME ".claude") -PathType Container) -or
        (Test-Path -LiteralPath (Join-Path $HOME ".claude.json") -PathType Leaf) -or
        [bool](Get-Command claude -ErrorAction SilentlyContinue)
}

function Test-CodexInstalled {
    return (Test-Path -LiteralPath (Join-Path $HOME ".codex") -PathType Container) -or
        [bool](Get-Command codex -ErrorAction SilentlyContinue)
}

function Test-AntigravityInstalled {
    return (Test-Path -LiteralPath (Join-Path $HOME ".gemini") -PathType Container) -or
        ([bool]$env:LOCALAPPDATA -and (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA "Programs\Antigravity") -PathType Container)) -or
        ([bool]$env:ProgramFiles -and (Test-Path -LiteralPath (Join-Path $env:ProgramFiles "Antigravity") -PathType Container)) -or
        [bool](Get-Command agy -ErrorAction SilentlyContinue) -or
        [bool](Get-Command antigravity -ErrorAction SilentlyContinue)
}

if ($Help) {
    Usage
    exit 0
}

$explicitNoClaudeCommands = $NoClaudeCommands
if ($explicitNoClaudeCommands -and $ClaudeCommands) {
    throw "Use only one of -NoClaudeCommands or -ClaudeCommands."
}

if ($ClaudeCommands) {
    $NoClaudeCommands = $false
} else {
    $NoClaudeCommands = $true
}

$installClaude = $All -or (Test-ClaudeCodeInstalled)
$installCodex = $All -or (Test-CodexInstalled)
$installAntigravity = $All -or (Test-AntigravityInstalled)

if (-not $installClaude -and -not $installCodex -and -not $installAntigravity) {
    throw "No supported agents detected (Claude Code, Codex, Antigravity). Run with -All to install anyway."
}

Save-RepoPath
Normalize-OriginRemote
if ($installClaude) { Install-ClaudeCode } else { Write-Host "Skipping Claude Code (not detected)." }
if ($installCodex) { Install-SkillLinks -AgentName "Codex CLI" -TargetSkillsDir (Join-Path $HOME ".codex\skills") } else { Write-Host "Skipping Codex CLI (not detected)." }
if ($installAntigravity) { Install-SkillLinks -AgentName "Antigravity" -TargetSkillsDir (Join-Path $HOME ".gemini\config\skills") } else { Write-Host "Skipping Antigravity (not detected)." }

Write-Host ""
Write-Host "Done. Restart your agent session to pick up new skills."
