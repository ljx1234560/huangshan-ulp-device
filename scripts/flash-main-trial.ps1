[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param([Parameter(Mandatory = $true)][string]$Port)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\common.ps1"
. "$PSScriptRoot\env.ps1"

$config = Get-HuangshanProjectConfig
$resolvedPort = Resolve-HuangshanSerialPort -Port $Port
$identity = Get-HuangshanSerialPorts |
    Where-Object { $_.Port -eq $resolvedPort } | Select-Object -First 1
if ($null -eq $identity -or -not $identity.LikelyBoard) {
    throw "$resolvedPort is not identified as a CH340-like board port. Verify the device before flashing."
}

$buildDir = Join-Path (Get-HuangshanRepoRoot) "project\build_$($config.Board)_$($config.Cpu)"
$imagePath = Join-Path $buildDir 'main.bin'
$mainAddress = '0x12020000'
$mainSize = 0x800000
if (-not (Test-Path -LiteralPath $imagePath -PathType Leaf)) {
    throw "Missing main image: $imagePath. Run scripts\build.ps1 first."
}
$image = Get-Item -LiteralPath $imagePath
if ($image.Length -le 0 -or $image.Length -gt $mainSize) {
    throw "Main image size $($image.Length) is outside the 8 MiB code partition."
}

$backupDir = Join-Path (Get-HuangshanRepoRoot) 'releases'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupPath = Join-Path $backupDir "pre-voice-trial-$stamp-main-8MiB.bin"
if (Test-Path -LiteralPath $backupPath) { throw "Backup already exists: $backupPath" }

$imageHash = (Get-FileHash -LiteralPath $imagePath -Algorithm SHA256).Hash
Write-Host "Board port: $resolvedPort ($($identity.Description))"
Write-Host "New main: $imagePath ($($image.Length) bytes, SHA-256 $imageHash)"
Write-Host "Address: $mainAddress; partition: 8 MiB; bootloader/ftab untouched"
Write-Host "Backup: $backupPath"

if ($PSCmdlet.ShouldProcess($resolvedPort,
        'Read the current 8 MiB main partition, then flash and verify only main.bin')) {
    New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
    # The CH340/stub can time out near the end of one 8 MiB read. Read two
    # bounded regions and concatenate only after both parts are complete.
    $partSize = 0x400000
    $partPaths = @()
    for ($index = 0; $index -lt 2; $index++) {
        $partPath = "$backupPath.part$index"
        $partAddress = ('0x{0:X8}' -f (0x12020000 + $index * $partSize))
        if (Test-Path -LiteralPath $partPath) { throw "Backup part already exists: $partPath" }
        & sftool -p $resolvedPort -c $config.Chip -m nor read_flash "${partPath}@${partAddress}:$partSize"
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $partPath -PathType Leaf) -or
            (Get-Item -LiteralPath $partPath).Length -ne $partSize) {
            throw "Backup part $index failed; no write attempted."
        }
        $partPaths += $partPath
    }
    $destination = [System.IO.File]::Create($backupPath)
    try {
        foreach ($partPath in $partPaths) {
            $source = [System.IO.File]::OpenRead($partPath)
            try { $source.CopyTo($destination) }
            finally { $source.Dispose() }
        }
    }
    finally { $destination.Dispose() }
    if (-not (Test-Path -LiteralPath $backupPath -PathType Leaf) -or
        (Get-Item -LiteralPath $backupPath).Length -ne $mainSize) {
        throw 'Backup size mismatch; no write attempted.'
    }
    foreach ($partPath in $partPaths) { Remove-Item -LiteralPath $partPath }
    $backupHash = (Get-FileHash -LiteralPath $backupPath -Algorithm SHA256).Hash
    Write-Host "Backup verified: SHA-256 $backupHash"

    & sftool -p $resolvedPort -c $config.Chip -m nor write_flash --verify "${imagePath}@${mainAddress}"
    if ($LASTEXITCODE -ne 0) {
        throw "Main flash failed with exit code $LASTEXITCODE. Backup: $backupPath (SHA-256 $backupHash)"
    }
    Write-Host "Main flash verified. Recovery image: $backupPath (SHA-256 $backupHash)"
}
