[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$SdkRoot,
    [switch]$Clone
)
$ErrorActionPreference = 'Stop'
$lock = ConvertFrom-StringData (Get-Content (Join-Path $PSScriptRoot '../sdk.lock') -Raw)
function Invoke-CheckedGit {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "Git failed: $args" }
}
if ($Clone) {
    if (Test-Path -LiteralPath $SdkRoot) { throw "Choose a new SDK directory." }
    Invoke-CheckedGit clone --no-checkout -- $lock.repository $SdkRoot
    Invoke-CheckedGit -C $SdkRoot checkout --detach $lock.commit
    Invoke-CheckedGit -C $SdkRoot submodule update --init -- middleware/bluetooth
}
$bt = Join-Path $SdkRoot 'middleware/bluetooth'
if ($Clone) {
    Invoke-CheckedGit -C $bt checkout --detach $lock.bluetooth_worktree_commit
}
foreach ($item in @(
    @{ Path=$SdkRoot; Commit=$lock.commit },
    @{ Path=$bt; Commit=$lock.bluetooth_worktree_commit }
)) {
    $actual = Invoke-CheckedGit -C $item.Path rev-parse HEAD
    if ($actual -ne $item.Commit) { throw "Unexpected HEAD in $($item.Path): $actual" }
    Invoke-CheckedGit -C $item.Path diff --quiet --ignore-submodules=all HEAD --
    Write-Host "Verified tracked files and HEAD: $actual"
}
