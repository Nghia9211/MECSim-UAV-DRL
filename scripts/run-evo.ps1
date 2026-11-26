param(
    [Parameter(Mandatory=$true)][ValidateSet('h6','h7')][string]$Mode,
    [Parameter(Mandatory=$true)][string]$Output,
    [ValidateSet('cmaes','ga','de')][string]$Algorithm = 'cmaes',
    [ValidateSet('linear','mlp8')][string]$Policy = 'linear',
    [ValidateRange(0,2147483647)][int]$Seed = 0,
    [ValidateRange(1,256)][int]$Workers = 6,
    [switch]$Smoke,
    [switch]$Offline,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Push-Location $repo
try {
    if ($env:PYTHON) { $python = $env:PYTHON }
    elseif (Test-Path '.venv-drl\Scripts\python.exe' -PathType Leaf) { $python = '.venv-drl\Scripts\python.exe' }
    elseif (Test-Path '.venv-drl/bin/python' -PathType Leaf) { $python = '.venv-drl/bin/python' }
    else { throw 'Missing .venv-drl Python; set PYTHON explicitly' }

    $argsList = @('-u','-m','drl.mec_evo','train','--out',$Output,'--algo',$Algorithm,
        '--policy',$Policy,'--seed',"$Seed",'--workers',"$Workers")
    if ($Mode -eq 'h7') { $argsList += @('--objective','energy-constrained','--dvr-cap','0.05') }
    else { $argsList += @('--objective','dvr') }
    if ($Smoke) { $argsList += @('--budget','6','--episodes','1','--popsize','6','--val-every','6') }
    else { $argsList += @('--budget','57600','--episodes','16','--popsize','24','--val-every','3840') }

    if ($DryRun) {
        Write-Output "Working directory: $repo"
        Write-Output ("Command: {0} {1}" -f $python, ($argsList -join ' '))
        return
    }
    if ((Test-Path $Output) -or (Test-Path "$Output.log")) {
        throw 'Output or log already exists; choose a new -Output. Nothing was deleted.'
    }
    & $python -c 'import numpy'
    if ($LASTEXITCODE -ne 0) { throw 'Python environment is missing numpy' }
    if ($Algorithm -eq 'cmaes') {
        & $python -c 'import cma'
        if ($LASTEXITCODE -ne 0) {
            throw 'CMA-ES requires cma from drl/requirements.txt in the selected Python environment'
        }
    }
    & "$PSScriptRoot\build-mec.ps1" -Offline:$Offline
    $parent = Split-Path -Parent $Output
    if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    $exitCode = 1
    try {
        & $python @argsList 2>&1 | Tee-Object -FilePath "$Output.log"
        $exitCode = $LASTEXITCODE
        if ($exitCode -ne 0) { throw "Evolutionary training failed: $exitCode" }
    } finally {
        if (Test-Path $Output -PathType Container) {
            Set-Content -Encoding ascii -Path (Join-Path $Output 'launcher-exit-code.txt') -Value $exitCode
        }
    }
} finally {
    Pop-Location
}
