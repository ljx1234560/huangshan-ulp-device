> 2026-12-15 集成说明：以下为历史中继及快照记录。默认固件只提供诊断通道。current_bridge.py 需要 CONFIG_VELAPET_LEGACY_BLE_RELAY，BLE Sync v1 使用 CONFIG_VELAPET_AI_BLE_CHAT 和 Web 中继。两者不能混用。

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
