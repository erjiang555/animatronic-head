param([string]$KeilRoot = 'D:\Program Files\Keil_v5')
$ErrorActionPreference = 'Stop'
$pwmUv = Join-Path $KeilRoot 'UV4\UV4.exe'
$pwmFromElf = Join-Path $KeilRoot 'ARM\ARMCC\bin\fromelf.exe'
if (-not (Test-Path -LiteralPath $pwmUv)) { throw 'Keil not found; set -KeilRoot.' }
New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot 'Objects') -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot 'Listings') -Force | Out-Null
$pwmBuildStart = Get-Date
$pwmLog = Join-Path $PSScriptRoot 'Objects\build.log'
$pwmProcess = Start-Process -FilePath $pwmUv -WorkingDirectory $PSScriptRoot `
    -ArgumentList @('-r','PCA9685_CH15_Test.uvprojx','-t','PCA9685_CH15_Test','-o','Objects\build.log') `
    -WindowStyle Hidden -Wait -PassThru
if (-not (Test-Path -LiteralPath $pwmLog)) { throw 'Keil did not produce a build log.' }
$pwmLogText = Get-Content -LiteralPath $pwmLog -Raw
Write-Output $pwmLogText
if ($pwmProcess.ExitCode -ne 0) { throw "Keil build did not finish cleanly: $($pwmProcess.ExitCode)" }
if ($pwmLogText -match '(?im)\*\*\* Error:|Target not created\.|CreateProcess failed' -or
    $pwmLogText -notmatch '0 Error\(s\), 0 Warning\(s\)\.') {
    throw 'Keil log reports a build failure or warnings; firmware was not accepted.'
}
$pwmHex = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'Objects\PCA9685_CH15_Test.hex')
if ($pwmHex.LastWriteTime -lt $pwmBuildStart.AddSeconds(-2)) { throw 'HEX is stale.' }
Push-Location $PSScriptRoot
try {
    & $pwmFromElf --bin --output 'Objects\PCA9685_CH15_Test.bin' 'Objects\PCA9685_CH15_Test.axf'
    if ($LASTEXITCODE -ne 0) { throw 'BIN conversion failed.' }
} finally { Pop-Location }
Write-Output 'Built HEX and BIN. No device was programmed.'
