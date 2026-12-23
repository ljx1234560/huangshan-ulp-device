# Windows 共享中继

2026-12-22 集成固件启用 `CONFIG_VELAPET_LEGACY_BLE_RELAY`，保留 4 字节诊断、20 字节 AI 信箱并新增 20 字节实况特征。共享中继使用同一台 Windows 电脑的同一蓝牙适配器。浏览器直接读实况，只有中继向 AI 信箱写入消息和转写。音频采集仍需 USB。未验证不同主机同时连接。

## 启动

已运行共享管理端时，直接按[网页操作说明](../web/docs/WEB_BLUETOOTH.md)使用。首次部署时从产品仓库根目录执行以下步骤。

1. 用 `./scripts/ports.ps1` 确认唯一板卡。中继尚未占用调试串口时，用 `./scripts/serial-command.ps1 -Port COMx -Command ble_test` 核对当日手表、设备地址和广播。再执行 `./scripts/serial-command.ps1 -Port COMx -Command live_status` 观察版本、有效标志和序号。将已确认的地址、串口名、已缓存 faster-whisper base 模型的目录分别赋予当前进程的 `VELAPET_SCAN_ADDRESS`、`VP_VOICE_PORT`、`VP_MODEL_ROOT`。不要提交这些值。结束旧独占中继后再运行共享中继。
2. 按[产品后端说明](../ai-backend/README.md)在独立的后端环境启动 `python host/ai-backend/run.py`。下方示例用回环端口 8000，按实际端口修改。设备凭证通过进程环境变量 `VELAPET_DEVICE_TOKEN` 注入中继，并与后端允许的 `VELAPET_DEVICE_TOKENS` 匹配。模型密钥只在后端。
3. 在 Windows Python 隔离环境安装 `python -m pip install -r host/local-asr/requirements-session.txt`。使用已安装前端依赖的项目，执行以下命令。省略 `--admin-port` 时只运行中继。

```powershell
pnpm --dir host/web --filter @velapet/admin build
if ($LASTEXITCODE) { throw 'Admin build failed' }
$control = Join-Path 'test-results' ('shared-' + (Get-Date -Format yyyyMMdd-HHmmss))
New-Item -ItemType Directory -Path $control | Out-Null
New-Item -ItemType File -Path (Join-Path $control 'live') | Out-Null
python host/ble-ai-bridge/watch_session.py --address $env:VELAPET_SCAN_ADDRESS --voice-port $env:VP_VOICE_PORT --model-root $env:VP_MODEL_ROOT --control $control --port 8000 --admin-port 18555
```

