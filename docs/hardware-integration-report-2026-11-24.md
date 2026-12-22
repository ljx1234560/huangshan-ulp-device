# Historical hardware integration report — 2026-11-24

## Initial state and scope

The repository was on `integration/hardware` at `6925e29` (`origin/main` and local `main` were the same commit). The unfinished `git cherry-pick --no-commit 7d8e04b` had five unmerged paths: `CHALLENGELOG.md`, `scripts/test-unit.ps1`, `src/SConscript`, `src/ui/velapet_ui.c`, and `src/ui/velapet_ui.h`. The `backup/stash-20261110` branch still pointed to `7d8e04b`; `backup/local-work-20261124` still pointed to `ee4ef17`. The original stash was not touched. No commit, merge, push, branch creation, cherry-pick continuation, flash, or board operation was performed.

The newest main architecture, five-page UI, motion model, Web platform, BLE Sync v1 review gates, and PR #4 chat/animation fixes take precedence over the historical single-screen and BLE chat implementation. The historical logs below the archive heading in `CHALLENGELOG.md` record earlier board outcomes, not tests of this merged source.

## Conflict resolution

| Path | Resolution |
| --- | --- |
| `CHALLENGELOG.md` | Retained every main entry. Appended the unique historical 2026-10-27 to 2026-11-03 records under an archive heading, followed by this integration's own entry. The backup's pre-2026-10-27 content matched the common history and was not duplicated. |
| `scripts/test-unit.ps1` | Kept main's core, service, and motion tests and its native GCC to WSL fallback. The historical edit only changed fallback exception handling and was not needed for the observed host path. |
| `src/SConscript` | Kept main's UI, skin asset, font, app, and service globs; appended one `diagnostics/*.c` glob. No duplicate source glob was added. |
| `src/ui/velapet_ui.c` | Kept the modular router/service implementation and `ui_status`. The historical single-screen chat and fake EXP/steps state conflict with the current authoritative service snapshot and UI mailbox, so none of that code was copied. |
| `src/ui/velapet_ui.h` | Kept the current public API. Historical `velapet_ui_create` and `velapet_ui_poll` are unused in the current architecture and would be misleading public interfaces. |

## Review of all 24 backup paths

| Backup path | Result |
| --- | --- |
| `CHALLENGELOG.md` | Unique historical validation records retained as an archive; current integration recorded separately. |
| `README.md` | Historical description of a current 20-byte mailbox reverted because current firmware has the four-byte diagnostic characteristic and modular UI. |
| `docs/ai-integration.md` | Historical current-state claims reverted; future AI relay requires a reviewed transport and worker. |
| `docs/architecture.md` | Historical mailbox assertion reverted; existing architectural transport boundary retained. |
| `docs/hardware-validation.md` | Historical board-state rewrite reverted; added a dated integration note pointing to archived evidence and clearly marking the current image untested on board. |
| `host/ai-backend/.env.example` | Historical reserved Seedream setting reverted. Member four has newer image configuration on a separate branch; no credential was imported. |
| `host/ai-backend/README.md` | Historical Seedream statement reverted for the same ownership and version reason. |
| `host/ble-ai-bridge/README.md` | Preserved old Windows procedure with an explicit historical-only warning. |
| `host/ble-ai-bridge/bridge.py` | Preserved frame/parser/self-test code; a live run now requires `--legacy-mailbox` so it cannot silently target the current four-byte service. It does not implement BLE Sync v1. |
| `host/ble-ai-bridge/requirements.txt` | Preserved Bleak dependency for archival bridge self-test and old-image use. |
| `host/local-asr/device_asr.py` | Preserved PC offline ASR path: 16 kHz mono signed 16-bit PCM over serial, bounded length, ordered 32-byte chunks, FNV-1a verification, optional WAV, then local Whisper. Syntax checked; no board/model run this time. |
| `host/local-asr/requirements.txt` | Preserved pinned faster-whisper and pyserial dependencies. |
| `project/proj.conf` | Preserved HCPU audio enablement and disabled Bluetooth audio path. Firmware build passed. |
| `scripts/test-unit.ps1` | Main version retained, including all three test families and WSL fallback. |
| `src/SConscript` | Adapted current build with diagnostic source glob. |
| `src/diagnostics/README.md` | Preserved speaker/mic guidance and added serial ASR capture scope, timeout, and consent note. |
| `src/diagnostics/asr_capture.c` | Preserved bounded three-second PCM collection, 120-second arm timeout, hex serial transfer, and FNV checksum. Compiled into firmware; no current board capture. |
| `src/diagnostics/mic_test.c` | Preserved bounded microphone level diagnostic; compiled, not run on current board image. |
| `src/diagnostics/speaker_test.c` | Preserved bounded 1.5-second tone and 16 KiB audio cache; compiled, not run on current board image. |
| `src/main.c` | Removed obsolete `velapet_ui_poll()` call; current LVGL handler and BLE initialization retained. |
| `src/services/ble_service.c` | Removed the historical 20-byte mailbox conversion. Current four-byte diagnostic GATT characteristic and advertising behavior retained. |
| `src/services/ble_service.h` | Removed the old chat APIs and reply buffer definition; current BLE public interface retained. |
| `src/ui/velapet_ui.c` | Current modular UI implementation retained, including PR #4 behavior in `ui_chat.c` and `ui_anim.c` elsewhere. |
| `src/ui/velapet_ui.h` | Current UI API retained. |

