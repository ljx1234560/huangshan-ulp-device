param(
    [Parameter(Mandatory)][string]$CJsonDir,
    [string]$Compiler = 'gcc'
)
$ErrorActionPreference = 'Stop'
$CJsonDir = (Resolve-Path -LiteralPath $CJsonDir).Path
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root 'test-results/watch-ble.exe'
New-Item -ItemType Directory -Force (Split-Path -Parent $out) | Out-Null
Push-Location $root
try {
    $protocol = 'host/web/firmware/sf32lb52-sync'
    $flags = @('-std=c99', '-Wall', '-Wextra', '-Werror', '-DVELAPET_AI_BLE_CHAT=1',
              '-DVP_CHAT_JSON_HOST_TEST=1', '-Itests/ai-chat-host/ble-stubs',
              '-Isrc/app', '-Isrc/services', '-Isrc/ui', "-I$protocol", "-I$CJsonDir")
    & $Compiler @flags tests/ai-chat-host/test_watch_ble.c src/services/vp_ble_chat_gatt.c src/services/vp_chat_json.c "$protocol/velapet_sync_protocol.c" (Join-Path $CJsonDir 'cJSON.c') -o $out
    if ($LASTEXITCODE -ne 0) { throw 'Watch BLE host build failed' }
    & $out
    if ($LASTEXITCODE -ne 0) { throw 'Watch BLE host test failed' }
} finally {
    Pop-Location
}