4. 等待 `CONNECTED` 和 `VOICE_READY`。打开[本机共享管理端](http://127.0.0.1:18555/bluetooth)。点「临时开启广播」只在中继空闲时生效，5 秒内未被处理的请求失效。浏览器选表后中继自动重新加入，不需要重启模型或后端。控制目录中有 `live` 时发送给后端，缺少该文件时仅返回固定测试文本。要结束运行可在同一目录新建空文件 `stop`。共享预览跟随中继进程退出。该页面用于本机演示，不代理完整 Web 后台 API。

## 实机复核

先用 `python -m unittest discover -s host/ble-ai-bridge/tests` 和 `python -m unittest discover -s host/local-asr/tests` 检查共享模式、页面控制和语音传输。在已连接中继时，从另一终端运行 `python tests/hardware-in-loop/check_live_watch.py`，需要同一 `VELAPET_SCAN_ADDRESS`。该测试仅从实时特征读 6 次，不触发对话。浏览器直连与说话回传仍需分别实测。

[shared_gatt.py](shared_gatt.py) 在枚举特征前显式以 `SHARED_READ_AND_WRITE` 打开目标服务。发现 `SHARING_VIOLATION` 时先排查旧中继，避免两个 AI 消费者同时处理一个信箱。使用手表按键激活转写时，接收线程持续监听 CH340，BLE 轮询任务依次处理语音和聊天信箱。后台只记录状态、来源和字节数。未提供设备级身份认证，请限受控开发环境使用。

## 历史记录

以下是早期镜像的测试流程，不适用于上述共享联调。BLE Sync v1 使用另一套配置与中继。

# VelaPet BLE AI bridge: Windows quick connection

> Historical procedure only (2026-10-27 to 2026-11-03). The current firmware
> keeps the four-byte diagnostic GATT characteristic and the modular chat UI.
> This bridge expects the earlier 20-byte chat mailbox and cannot operate with
> the current firmware or BLE Sync v1. The commands below document the old
> validation; do not use them as a current bring-up procedure. Future AI relay
> work should follow the shared BLE v1 review and the UI AI worker handoff.

## Current firmware: bounded watch greeting test

`current_bridge.py` uses a separate 20-byte chat characteristic (UUID ending in
`0003`) added to the current RT-Thread image. The original four-byte diagnostic
characteristic (ending in `0002`) stays available. This is a development relay,
not the reviewed BLE Sync v1 service or a general secure AI transport. The test
relay accepts only the watch's fixed **打招呼** action: it rejects custom text and
other actions before any provider request. Its backend JSON has the fixed device
ID and `NOVA` name, with no live health or motion data.

From the product repository root, with the current test firmware already on the
board and the ignored backend `.env` configured:

```powershell
.\test-results\ai-backend-venv-host\Scripts\python.exe host\ai-backend\run.py
.\test-results\bleak-venv\Scripts\python.exe host\ble-ai-bridge\current_bridge.py --address '<address from scan>' --once
```

Obtain the address with `scripts/ble-scan.py`, then open the watch chat page and
tap **打招呼** once. The bridge prints `CONNECTED`, `REQUEST`, and `DELIVERED`;
the board logs `[ble-ai] request=PASS` and `[ble-ai] result=PASS`. The UI should
show the returned bubble. A bridge connection alone does not validate the UI.
The bridge is deliberately one-shot and exits after that request. The backend
listens on loopback only. For a future broader relay, agree on BLE authentication,
message privacy, current UI data context, and review the shared protocol first.

The PC bridge holds a direct BLE GATT connection to the SF32LB52 board. When the watch sends a chat request, the PC calls the **loopback** AI backend and returns a short ASCII reply in 20-byte frames. This does not give the board IP networking. Keep the model key in ignored `host/ai-backend/.env`, never in firmware or a command line.

Run the commands from the product repository root in PowerShell. Replace `COMx` and `<address>` with values found **today**; ports can change. Do not guess the board port or BLE address.

## 1. Check the board

Connect power and the CH340 debug USB cable. Identify the CH340 port and query BLE:

```powershell
.\scripts\ports.ps1
.\scripts\serial-command.ps1 -Port COMx -Command 'ble_test'
```

A ready board reports `powered=1 advertising=1 connected=0`, `name=VelaPet-BLE`, and an `address`. If `advertising=0`, open a 300-second window with `ble_test start`. The firmware's `advertising=1` flag alone does not prove that a radio signal is present.

```powershell
.\scripts\serial-command.ps1 -Port COMx -Command 'ble_test start'
```

## 2. Discover the board from the PC

Use an isolated Python environment with Bleak. To create one with a working local Python executable:

```powershell
python -m venv test-results\bleak-venv
.\test-results\bleak-venv\Scripts\python.exe -m pip install -r host\ble-ai-bridge\requirements.txt
.\test-results\bleak-venv\Scripts\python.exe scripts\ble-scan.py --seconds 20 --name VelaPet-BLE
```

The ignored `test-results/bleak-venv` is already prepared on the current development PC. If `python` resolves to a Windows Store alias that cannot run, select an installed Python executable for the one-time `-m venv` step; the remaining commands use the local environment directly.

Use the address in `BLE_SCAN result=FOUND`. On 2026-11-03, this board reported `<BLE-address>`; that is an example, not a constant. If the PC scan fails, check whether a phone BLE scanner sees `VelaPet-BLE`.

### If neither phone nor PC can see it

On 2026-11-03, the board still reported `advertising=1`, but `ble_test stop` returned `status=1`, and renewing advertising did not restore discovery. A board reset did. Use the board's normal reset control or power cycle. On the already verified CH340 debug adapter, this 150 ms RTS pulse also worked:

```powershell
$port = [System.IO.Ports.SerialPort]::new('COMx', 1000000, 'None', 8, 'One')
$port.DtrEnable = $false
$port.RtsEnable = $false
try {
    $port.Open()
    $port.RtsEnable = $true
    Start-Sleep -Milliseconds 150
    $port.RtsEnable = $false
} finally {
    if ($port.IsOpen) { $port.Close() }
    $port.Dispose()
}
```

Use the pulse only after identifying the board's CH340 port. It resets the running application without writing flash. Wait for `BLE ready`, `service=PASS`, and `advertising=PASS`, then repeat the independent scan. If only the PC cannot see the board, investigate the Windows Bluetooth scan path.

## 3. Start the local AI backend

In terminal A, use the configured, ignored `.env` described in `host/ai-backend/README.md`:

```powershell
.\test-results\ai-backend-venv-host\Scripts\python.exe host\ai-backend\run.py
```

In another terminal, verify the health and loopback bind:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Get-NetTCPConnection -State Listen -LocalPort 8000 | Select-Object LocalAddress,LocalPort
```

Require `status=ok` and `LocalAddress=127.0.0.1`. Health reports configured provider, not a live model result. If backend authentication is enabled, set `VELAPET_DEVICE_TOKEN` in terminal B's environment using the separate device token; do not put it in the command line.

## 4. Hold the BLE connection

In terminal B, use the address returned by the scan:

```powershell
.\test-results\bleak-venv\Scripts\python.exe host\ble-ai-bridge\bridge.py --address <address>
```

Wait for `BLE_AI_BRIDGE state=CONNECTED`. Verify on the board:

```powershell
.\scripts\serial-command.ps1 -Port COMx -Command 'ble_test'
```

The board must report `connected=1 advertising=0`. Leave terminals A and B running for chat. Each `CHAT` or `AGAIN` tap can make a provider request and consume account quota. A completed request logs `state=REQUEST`, `state=AI_REPLY source=deepseek` (or `local_fallback`), and `state=DELIVERED`; the board logs `[ble-chat] response=PASS` and `[ui-chat] reply=PASS`.

The bridge retries every 3 seconds after a connection or polling failure. After a board reset, expect `state=RETRY`, then `state=CONNECTING` and `state=CONNECTED`. If retries continue and neither phone nor PC can see the board, use the reset and rescan procedure above.

Use `--once` to exit after one handled chat request, or `--self-test` to check framing without Bluetooth or a provider call. Stop the foreground bridge and backend with Ctrl+C. On disconnect, verify the board returns to `advertising=1 connected=0` if needed.

## Verified result

On 2026-11-03, after a board reset, the PC scan found the board at -25 dBm; Bleak connected and read the 20-byte GATT characteristic. The persistent bridge connected, recovered automatically after one deliberate board reset, and delivered live DeepSeek replies. The pre-reset stale advertising state remains unexplained; `CHALLENGELOG.md` records the evidence.