The backup's legacy bridge code is available for study and for an explicit historical-image run, but it is **not** a working feature of this integration firmware. Its four-byte header, 20-byte mailbox, single-byte sequence, polling, and short ASCII replies are not BLE Sync v1 frames (16-byte header plus CRC, fragmentation, ACK/NACK, separate GATT characteristics). Replacing the diagnostic characteristic would also violate the BLE Sync v1 rule that the diagnostic GATT path remain intact. The old chunk receiver has no full fragment identity, bounded retry policy, authorization gate, or worker ownership matching the November 24 decision. It must not be wired to the current UI or added alongside Sync v1 without an approved common routing design.

The current `ui_chat.c` uses `ui_ai_bridge` request/result mailboxes and an LVGL timer. The member-four branch's `velapet_ai_chat` worker uses a transport-neutral `vp_net_chat_adapter_t`, copies the service snapshot, processes requests outside the LVGL thread, and returns results by request ID. It is not on main and was inspected read-only; it was not merged here. A later BLE AI adapter should implement that reviewed worker boundary against a single agreed protocol and must preserve the offline reply from PR #4.

## Compatibility and verification

- **Audio:** HCPU audio configuration, SDK `audio_server.h` APIs, diagnostic command exports, and source registration compiled in the target firmware. Physical speaker/mic signal and serial PCM integrity still need a current-image board run. Only one audio client should be used at a time during diagnostics.
- **ASR:** The host tool's expected `asr-data` offsets, byte count, rate, and FNV hash match the device diagnostic output. Local model inference and real serial throughput were not exercised during this integration.
- **BLE/AI/UI:** The current four-byte BLE diagnostic service and five-page UI remain in place. No new live AI transport was claimed. The current offline UI path is preserved. BLE Sync v1 remains a host/candidate implementation with six outstanding gates in `docs/motion-decisions-2026-11-24.md`.
- **Tests:** `scripts/test-unit.ps1` passed outside the restricted environment: core 5, service 6, motion 7 cases. `scripts/build.ps1` passed for `sf32lb52-lchspi-ulp` with existing SDK/linker warnings. `bridge.py --self-test` passed. Python syntax checks passed for bridge and local ASR. `git diff HEAD --check` passed. The restricted environment initially blocked GCC with Windows error 623 and WSL with access denied; rerunning the authorized tests outside that restriction succeeded.
- **Hardware:** No Flash, board, serial, BLE radio, audio, or cloud/provider operation was performed. Historical 2026-11-03 audio and BLE observations remain historical evidence only.

The only additional content outside the backup's 24 paths is this report. Changes in `docs/hardware-validation.md`, the bridge guard, and the diagnostics README clarify the exact integration state.

Final Git check: `integration/hardware` has no unmerged paths or conflict markers. The reviewed changes are staged, with no unstaged or untracked files. `git diff HEAD --stat` reports 14 files changed, 1,317 insertions and one deletion; the net code delta excludes obsolete single-screen UI and 20-byte GATT mailbox code. `git diff HEAD --check` and `git diff --cached --check` passed. The backup branches and original stash remain present. No final commit was made.

## Human review and board plan

Hardware, watch UI, and AI/backend owners should review the BLE AI routing boundary and decide whether it shares the eventual Sync v1 transport. Close the six Sync v1 gates (record codec, ABI/RAM, record ID lifetime, worker ownership, MTU/NACK, authorization) before enabling it on the device. The member-four worker and backend should be reviewed in its own branch before any AI adapter is attached. No historical Seedream configuration was included here.

After approval for a separately reviewed board flash: confirm board identity and backup, build the reviewed source, flash through the repository's controlled script, confirm five-page UI and PR #4 fallback/animation, verify four-byte BLE diagnostic read/write and independent radio discovery, run a bounded speaker tone with human listening, run mic level checks with deliberate sound, capture one three-second serial PCM sample with consent, check its length/hash and local ASR transcript, then confirm cleanup and normal BLE/UI operation. Record the exact image hash, port, physical observations, and any recovery actions in the changelog. This plan has not been executed.

Suggested commit message after review: `feat(hardware): restore bounded audio diagnostics and archive legacy BLE AI work`

Suggested PR summary: Restore HCPU audio configuration, speaker/mic/serial ASR diagnostics, and offline PC ASR tooling. Retain historical BLE AI bridge for reference with an explicit old-image guard. Keep current modular UI, four-byte BLE diagnostics, motion tests, and PR #4 fixes. Report host build/test results and request hardware, watch, and AI reviews; live BLE AI routing and board validation remain follow-up work.
