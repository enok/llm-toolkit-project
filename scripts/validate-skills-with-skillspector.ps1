#Requires -Version 5.1
<#
.SYNOPSIS
  Run SkillSpector static validation across all toolkit skills.
.NOTES
  Runs from the toolkit root (the .py takes the current directory as the repository root),
  like validate-skills-with-skillspector.sh, so it works from any working directory.
#>
[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArgs
)

$ErrorActionPreference = 'Stop'

$ScriptDir = $PSScriptRoot
$script = Join-Path $ScriptDir 'validate-skills-with-skillspector.py'
$toolkitRoot = Split-Path -Parent $ScriptDir

# Order matters on Windows, as in kb.ps1: the py launcher first, then python, then python3,
# skipping the Microsoft Store stub under WindowsApps (found on PATH but runs nothing).
$pythonExe = $null
$pythonArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    $pythonExe = 'py'
    $pythonArgs = @('-3')
} else {
    foreach ($name in @('python', 'python3')) {
        $candidate = Get-Command $name -ErrorAction SilentlyContinue
        if ($candidate -and $candidate.Source -notmatch '[\\/]WindowsApps[\\/]') {
            $pythonExe = $candidate.Source
            break
        }
    }
}
if (-not $pythonExe) {
    throw 'Python 3 is required to run SkillSpector validation.'
}

Push-Location $toolkitRoot
try {
    & $pythonExe @pythonArgs $script @RemainingArgs
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($code -ne 0) {
    throw "SkillSpector validation failed with exit code $code."
}
