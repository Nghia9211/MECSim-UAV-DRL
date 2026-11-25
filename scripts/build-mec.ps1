param([switch]$Offline)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Push-Location $repo
try {
    $mavenArgs = @('-q', 'compile', 'exec:java', '-Dexec.mainClass=uav.mec.MecGymBridge',
        '-Dexec.classpathScope=compile', '-Dexec.args=--classpath')
    if ($Offline) { $mavenArgs = @('-o') + $mavenArgs }
    & mvn @mavenArgs
    if ($LASTEXITCODE -ne 0) { throw "Java build failed: $LASTEXITCODE" }
    $java = (Get-Content -Raw 'target/drl-java.txt').Trim()
    Write-Host "Built MecGymBridge classpath with $java"
} finally {
    Pop-Location
}
