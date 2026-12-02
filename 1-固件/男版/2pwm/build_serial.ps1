param([string]$KeilRoot = 'D:\Program Files\Keil_v5')
$ErrorActionPreference = 'Stop'
# Low-memory rebuild for this STM32F103RCT6 ARMCC5 target. One tool at a time.
$pwmTools = Join-Path $KeilRoot 'ARM\ARMCC\bin'
$pwmLog = Join-Path $PSScriptRoot 'Objects\build.log'
$pwmBuildStarted = Get-Date
foreach ($pwmTool in @('armcc.exe','armasm.exe','armlink.exe','fromelf.exe')) {
    if (-not (Test-Path -LiteralPath (Join-Path $pwmTools $pwmTool))) { throw "Missing $pwmTool" }
}
New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot 'Objects') -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot 'Listings') -Force | Out-Null
Set-Content -LiteralPath $pwmLog -Value 'Sequential ARMCC5 full rebuild; no hardware programming.'
function Invoke-PwmTool([string]$Tool, [string[]]$ToolArgs) {
    $pwmToolOutput = & (Join-Path $pwmTools $Tool) @ToolArgs 2>&1
    $pwmExit = $LASTEXITCODE
    $pwmToolText = ($pwmToolOutput | Out-String)
    if ($pwmToolText.Trim()) {
        Write-Output $pwmToolText
        Add-Content -LiteralPath $pwmLog -Value $pwmToolText
    }
    if ($pwmExit -ne 0 -or $pwmToolText -match '(?im)\b(?:warning|fatal error|error):') {
        throw "$Tool failed or reported warnings; firmware was not accepted."
    }
}
[xml]$pwmProject = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'PCA9685_CH15_Test.uvprojx') -Raw
$pwmTarget = $pwmProject.Project.Targets.Target | Where-Object { $_.TargetName -eq 'PCA9685_CH15_Test' }
if ($pwmTarget.TargetOption.TargetCommonOption.Device -ne 'STM32F103RC' -or
    $pwmTarget.TargetOption.TargetArmAds.Cads.Optim -ne '4' -or
    $pwmTarget.TargetOption.TargetArmAds.Cads.uC99 -ne '1') {
    throw 'Target options changed; review sequential compiler settings.'
}
$pwmControls = $pwmTarget.TargetOption.TargetArmAds.Cads.VariousControls
$pwmCompilerArgs = @('-c','--cpu','Cortex-M3','--c99','-O3','-g','--apcs=interwork','--split_sections','-D__MICROLIB')
foreach ($pwmDefine in $pwmControls.Define.Split(',')) { $pwmCompilerArgs += '-D' + $pwmDefine }
foreach ($pwmInclude in $pwmControls.IncludePath.Split(';')) { $pwmCompilerArgs += @('-I',$pwmInclude) }
$pwmObjects = @()
Push-Location $PSScriptRoot
try {
    Invoke-PwmTool 'armcc.exe' @('--vsn')
    foreach ($pwmSource in $pwmTarget.Groups.Group.Files.File) {
        if ($pwmSource.FileType -notin @('1','2')) { continue }
        $pwmObject = '.\Objects\' + [IO.Path]::GetFileNameWithoutExtension($pwmSource.FileName) + '.o'
        if ($pwmObjects -contains $pwmObject) { throw 'Duplicate object filename.' }
        $pwmObjects += $pwmObject
        $pwmStep = 'Compiling ' + $pwmSource.FilePath
        Write-Output $pwmStep
        Add-Content -LiteralPath $pwmLog -Value $pwmStep
        if ($pwmSource.FileType -eq '1') {
            Invoke-PwmTool 'armcc.exe' ($pwmCompilerArgs + @('-o',$pwmObject,$pwmSource.FilePath))
        } else {
            Invoke-PwmTool 'armasm.exe' @('--cpu','Cortex-M3','-g','--apcs=interwork','--pd','__MICROLIB SETA 1','-o',$pwmObject,$pwmSource.FilePath)
        }
        if ((Get-Item -LiteralPath $pwmObject).LastWriteTime -lt $pwmBuildStarted.AddSeconds(-2)) {
            throw "Object is stale: $pwmObject"
        }
    }
    $pwmScatter = @'
LR_IROM1 0x08000000 0x00040000 {
  ER_IROM1 0x08000000 0x00040000 {
    *.o (RESET, +First)
    *(InRoot$$Sections)
    .ANY (+RO)
    .ANY (+XO)
  }
  RW_IRAM1 0x20000000 0x0000C000 {
    .ANY (+RW +ZI)
  }
}
'@
    Set-Content -LiteralPath '.\Objects\PCA9685_CH15_Test.sct' -Value $pwmScatter -Encoding ascii
    Invoke-PwmTool 'armlink.exe' (@('--cpu','Cortex-M3','--library_type=microlib','--strict','--scatter',
        '.\Objects\PCA9685_CH15_Test.sct','--map','--symbols','--info','sizes,totals,unused,veneers',
        '--list','.\Listings\PCA9685_CH15_Test.map','-o','.\Objects\PCA9685_CH15_Test.axf') + $pwmObjects)
    Invoke-PwmTool 'fromelf.exe' @('--i32combined','--output','.\Objects\PCA9685_CH15_Test.hex','.\Objects\PCA9685_CH15_Test.axf')
    Invoke-PwmTool 'fromelf.exe' @('--bin','--output','.\Objects\PCA9685_CH15_Test.bin','.\Objects\PCA9685_CH15_Test.axf')
    foreach ($pwmExtension in @('axf','hex','bin')) {
        if ((Get-Item -LiteralPath ('.\Objects\PCA9685_CH15_Test.' + $pwmExtension)).LastWriteTime -lt $pwmBuildStarted.AddSeconds(-2)) {
            throw "Firmware output is stale: $pwmExtension"
        }
    }
    $pwmSuccess = '0 Error(s), 0 Warning(s). Built HEX and BIN sequentially. No device was programmed.'
    Add-Content -LiteralPath $pwmLog -Value $pwmSuccess
    Write-Output $pwmSuccess
} finally { Pop-Location }
