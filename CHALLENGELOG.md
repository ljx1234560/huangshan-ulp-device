# CHALLENGELOG

This chronological handoff log is the first file to read before working in this repository. Append a new entry at the end of every work session. Keep facts, observations, and unverified assumptions separate.

Each entry should contain:

- Objective and scope
- Decisions and assumptions
- Files changed
- Validation performed and concrete results
- Final board and firmware state
- Remaining risks or manual checks
- Recommended next action

## 2026-10-22 - Repository baseline and first board connection

### Objective

Create a product repository for the Huangshan SF32LB52-ULP board, connect it to the installed SiFli development environment, and prove that the host can communicate with the board.

### Decisions

- Product repository: `E:\projects\huangshan-ulp-device`
- External SDK: `E:\projects\OpenSiFli\SiFli-SDK`
- Default board: `sf32lb52-lchspi-ulp`
- Debug serial rate: 1,000,000 baud
- Vendor SDK remains external and unmodified.

### Changes

- Created the repository structure for firmware, board files, hardware, mechanical files, scripts, tests, assets, releases, and documentation.
- Added environment, doctor, build, flash, port, serial monitor, and serial command scripts.
- Corrected serial enumeration so the real-time .NET COM list is authoritative and CIM/PnP only supplies metadata. This fixed a stale `Win32_SerialPort` result that omitted a newly attached board.

### Validation

- Built the HCPU target successfully. Produced `bootloader.bin` (57,732 bytes), `main.bin` (309,852 bytes), and `ftab.bin` (11,288 bytes).
- Detected `USB-SERIAL CH340 (COM8)`, USB `VID_1A86&PID_7523`, driver `CH341SER_A64`, status OK.
- Opened COM8 at 1,000,000 baud, sent an RTS reset, and received a valid SiFli boot log.
- Sent `list_device` and received the RT-Thread device list, proving bidirectional UART communication.

### Final state

- No firmware was flashed. The board remained on its existing SiFli 2.4.0 factory/example image built on 2025-05-23 (`df3a06ea`).

### Next action

- Review the product documents and establish a repeatable, non-destructive hardware baseline before replacing the existing image.

## 2026-10-22 - Platform decision, legacy-code intake, and hardware baseline

### Objective

Adopt the non-openVela product direction, inspect the project documents and prior team deliveries, formalize repository working rules, and test the currently connected board without flashing it.

### Decisions

- The project keeps the VelaPet product concept but no longer targets the Xiaomi openVela competition.
- New firmware targets SiFli-SDK and RT-Thread. openVela/NuttX CMake, Kconfig, POSIX thread, `/data/agent`, BandX launcher, and related assumptions are migration inputs rather than compatibility requirements.
- `member_code` is read-only historical input. Reusable domain logic and protocols will be ported into this repository after review.
- The board has no native Wi-Fi. The default network direction is Bluetooth PAN through a phone/host; an external network module must be explicit.

### Documents and code reviewed

- Product introduction, experiment report, and project presentation for the VelaPet feature set and module ownership.
- Historical VelaPet core, BandX/LVGL integration notes, AI/backend interface documentation, and the cross-team issue list under `member_code`.
- SiFli board configuration and BSP pin mappings for the exact `sf32lb52-lchspi-ulp` target.

### Changes

- Expanded `AGENTS.md` with the changelog protocol, platform decision, legacy-code migration rules, hardware safety rules, and validation standards.
- Reworked `docs/architecture.md` around SiFli-SDK/RT-Thread and Bluetooth PAN.
- Added `docs/hardware-validation.md` with the first hardware status matrix and the diagnostic-firmware command plan.
- Expanded `docs/testing.md` with evidence levels and safe hardware-test requirements.
- Created this `CHALLENGELOG.md` and backfilled the repository/bootstrap session above.

### Validation

- Host link: CH340 on COM8, 1,000,000 baud, RTS reset, boot log, and shell request/response all passed.
- MCU/runtime: HCPU 240 MHz, LCPU 48 MHz, heap 475,240 bytes with 10,068 bytes used at observation time.
- LCD: built-in one-cycle driver test reported 390 x 450, RGB565, and completed GPU open/close activity without an error. Visible image quality still needs human confirmation.
- LTR303 ambient-light sensor: I2C discovery, configuration, RT-Thread registration, and model information succeeded. A changing lux/raw-light sample is not yet captured.
- Six-axis sensor: acceleration returned five plausible samples near 1 g while stationary; gyroscope returned five samples near 0 dps.
- MMC56x3 magnetometer: device ID 0x10 initialized and returned five three-axis samples.
- Step counter: returned five readable samples of zero while stationary; movement increment behavior remains unverified.
- Filesystem: `df` returned `dfs_statfs failed`; only `/dev` mount initialization was observed. Product data persistence is not yet available/proven in this image.
- KEY2 factory-test trigger: no serial event was observed during a 60-second monitor window. This is inconclusive and is not recorded as a hardware failure.
- The board was rebooted after temporary sensor/LCD tests and returned to its original image.

### Final state

- COM8 remained connected.
- No new image was flashed and no persistent board data was intentionally changed.
- Current board image remains SiFli 2.4.0 build `df3a06ea`.
- The Git repository still has no initial commit; all repository files are currently untracked.

### Remaining checks

- Physical touch input and visible LCD quality
- KEY1 and KEY2
- RGB LED and vibration motor
- Microphone, codec, amplifier, and speaker
- TF-card detection and read/write
- Writable internal storage and power-loss-safe persistence
- Battery ADC, charging state, and low-power current
- Bluetooth advertising, connection, and PAN networking
- LTR303 changing light sample and step-count increments while moving
- Review the complete baseline and create the first Git commit when the user wants to establish it

### Recommended next action

- Implement and build a dedicated bounded diagnostic firmware with stable `diag` shell commands. Review its image layout and recovery path, then request approval before the first flash.

## 2026-10-22 - First project flash and VelaPet interaction-page bring-up

### Objective

Build, flash, and exercise a minimal product interaction page on the connected Huangshan SF32LB52-ULP board, with enough serial evidence to distinguish display initialization, first-frame rendering, and UI event handling.

### Decisions

- Use the SDK's LVGL v8 integration because the exact `sf32lb52-lchspi-ulp` example supports it and the reusable historical UI work also targets LVGL v8.
- Keep the first screen self-contained and ASCII-only so font assets, storage, networking, and openVela compatibility cannot hide basic LCD or touch failures.
- Save the board's complete 16 MiB flash before the first project write. The backup is a recovery artifact, not source-controlled product firmware.
- Treat injected touch events as proof of the driver-to-LVGL event route only; physical touch and visible image quality still require human confirmation.

### Changes

- Enabled the known-good SiFli LVGL v8 configuration in `project/proj.conf`.
- Replaced the heartbeat-only application entry point with LCD/LVGL initialization and the required SiFli extended-data-pool initialization.
- Added `src/ui/velapet_ui.c` and `src/ui/velapet_ui.h` with a 390 x 450 VelaPet status page, EXP bar, step counter, and TASK, FEED, and CHAT buttons.
- Updated `src/SConscript` so UI sources and headers are included in the firmware.
- Added the `ui_status` shell command and stable `[ui-test]` serial records for startup and button events.
- Updated `docs/hardware-validation.md` with the project-image evidence and remaining manual checks.

### Validation

- Captured `releases/factory-20261022-full.bin`: 16,777,216 bytes, SHA-256 `9425D8C0FC25BB8190956D842DE0377B011FF1B5F38DD6239E242220DECAF2C5`.
- Built the exact `sf32lb52-lchspi-ulp_hcpu` target successfully. Final `main.bin` is 659,380 bytes with SHA-256 `52DDE4E3918F17A7F48C9E5CFD81B3686296E181FF711552EDA68CD0F5E606AC`, well below the 8 MiB main partition limit.
- Flashed `ftab.bin` at `0x12000000`, `bootloader.bin` at `0x12010000`, and `main.bin` at `0x12020000`; the flash command completed successfully and the new 2026-10-22 boot banner proved the project image was running.
- The first build exposed an RT-Thread semaphore assertion immediately after LVGL startup. Comparison with the SDK's official v8 example identified the missing `lv_ex_data_pool_init()` call. After adding it, rebuilding, and reflashing, the board remained stable.
- Stable boot log confirmed CO5300 ID `0x331100`, FT6146 discovery/open, framebuffer initialization, LVGL startup, LCD auto-on, brightness 50, and `[ui-test] init=PASS resolution=390x450`.
- `ui_status` initially returned `WAITING taps=0 last=NONE exp=35 steps=1280`.
- Injected clicks at `(70,346)`, `(195,346)`, and `(320,346)` triggered TASK, FEED, and CHAT. Final state was `PASS taps=3 last=CHAT exp=40 steps=1305`.

### Final state

- The board remains connected as CH340 on COM8 at 1,000,000 baud.
- It is running the project LVGL interaction-page firmware, not the factory image.
- LCD, framebuffer, GPU, LVGL, and the FT6146 input path initialize without an assertion. The shell remains responsive.
- The full factory flash backup remains at `releases/factory-20261022-full.bin`; restoration has not yet been rehearsed.
- The Git repository still has no initial commit.

### Remaining checks

- Human confirmation that the page is actually visible, correctly oriented, readable, and free of artifacts
- Physical finger taps on all three buttons and touch-coordinate edge coverage
- Brightness and display sleep/wake behavior
- Restore rehearsal for the captured factory flash image
- The remaining component checks already listed in `docs/hardware-validation.md`

### Recommended next action

- Confirm the displayed page and physical touch on the board, then retain this screen as the UI smoke test while implementing the bounded `diag` command set.

## 2026-10-22 - Remaining-function roadmap review

### Objective

Review the current repository, hardware evidence, and historical team deliveries to separate completed bring-up work from the product functions that still need implementation.

### Decisions

- Deliver an offline-capable VelaPet MVP before depending on Bluetooth PAN or backend availability.
- Treat internal persistence and bounded hardware diagnostics as the immediate foundation because storage is currently blocked and several peripherals remain unverified.
- Port the platform-independent pet, task, reward, and JSON rules from `member_code`; replace openVela/NuttX lifecycle, filesystem, and networking assumptions with RT-Thread services.
- Classify the historical BandX sport, sleep, stopwatch, music, heart-rate, weather, and flashlight pages as optional watch extensions rather than VelaPet MVP blockers.

### Changes

- No firmware or board configuration was changed.
- Added this planning handoff entry only.

### Review performed

- Re-read the complete `CHALLENGELOG.md` and current architecture, testing, and hardware-validation documents.
- Reviewed the historical VelaPet core feature set: profile, levels, experience, titles, skins, daily tasks, rewards, check-in, social events, persistence, and UI/AI APIs.
- Reviewed the historical backend/AI boundary: chat, image upload and asynchronous generation, resource manifests, authenticated device requests, integrity-checked downloads, and device-side caching.
- Reconciled those features with the current board gaps: physical display/touch confirmation, filesystem, remaining peripherals, low power, Bluetooth/LCPU, PAN networking, and recovery testing.

### Final state

- The board was not accessed or reflashed during this review and remains on the stable LVGL interaction-page firmware described in the preceding entry.
- The repository still has no initial Git commit.

### Recommended next action

- Implement the bounded `diag` command framework and internal writable filesystem first, then port the offline VelaPet domain core and bind it to real step data and the LVGL pages.

## 2026-10-23 - External ESP-01S network-plan correction

### Objective

Correct the project network assumptions after the user confirmed that an external Wi-Fi module has been purchased but not installed.

### Decisions

- The item shown in the purchase image is an Ai-Thinker ESP-01S external 2.4 GHz Wi-Fi module.
- The Huangshan board still has no native/onboard Wi-Fi; the ESP-01S must always be described and designed as an external accessory.
- After electrical and UART validation, the ESP-01S becomes the planned primary network adapter. Bluetooth PAN remains a supported alternative instead of the default requirement.
- No physical connection or power-up is permitted until pin orientation, 3.3 V supply capability, UART ownership, control signals, and boot straps are documented.

### Changes

- Updated `AGENTS.md` with the corrected network rule and ESP-01S installation safety gate.
- Updated `docs/architecture.md` to introduce a transport-neutral network service with ESP-01S primary and Bluetooth PAN alternative paths.
- Updated `docs/testing.md` and `docs/hardware-validation.md` with ESP-01S diagnostics and `PENDING` network status.
- Added `docs/wifi-esp01s.md` with verified facts, installation checks, bounded bring-up steps, and software boundaries.

### Validation and evidence

- The user-provided purchase image identifies one Ai-Thinker ESP-01S module; the user explicitly stated that it has not been installed.
- Ai-Thinker's ESP-01S V1.2 specification identifies UART/GPIO, 3.0-3.6 V supply, required supply capability above 300 mA, and default 115200-baud UART.
- SiFli's board documentation confirms the Huangshan board exposes an expansion header and debug UART, while the current local BSP enables UART1 as the debug console. No exact ESP-01S-to-board pin mapping was found in the current repository or BSP.
- No hardware was connected, powered, or tested during this work.

### Final state

- The board remains on the stable LVGL interaction-page firmware from the previous session.
- The ESP-01S remains uninstalled and unpowered.
- Wi-Fi/network validation is `PENDING`, not `BLOCKED`.

### Recommended next action

- Before installation, photograph the module and intended board connector/adapter from both sides or provide the exact schematic/pinout. Document the wiring and power budget, then perform an `AT`-only UART bring-up before joining a test network.

## 2026-10-23 - GH1.25 cable and ESP-01S connection review

### Objective

Identify the purchased cable and determine whether it can be used to connect the external ESP-01S to the Huangshan board.

### Findings and decisions

- The purchased `XY-GH1.25-28B-200-DD3-2A` cable is a GH1.25 2-pin, UL1571 28 AWG, 200 mm red/black pigtail with a 3 mm tinned loose end.
- It has only two conductors and cannot carry the ESP-01S power, UART, enable, reset, and boot-strap connections.
- The Huangshan speaker and battery connectors both use GH1.25 2-pin hardware, but they are electrically unrelated. Connector fit must never be used to identify function.
- The purchased 30 mm 8-ohm/2-watt speaker is advertised with a GH1.25 connector and should use the socket marked `SPK` if the physical plug and keying match.
- A loose pigtail must not be inserted into the battery socket. Battery polarity must follow the board silk and use a suitable protected single-cell lithium battery.
- The board's 30-pin expansion connector is 2x15 at 1.27 mm pitch. Its documented UART pins are the existing debug/download UART, so a permanent ESP UART assignment is still pending.

### Changes

- Expanded `docs/wifi-esp01s.md` with the cable identification, connector-confusion warning, required ESP adapter, and board-side UART limitation.
- No firmware, wiring, connector, or hardware state was changed.

### Validation and evidence

- Compared the user-provided order image with the Huangshan board hardware documentation and Ai-Thinker's ESP-01S product/manual documentation.
- Confirmed from the board documentation that the speaker and battery sockets are GH1.25 2-pin while the expansion header is 2x15 at 1.27 mm pitch.
- Confirmed from Ai-Thinker's documentation that ESP-01S is a DIP-8 UART/GPIO module requiring 3.0-3.6 V and a supply capable of more than 300 mA.

### Final state

- ESP-01S remains uninstalled and unpowered.
- The GH1.25 pigtail has not been connected to the board.
- Wi-Fi installation remains `PENDING` until module/adapter photos, a safe 3.3 V supply, and a non-conflicting UART mapping are verified.

### Recommended next action

- Photograph the physical ESP-01S and both sides of any adapter/socket received with it, plus a close-up of the Huangshan board's connector labels. Then select the adapter and document an exact pin-by-pin wiring table before applying power.

## 2026-10-23 - Bluetooth PAN trade-off review

### Objective

Assess the disadvantages of using Bluetooth PAN as the Huangshan board's network path relative to the planned external ESP-01S Wi-Fi path.

### Findings and decisions

- SiFli-SDK provides a Bluetooth PANU implementation integrated with lwIP, so Bluetooth PAN is technically viable on this platform.
- PAN depends on a nearby phone or host acting as the network access point; cloud and AI functions disappear when that device is absent, Bluetooth tethering is disabled, or background/power policy breaks the link.
- Phone compatibility is a product risk. SiFli's own PAN OTA example enables A2DP specifically to work around iOS not accepting a standalone PAN connection, increasing profile and test complexity.
- PAN adds pairing, permissions, DHCP/DNS, link-loss recovery, reconnect, and multi-phone/OS-version testing. It also competes with Bluetooth audio and other profiles for radio and stack resources.
- PAN bandwidth and latency are suitable for commands, JSON, chat text, and small metadata, but are less attractive than Wi-Fi for images, audio, large assets, and OTA packages.
- Bluetooth avoids the ESP-01S wiring and its separate 3.3 V transient-current requirement, making PAN useful for early integration and as a fallback transport.
- Keep the transport-neutral architecture: external ESP-01S Wi-Fi remains the preferred independent network path; Bluetooth PAN remains phone-assisted fallback/development transport. A custom BLE companion-app relay is a possible cross-platform alternative, but it would add a mobile application deliverable.

### Changes and validation

- No firmware, configuration, wiring, or hardware state was changed.
- Re-reviewed the current project architecture and hardware status.
- Checked SiFli's official PAN profile, lwIP integration, and PAN OTA documentation.

### Final state

- The board remains on the stable LVGL interaction-page firmware.
- Bluetooth and ESP-01S networking both remain `PENDING` hardware/software validation.

### Recommended next action

- Use offline-first behavior for the MVP. Bring up Bluetooth PAN as a bounded proof of concept while preparing the ESP-01S electrical adapter; decide whether phone-assisted operation is acceptable only after testing at least one Android and one iOS device.

## 2026-10-23 - BLE GAP/GATT bring-up and host discovery test

### Objective

Bring up the Huangshan board's native Bluetooth path without OpenVela, preserve the existing LVGL interaction page, and obtain bounded evidence for stack startup, advertising, host discovery, and future GATT exchange.

### Changes

- Enabled the SiFli Bluetooth stack, one ACL connection, and FlashDB in `project/proj.conf`.
- Added the SDK's SF32LB52 LCPU BLE image to `project/SConstruct`; the generated `src/platform/lcpu_img.c` remains ignored because it is a build artifact.
- Added `src/services/ble_service.c` and `ble_service.h` and included service sources from `src/SConscript`.
- Started BLE after UI creation in `src/main.c`, preserving the existing LVGL application.
- Registered a custom 128-bit service with one unauthenticated 32-bit read/write characteristic.
- Added a connectable `VelaPet-BLE` advertisement. The primary packet carries SiFli manufacturer data and the scan response carries the complete name, matching the SDK Peripheral example's packet layout.
- Bounded each advertising window to 120 seconds with an RT-Thread one-shot timer.
- Added shell commands: `ble_test`, `ble_test start`, and `ble_test stop`.
- Added `scripts/ble-scan.py`, a bounded Bleak-based host scanner with name/address filters and observed-device diagnostics.
- Updated `docs/hardware-validation.md` with the measured BLE state and remaining independent radio checks.

### Build and flash evidence

- Built successfully for `sf32lb52-lchspi-ulp` using SiFli-SDK 2.4.6 (`ce2001468f18c5b844efabc12566c8d8a241dd15`).
- Final product `main.bin`: 846,776 bytes, SHA-256 `E7DDA2BE7B970B0AE844C8FACDA3C08492389CC48BB93806D0A6AA3ED9D305C8`.
- Wrote only the product main image to NOR address `0x12020000`; bootloader and partition table were left unchanged during the final iteration.
- The linker RWX notice, missing optional `dfu` image notice, and newlib syscall notices were the same non-fatal vendor-build warnings observed previously.

### Runtime evidence

- A clean product reboot reported `[ui-test] init=PASS resolution=390x450` and the LCD reached `ON`.
- BLE reported `BLE ready!`, `[ble-test] stack=PASS`, `[ble-test] service=PASS`, and `[ble-test] advertising=PASS name=VelaPet-BLE duration_s=120 status=0`.
- `ble_test` reported `status=PASS powered=1 advertising=1 connected=0 adv_status=0` and local address `5c:fd:52:80:0a:52`.
- `ui_status` returned `status=WAITING taps=0 last=NONE exp=35 steps=1280`, which is the expected untouched UI state after reboot.

### Host discovery and control test

- Installed Bleak 3.0.2 only in the isolated workspace environment `.codex-tools/bleak-venv`; global Python was not modified.
- The Intel Windows Bluetooth adapter discovered unrelated nearby BLE advertisements, so host scanning was active.
- Windows/Bleak did not discover `VelaPet-BLE` during fresh 120-second advertising windows.
- Built and temporarily flashed the SDK's unmodified `example/ble/peripheral` main image as a control. Its UART log reported successful primary and broadcast advertising, but Windows/Bleak did not receive that example either.
- Restored the product BLE/UI main image immediately after the control test and revalidated both UI and BLE startup.
- The control result makes the custom product GATT implementation an unlikely cause of the missing host advertisement. The remaining possibilities include Windows/adapter compatibility and the board's antenna/RF path; no hardware failure is declared without a second independent scanner.

### Final state

- The board is running the product LVGL + BLE firmware, not the temporary SDK example.
- UI initialization and local BLE stack/GATT/advertising state pass.
- Bluetooth hardware status is `PARTIAL`: no over-the-air discovery, connection, or characteristic exchange has yet been proven.
- The original 16 MiB factory backup remains available at `releases/factory-20261022-full.bin`.

### Recommended next action

- While `ble_test start` has opened a fresh window, scan from an Android or iPhone using nRF Connect or LightBlue for `VelaPet-BLE`. If the phone finds it, connect and exercise the custom characteristic before starting PAN work. If a phone at close range also finds nothing, inspect the board's antenna/RF matching path and ask the vendor whether this board revision requires an antenna-selection component or assembly step.

## 2026-10-23 - User-assisted BLE discovery window

### Objective and result

- Open a fresh BLE advertising window so the user can scan independently.
- A repeated `ble_test start` first returned controller status 67 because the completed advertising context was reinitialized.
- Performed a clean reboot; UI initialization, BLE stack startup, GATT service registration, and `VelaPet-BLE` advertising all returned `PASS` with status 0.
- The board is running the product firmware and advertising for the configured 120-second window. No source or firmware image was changed in this session.

### Recommended next action

- Report whether the independent scanner sees `VelaPet-BLE`; if it does, proceed immediately to GATT connection/read/write validation.

## 2026-10-23 - Repeatable five-minute BLE discovery test

### Objective

Remove the short-window and restart-state variables from user-assisted BLE discovery, then repeat board and Windows scanning with the board known to be advertising.

### Changes

- Increased the bounded advertising window from 120 to 300 seconds.
- Added an `advertising_initialized` state so a stopped advertisement is restarted with `sibles_advertising_start` instead of reinitializing the SDK context.
- Changed `ble_test start` on an already active advertisement to renew its software timer rather than create another advertising activity.
- Updated `docs/hardware-validation.md` for the 300-second renewable window.

### Build, flash, and validation

- Rebuilt successfully for `sf32lb52-lchspi-ulp`; final `main.bin` is 846,904 bytes with SHA-256 `DB31CD534D99178CF03126E5FC21DD9A2B87F656FF49CA2A806DDBC1F2D9206F`.
- Wrote only `main.bin` to `0x12020000`; bootloader and partition table were unchanged.
- A clean reboot reported UI initialization `PASS`, BLE stack `PASS`, GATT service `PASS`, and `advertising=PASS name=VelaPet-BLE duration_s=300 status=0`.
- During the host scan, `ble_test` still reported `powered=1 advertising=1 connected=0 adv_status=0`, ruling out an expired window.
- Windows/Bleak scanned for 15 seconds while the board was active and returned `NOT_FOUND`; it observed one unrelated unnamed device at `20:18:5B:2B:5D:81`.
- The user's earlier `EDIFIER BLE` observation was made in the phone's normal Bluetooth settings. That page can filter for system-supported device classes and is not equivalent to an unrestricted BLE advertisement scanner, so it is not yet an independent generic-BLE result.

### Final state and next action

- The board is running the current product UI/BLE image and remained in its bounded advertising window during the tests.
- The user then scanned with a generic BLE application and successfully saw `VelaPet-BLE`. This proves the board's over-the-air BLE advertisement and materially clears the radio/antenna transmit path.
- A simultaneous repeat of Windows/Bleak scanning still returned `NOT_FOUND`, so that issue is now classified as Windows/Intel scan-path compatibility or configuration rather than a board-radio failure.
- A 30-second UART observation did not capture a phone connection event; GATT connection/discovery/read/write remain pending. Connect from the phone scanner next, then verify the board's `connection=PASS` record and characteristic exchange.

## 2026-10-23 - BLE connection retry and vendor-example control

### Objective

Retry the phone connection while monitoring UART, remove the remaining host-side ACL configuration difference from the SDK example, and use the unmodified SiFli Peripheral example as a connection control.

### Changes and findings

- Changed `CONFIG_CFG_MAX_BT_ACL_NUM` from 1 to 2 in `project/proj.conf` to match the official Peripheral example.
- Rebuilt successfully. The generated product `main.bin` remained byte-identical at 846,904 bytes and SHA-256 `DB31CD534D99178CF03126E5FC21DD9A2B87F656FF49CA2A806DDBC1F2D9206F`, so this configuration change did not alter the deployed product image and cannot explain the failed connection.
- Refreshed the product's five-minute advertising window and monitored UART for 30 seconds. Advertising returned status 0, but no connection event was received.
- Temporarily wrote the already-built, unmodified SDK `example/ble/peripheral` main image to `0x12020000`. The control image is 516,324 bytes with SHA-256 `ACD1D822CF895DD1DA3877BF2F6E70676909AFBDCDF46C7836C2AE0441DE73B6`.
- After reboot, the vendor example reported `BLE ready!`, successful service registration, connectable advertising result 0, and broadcast advertising result 0. A subsequent 30-second UART window contained no `BLE_GAP_CONNECTED_IND` or peer-connected record.

### Final state

- The board is temporarily running the official SiFli BLE Peripheral example so the user can scan for `SIFLI_APP-...` and attempt a direct control connection.
- No connection has been proven. Absence of a connection event during the observation window is a fact; whether the user tapped the exact new vendor-example device during that window still needs confirmation.
- The product firmware remains available in its build directory and must be restored after the control test.

### Recommended next action

- Confirm that the phone sees and attempts to connect to the newly advertised `SIFLI_APP-...` entry. Monitor UART during that exact attempt. If the vendor example also receives no connection event, investigate the phone application/permissions and the board's BLE receive path before modifying product GATT code. Restore the VelaPet product image after the control is complete.

## 2026-10-23 - Official BLE connection proof and product restore

### Objective

Confirm the user's apparent phone connection to the official BLE Peripheral control, obtain board-side evidence, and restore the VelaPet product firmware.

### Validation

- The phone screenshot showed `CONNECTED` in client mode and successful discovery of Generic Access, Generic Attribute, Device Information, and an unknown custom primary service.
- Issued the official example's bounded connection-parameter command `cmd_diss conn 24`. The controller returned operation status 0 and the board logged `Updated connection interval :19`, proving that an active BLE link existed and that the board received and processed a link operation.
- This clears the phone, board BLE transmit/receive path, antenna, LCPU controller, GAP connection, and GATT service-discovery path in the unmodified vendor example.
- Restored the 846,904-byte VelaPet product `main.bin` (SHA-256 `DB31CD534D99178CF03126E5FC21DD9A2B87F656FF49CA2A806DDBC1F2D9206F`) to `0x12020000`.
- After reboot, the product reported UI initialization `PASS`, BLE stack `PASS`, custom service registration `PASS`, and `VelaPet-BLE` advertising status 0. A 30-second observation ended with `connected=0`; the user had not yet provided matching evidence of a product connection during that window.

### Changes

- Updated `docs/hardware-validation.md` to mark the Bluetooth/LCPU radio hardware path `PASS` based on the official control connection while keeping product characteristic exchange pending.
- No product source code changed in this session. The prior `CONFIG_CFG_MAX_BT_ACL_NUM=2` alignment remains in `project/proj.conf`.

### Final state and next action

- The board is running the restored VelaPet UI/BLE product firmware and advertising as `VelaPet-BLE` for the bounded 300-second window.
- Connect the phone to `VelaPet-BLE`, verify the board's `[ble-test] connection=PASS` record, then read and write the custom 32-bit characteristic before declaring the product BLE path complete.

## 2026-10-23 - VelaPet product BLE connection proof

### Objective and result

- Verify the user's phone connection after restoring the VelaPet product firmware and proceed to custom characteristic exchange.
- Initial `ble_test` output still showed `advertising=1 connected=0`. During the next live UART window the product received `BLE_GAP_CONNECTED_IND` and printed `[ble-test] connection=PASS peer=5e:52:be:7b:d5:a2`.
- The connectable advertisement then stopped with reason 0, and the controller reported connection-interval updates to 6 and 40. Subsequent status checks consistently returned `advertising=0 connected=1`.
- The product GAP connection is therefore proven. Three observation windows did not receive `[ble-test] write=PASS`; custom characteristic read/write remains unproven because no phone-side write was observed.

### Changes and final state

- Updated `docs/hardware-validation.md` with the product connection evidence.
- No firmware source, configuration, or board image was changed.
- The board remains on the VelaPet UI/BLE product firmware and is connected to the phone at the end of the observed test.

### Recommended next action

- In the phone BLE client, open the VelaPet custom service (UUID ending `0001`) and its read/write characteristic (UUID ending `0002`). Read the initial 4-byte value, write `01-00-00-00`, and confirm `[ble-test] write=PASS length=4 value=1` on UART. Then disconnect and reconnect once.

## 2026-10-23 - VelaPet GATT write proof

### Objective and result

- Verify that a phone-originated write reaches the VelaPet custom characteristic.
- While UART monitoring was active, the phone sent four bytes `01-00-00-00` to the characteristic ending in UUID `0002`.
- The product firmware reported `[ble-test] write=PASS length=4 value=1`, proving the phone-to-product GATT write path and little-endian 32-bit value handling.

### Changes and final state

- Updated `docs/hardware-validation.md` with the successful product characteristic write.
- No firmware, configuration, or board image changed.
- The board remains on the VelaPet product image with the phone connected and the characteristic value set to 1.

### Recommended next action

- Tap the characteristic's read control and confirm the phone displays the four-byte value `01-00-00-00`. Then disconnect and reconnect once to verify recovery and advertising restart behavior.

## 2026-10-23 - GATT read proof and disconnect-recovery finding

### Objective and result

- Complete the product characteristic read check and test behavior after a phone-initiated disconnect.
- The user's phone displayed the product custom service and characteristic, including properties `READ, WRITE, WRITE NO RESPONSE`, and read back `Value: (0x) 01-00-00-00`. Together with the UART write record, this completes bidirectional custom GATT data-path proof.
- The user tapped `DISCONNECT`. UART reported `BLE_GAP_DISCONNECTED_IND, 19` and `[ble-test] connection=DISCONNECTED reason=19`, correctly identifying a remote-user disconnect.
- The next status was `IDLE powered=1 advertising=0 connected=0`. Automatic advertising recovery therefore failed in the current product firmware.
- `ble_test start` successfully reopened advertising with controller status 0, proving that the existing advertising context remains reusable after disconnection.

### Changes and final state

- Updated `docs/hardware-validation.md` to record successful product read/write and the automatic-recovery defect.
- No firmware source or board image changed.
- The board remains on the VelaPet product image and is advertising `VelaPet-BLE` in a fresh bounded 300-second window.

### Recommended next action

- Modify the product disconnect handler to restart the existing advertising context after `BLE_GAP_DISCONNECTED_IND`, rebuild and flash the product image, then repeat connect, disconnect, automatic rediscovery, and reconnect. After that, proceed to longer connection stability and Bluetooth PAN testing.

## 2026-10-23 - BLE auto-restart image and AI backend handoff

### Objective and scope

- Fix the observed post-disconnect advertising gap, perform all board checks possible without phone interaction, and review the historical AI/backend delivery for a non-openVela product integration path.

### Decisions

- Use the SiFli advertising context's documented/inspected `is_auto_restart` mechanism rather than manually reinitializing the context from the GAP disconnect handler. Its STARTED event renews the existing 300-second software timer.
- Keep the existing four-byte BLE GATT characteristic as a diagnostic channel; it is not an IP link. Defer a real board-to-AI round trip until a verified ESP-01S or PAN route exists.
- Treat the historical FastAPI backend and its JSON schema as migration inputs. Do not copy its POSIX/pthread bridge or `/data/agent` paths into the RT-Thread firmware unchanged; do not place model credentials on the device.

### Files changed

- `src/services/ble_service.c`: enabled `parameters.config.is_auto_restart` and explained the timer relationship.
- `docs/hardware-validation.md`: recorded the new image and separated previous GATT proof from pending auto-recovery validation.
- `docs/ai-integration.md`: added the backend contract, security boundary, transport dependencies, and migration order.
- `docs/architecture.md` and `README.md`: linked the AI plan and corrected the obsolete heartbeat-firmware description.
- `CHALLENGELOG.md`: this append-only handoff entry.

### Validation and evidence

- The full `sf32lb52-lchspi-ulp` build succeeded. The new 846,904-byte `main.bin` has SHA-256 `8B1E961206CBF8B673E38B75BE2104E08B768CD733E442F22DB5AB024C8E7E21`. Only `main.bin` was flashed at `0x12020000`; bootloader and partition table were not changed. The original factory flash backup remains at `releases/factory-20261022-full.bin`.
- The flashed image booted with `[ui-test] init=PASS resolution=390x450`, BLE stack/service registration PASS, and `advertising=PASS name=VelaPet-BLE duration_s=300 status=0`.
- A later read-only `ble_test` query on COM8 returned `IDLE powered=1 advertising=0 connected=0 adv_status=0`, as expected after the bounded window elapsed with no phone attached. This query does **not** validate automatic restart; the new image has not received a phone disconnect/reconnect cycle.
- Reviewed the historical backend interface/deployment/issue documents, FastAPI models/configuration, C client/bridge boundaries, and the product's ESP/network constraints. An isolated workspace Python 3.13 virtual environment installed the declared requirements; `pytest -q -p no:cacheprovider tests` passed all 20 historical tests (three upstream deprecation warnings). No model provider request, billable image generation, or board-to-backend network operation was performed. The backend server is not running; port 8000 was not listening during review.

### Final board and firmware state

- The Huangshan board is still connected on CH340 COM8 at 1,000,000 baud and responds to shell commands. It runs the new VelaPet LVGL + BLE product image, not the vendor example. At the final query it was disconnected and not advertising because the five-minute window had expired.
- ESP-01S remains uninstalled and unpowered. No other hardware state was changed in this work.

### Remaining risks and next action

- When a phone is available, use one fresh `ble_test start` window and perform a single connect, disconnect, automatic rediscovery, and reconnect cycle while monitoring UART. Mark auto-restart PASS only if the new firmware logs the restart and the phone can reconnect without a manual `ble_test start` after disconnect.
- For AI development, first preserve the now-passing host backend contract; then choose and validate an actual IP adapter, port a canonical pet-context API and RT-Thread asynchronous client, and prove one short local-fallback chat round trip before adding real model keys or image generation. Keep device authentication enabled for any LAN server run.

## 2026-10-25 - Bluetooth quick health recheck

### Objective and scope

- Recheck the already-flashed VelaPet Bluetooth firmware quickly, without rebuilding or flashing, and decide whether a longer Bluetooth test campaign is necessary now.
- Limit the check to current board/stack state, active advertising, and one bounded Windows host scan. Preserve the pending phone-assisted disconnect/reconnect check as a separate reliability gate.

### Validation and evidence

- COM8 still enumerated as the board's physical serial device. The first direct serial access captured a clean boot of the 2026-10-23 SiFli 2.4.6 product image, including `[ui-test] init=PASS resolution=390x450` and `[ble-test] init=PASS name=VelaPet-BLE`.
- Two subsequent `ble_test` queries both returned `[ble-test] status=PASS powered=1 advertising=1 connected=0 adv_status=0 name=VelaPet-BLE address=5c:fd:52:80:0a:52`. The second query was taken after the host scan, so the board remained in its valid advertising window throughout that scan.
- Windows Bluetooth Support Service was `Running`. The Intel Wireless Bluetooth adapter, Microsoft Bluetooth LE Enumerator, and existing Bluetooth LE devices all reported PnP status `OK`.
- A bounded 15-second Bleak scan returned `NOT_FOUND` with `observed=0`. This does not contradict the board result: the same Windows/Intel path previously failed to see `VelaPet-BLE` while a phone discovered, connected, wrote, and read it successfully. No board-radio failure is inferred from this host result.
- `scripts/doctor.ps1` could not activate the SDK toolchain because `arm-none-eabi-gcc` hit Windows error 623 (system DLL relocation). That host build-environment fault is separate from the running firmware and did not prevent serial or Bluetooth state checks.

### Changes and final state

- No firmware, configuration, Bluetooth source, or board image was changed. This changelog entry is the only repository edit.
- The board remains on the VelaPet LVGL + BLE product image, disconnected from a client, and advertising `VelaPet-BLE` at the final query.
- Existing evidence still proves phone discovery, GAP connection, custom four-byte GATT write, and matching GATT read. The Bluetooth feature is usable at that scope.

### Remaining risk and recommended next action

- Do not spend time repeating basic advertising or GATT tests now. If reconnect reliability matters for the next milestone, perform exactly one phone-assisted connect, disconnect, automatic rediscovery, and reconnect cycle while UART monitoring is active. That is the only short BLE functional gate still open.
- Bluetooth PAN/IP remains a separate unimplemented networking feature; success of the diagnostic GATT service must not be treated as Internet connectivity.

## 2026-10-25 - Offline VelaPet domain-core migration

### Objective and scope

- Accept the user's decision to stop further Bluetooth testing and move directly to the next product-development stage.
- Start the offline-first MVP by migrating the platform-independent pet, daily-task, experience, streak, and skin-reward rules from the historical team delivery into a host-testable RT-Thread-compatible core.
- Keep persistence, LVGL binding, sensor input, and networking outside this slice so hardware or transport availability cannot hide domain-rule defects.

### Decisions and migration adaptations

- Added one canonical `velapet_state_t` and fixed-size task/skin structures. The core performs no heap allocation, filesystem I/O, JSON work, RT-Thread calls, LVGL calls, or network calls.
- Replaced the historical direct `time()`/`localtime_r()` dependency with a caller-supplied monotonically increasing local calendar `day_id`. A future RT-Thread service will own clock conversion and recovery policy.
- Preserved the historical task targets and rewards: 3,000 steps/20 EXP, 10 exercise minutes/30 EXP, daily check-in/10 EXP, and social interaction/15 EXP.
- Preserved level thresholds and unlock milestones for `sport_blue`, `flame_red`, `star_purple`, and the three-day `rainbow` streak reward. Unlocking a level skin no longer silently changes the selected skin; selection is an explicit action.
- Did not copy the historical `pthread`, cJSON, `/data/agent`, or truncate-in-place storage implementation. Storage remains a separate adapter and must use the repository's power-loss-safe write policy.

### Files changed

- Added `src/app/velapet_core.h` and `src/app/velapet_core.c`.
- Added `tests/unit/velapet_core_test.c` with five grouped rule and error-path cases.
- Added `scripts/test-unit.ps1`, including native GCC execution and WSL GCC fallback.
- Included `src/app/*.c` and its include directory in `src/SConscript`.
- Updated `README.md`, `docs/architecture.md`, `docs/testing.md`, `src/app/README.md`, and `tests/unit/README.md`.

### Validation and evidence

- `scripts/doctor.ps1` passed in the full host environment. It found the pinned SiFli-SDK 2.4.6 toolchain and identified COM8 as the CH340 board port.
- `.\scripts\test-unit.ps1` passed with `VELAPET_CORE_TEST result=PASS cases=5`; its build uses C11, `-Wall`, `-Wextra`, `-Werror`, and `-pedantic`.
- A separate WSL GCC 13.3 run with AddressSanitizer and UndefinedBehaviorSanitizer also passed all five grouped cases.
- WSL GCC `-fanalyzer` completed without diagnostics for `velapet_core.c`.
- The full `sf32lb52-lchspi-ulp` SCons build passed and compiled `src/app/velapet_core.o`. The resulting `main.bin` is 846,904 bytes with SHA-256 `95E6860697C04ECEFA32FDA3574CBD15F4CE4829C710755533B3B78A3A0F01BA`. The existing vendor RWX, missing optional `dfu`, and Python escape-sequence warnings remained non-fatal.

### Final board state and remaining risks

- No image was flashed and no serial command was sent during this development slice. The attached board therefore remains on the previously validated VelaPet LVGL + BLE image; the newly built offline core is not yet running on the board.
- The current LVGL page still uses its original hard-coded demo counters. The core also has no persistence adapter, trusted local-day provider, or real step-sensor binding yet.
- Internal writable storage remains unproven on hardware, and the external ESP-01S remains uninstalled and unpowered.

### Recommended next action

- Add an RT-Thread application service that owns one `velapet_state_t`, expose snapshot/action APIs, and bind the existing LVGL TASK/FEED status elements to real core state. Keep it in memory first; add atomic persistence only after selecting and validating the board filesystem.

## 2026-10-25 - Product AI chat backend migration and provider diagnosis

### Objective and scope

- Review member five's backend/AI handoff and resolve as much of the AI connection path as possible without violating the read-only legacy directory or pretending the board already has Internet access.
- Prove the historical contracts, diagnose the configured live MiMo connection, migrate a minimal product-owned text-chat backend, and preserve an offline response when the provider is unavailable.
- Exclude image generation and the historical POSIX/pthread device bridge from this slice.

### Findings and decisions

- Member five's architecture is sound at the trust boundary: the model key stays on a host backend, while the device uses a separate `X-VelaPet-Token` and sends a bounded pet context to `POST /api/v1/chat`.
- The legacy `.env` contains configured MiMo and image-provider keys but no device token. No key value was printed, copied, committed, or placed in firmware. A LAN-bound server must not reuse that unauthenticated configuration.
- The legacy configured model `mimo-v2.5-pro` reached MiMo but returned HTTP 400 with `Unsupported model`. A read-only `/v1/models` request returned seven account-visible models, including `mimo-v2.6-flash`, `mimo-v2.6-pro`, and `mimo-v2.6-pro-ultraspeed`.
- A minimal request using `mimo-v2.6-flash` reached the provider and returned HTTP 402. This proves DNS/TLS/network/key acceptance far enough to reach account billing, but a real model reply is blocked by the account's current quota or billing state.
- Use `mimo-v2.6-flash` as the current configurable default, not a firmware constant. Map unsupported model, authentication, payment, rate-limit, network, and upstream failures to stable error codes. Return a local fallback reply with HTTP 200 so offline operation remains usable.
- Keep the first product backend loopback-only by default. Reject any non-loopback bind unless at least one device token is configured.

### Files changed

- Added `host/ai-backend/` with a product-owned FastAPI text-chat backend, MiMo adapter, strict schemas, device-token authentication, per-device rate limiting, local fallback, tests, loopback smoke tool, safe `.env.example`, and usage documentation.
- Added `scripts/test-ai-backend.ps1` and ignored the real backend `.env` and runtime data.
- Updated `README.md` and `docs/ai-integration.md` with the migrated backend and measured provider state.
- The historical member-five directory was not edited.

### Validation and evidence

- Rebuilt an isolated Python 3.13 environment under ignored `test-results/`; the historical backend's 20 tests passed with three upstream deprecation warnings.
- The historical real-TCP smoke test passed authentication, local-fallback chat, demo image upload, job polling, and three verified downloads. It used no live model or billable image provider and stopped its temporary server.
- The product backend's five tests passed, covering health/fallback, device authentication, rejection of unauthenticated LAN binding, the current MiMo request shape, and HTTP 402 fallback mapping.
- The product backend's real loopback TCP smoke test returned `AI_HTTP_SMOKE result=PASS auth=PASS fallback=PASS` and stopped its temporary server.
- A live product-backend provider gate using the existing key and `mimo-v2.6-flash` returned a usable local reply contract with `source=local_fallback` and `error_code=MIMO_PAYMENT_REQUIRED`. No image-generation request was made.

### Final board and service state

- No firmware was rebuilt or flashed, and the attached board was not accessed during this AI-backend work. It remains on the previously validated VelaPet LVGL + BLE image.
- No backend server is left running. No `.env` or credential was added to the product repository.
- Host-to-backend and backend-to-provider error handling are now proven. Board-to-backend remains unproven because the board still has no verified IP path; the four-byte BLE diagnostic characteristic is not an HTTP transport.

### Remaining blockers and recommended next action

- Restore MiMo account quota/billing (or configure another approved backend provider) and place the current model ID plus a distinct device token in the ignored `host/ai-backend/.env`; then repeat one live text request and require `source=mimo`.
- In parallel, complete the ESP-01S electrical/UART gate or explicitly choose and implement another IP transport. Only after DHCP/IP, DNS, and a bounded `/health` call pass should the RT-Thread asynchronous chat client be enabled and wired to the CHAT button.

## 2026-10-25 - DeepSeek low-cost provider integration and live proof

### Objective and scope

- Replace the MiMo-only host backend assumption with a selectable provider path and verify the user's DeepSeek account with the smallest practical real text request.
- Minimize cost by using the current Flash model, disabling thinking, limiting output, and issuing only one provider request after local tests passed.
- Keep the provider credential on the host and leave firmware, Bluetooth, and board networking unchanged.

### Decisions and changes

- Added `VELAPET_CHAT_PROVIDER` with supported values `deepseek` and `mimo`; preserved the existing MiMo configuration while adding DeepSeek-specific key, base URL, model, and timeout settings.
- Added a shared OpenAI-compatible provider client. The DeepSeek profile uses `deepseek-flash`, `thinking.type=disabled`, `max_tokens=256`, and JSON output; MiMo retains its existing `max_completion_tokens` request shape.
- Extended backend response and health schemas so `source`/`chat_provider` can report `deepseek` without changing the board-facing request contract.
- Added provider-prefixed stable errors, a bounded live-provider check tool, DeepSeek mock coverage, and an explicit pytest temp directory under ignored test output.
- Created an ignored, loopback-only `host/ai-backend/.env` selecting DeepSeek. The credential was not copied to firmware, documentation, source, or test data. Since the user supplied it through chat, it should be revoked and replaced before sustained or shared use.
- Updated `README.md`, `host/ai-backend/README.md`, and `docs/ai-integration.md` to describe the selected provider, cost controls, verified scope, and remaining board transport boundary.

### Validation and evidence

- `.\scripts\test-ai-backend.ps1` passed all seven tests in 0.45 seconds. Coverage includes local fallback, device authentication, LAN bind protection, MiMo request/error behavior, DeepSeek request shape and successful response parsing, and invalid-provider rejection. One upstream Starlette/httpx deprecation warning remains non-fatal.
- `tools/smoke_http.py` returned `AI_HTTP_SMOKE result=PASS auth=PASS fallback=PASS`; its temporary loopback server stopped and did not call a cloud provider.
- Exactly one live `deepseek-flash` request was sent after tests passed. It returned `result=PASS`, `source=deepseek`, no error code, and a valid short Chinese NOVA greeting.
- A configuration-only check confirmed `provider=deepseek`, `model=deepseek-flash`, a configured key, and loopback bind `127.0.0.1`. A secret-scope scan found the key only in the Git-ignored backend `.env`; `git check-ignore` confirmed the ignore rule.

### Final board and service state

- No firmware was built or flashed and the attached board was not accessed. It remains on the previously validated VelaPet LVGL + BLE image.
- No persistent backend server is running. The product backend is configured locally for DeepSeek, but only on loopback and without a device token.
- Host-to-DeepSeek text generation is proven. Board-to-backend remains unproven because the board still has no verified IP route; the custom BLE diagnostic characteristic is not HTTP networking.

### Remaining risks and recommended next action

- Revoke the chat-disclosed DeepSeek key, create a replacement, and update only the ignored `.env`; do not paste the replacement into chat or firmware.
- Before exposing the backend to a LAN, configure a distinct device token and verify `/health` reports `auth_required=true` after deliberately changing the bind address.
- The next product blocker is still the board IP route: complete the ESP-01S electrical/UART gate or explicitly implement another transport, then prove DHCP/IP, DNS, and a bounded backend `/health` request before wiring CHAT to the cloud path.

## 2026-10-25 - Historical member-three UI reconciliation

### Objective and scope

- Explain why the current Huangshan firmware exposes only one UI page despite the earlier multi-page work, and identify which member-three features can be migrated now.
- Keep this session read-only with respect to firmware source; no build, flash, serial command, or hardware action was requested.

### Findings and decisions

- The pages were not deleted from the historical delivery. `member_code/组员三/bandx_velapet_watchface` still registers a BandX dial page, launcher, flashlight, settings, stopwatch, sleep, sport, music, and heart-rate pages (plus a template).
- Those pages target the retired openVela/NuttX BandX fragment framework. The current product firmware is a separate SiFli-SDK/RT-Thread application and calls only `velapet_ui_create()`, whose implementation cleans the active LVGL screen and constructs one touch-bring-up page. No current product page router or additional screen constructors exist.
- The highest-value immediate migration is a VelaPet-native multi-page flow: home/status, four-task list with claim actions, check-in/streak, and skin selection. The already migrated `velapet_core` supplies the required in-memory state and rules for all four pages.
- A small RT-Thread application service should own the canonical `velapet_state_t`; the UI should consume snapshots/actions instead of introducing another set of demo counters.
- The historical BandX utility pages can be ported later as independent product extensions. They must not be copied unchanged because their page framework, hardware abstraction, paths, and launch assumptions are platform-specific.
- Real skin artwork is not present in the current product `assets/` directory, so the first skin page can show named/color-coded previews and locked state, but polished pet rendering needs five approved assets and SiFli LVGL resource integration.
- Persistent state, real step input, real heart/sleep/music/flashlight behavior, and online AI chat remain dependent on their respective storage, sensor/driver, audio, network, or provider gates.

### Files changed and validation

- Appended this review entry to `CHALLENGELOG.md`; no firmware or configuration source changed.
- Read the member-three BandX integration report, watchface review, settings guide, page registry, launcher, dial page, watchface widget, and VelaPet module documentation.
- Reconciled them against `src/main.c`, `src/ui/velapet_ui.*`, `src/app/velapet_core.*`, current assets, architecture, and prior validation history.

### Final board state and recommended next action

- The board was not accessed. It remains on the previously validated VelaPet LVGL + BLE product image; the newer offline core still has not been flashed or bound to the UI.
- Implement the in-memory application service and a four-page VelaPet navigation shell first, bind TASK/FEED to real core actions, keep CHAT as an explicit offline placeholder, then run unit tests and a full firmware build. Flash only after reviewing the resulting UI image and recovery state.

## 2026-10-27 - Multi-developer and AI collaboration guide

### Objective and scope

- Identify the actual runnable product repository and turn the root `AGENTS.md` into a practical guide for multiple team members and their AI assistants.
- Reconcile the current product repository, external SDK, read-only historical `member_code`, verified development status, and the user-provided responsibility matrix.
- Limit this session to documentation and repository guidance; do not build, flash, access the board, start a backend, or change product source.

### Decisions and changes

- Confirmed `E:\projects\huangshan-ulp-device` as the only product source-of-truth and runnable repository. `E:\projects\OpenSiFli\SiFli-SDK` remains the pinned external vendor SDK, while `E:\大三上\综合实践挑战课` is a non-Git course-material directory and its `member_code` subtree remains read-only migration input.
- Recorded that the repository is on an empty `main` branch with no initial commit and no remote. Establishing an reviewed baseline commit and team remote is a project-lead prerequisite before parallel Git development; no commit or remote was created here.
- Rewrote `AGENTS.md` in Chinese with repository boundaries, current evidence-based development status, exact setup/build/test/flash commands, cross-layer contracts, validation requirements, hardware safety rules, Git collaboration conventions, and an append-only handoff template.
- Adopted the current responsibility matrix as the ongoing ownership source: member one owns device input, member three UI/presentation, member two business rules, members two/one/three share local memory, member four owns cloud intelligence, and the project lead owns integration. Historical file locations do not silently reassign those responsibilities.

### Files changed and validation

- Changed `AGENTS.md` and appended this `CHALLENGELOG.md` entry.
- Read the complete changelog, root README, SDK lock, project configuration, environment/build/test/flash scripts, architecture and testing documents, AI-backend README, current source tree, and relevant historical member delivery notes.
- Checked the Git branch, status and remotes; confirmed that all current repository files are untracked, `main` has no commits, and no remote is configured.
- No firmware or backend tests were run because the change is documentation-only. Path, command, responsibility, and status references were checked against the current workspace and will receive a final documentation consistency check after this entry.

### Final state, risks, and next action

- No board, serial port, firmware image, hardware wiring, provider account, backend process, or credential was accessed or changed.
- The running-board state remains the previously validated VelaPet LVGL + BLE image. The newer offline core remains built but not bound to the UI or flashed, as recorded above.
- The main collaboration risk is still the absence of an initial Git baseline and shared remote. The project lead should review `AGENTS.md`, decide the remote host and access model, then create the first commit before assigning parallel feature branches.
- Final documentation consistency check passed: all 34 referenced local paths exist, Markdown code fences are balanced, no trailing whitespace was found, and no embedded secret pattern was detected in `AGENTS.md`.

## 2026-11-17 - Firmware build and LVGL keyboard gate

### Objective and scope

- Run the product firmware build for the five-page UI handoff and check the `LV_USE_KEYBOARD` switch.
- This was a host-side build check only; no board, serial port, or Flash operation was performed.

### Findings and validation

- In `E:\projects\huangshan-ulp-device`, `.\scripts\doctor.ps1` failed while activating the pinned SiFli-SDK environment. The installed `arm-none-eabi-gcc` 14.2.1 could not start due to Windows error 623 (invalid system DLL relocation); SDK export then reported no usable compiler installation.
- `.\scripts\build.ps1` failed at the same environment activation step, before SCons and before any source compilation. No new firmware image was produced.
- Directly invoking the installed `arm-none-eabi-gcc.exe --version` reproduced the same Windows error 623. No alternate compiler version is present under the configured tools directory.
- The existing generated `project/build_sf32lb52-lchspi-ulp_hcpu/.config` contains `CONFIG_LV_USE_KEYBOARD=y` and `CONFIG_LV_USE_TEXTAREA=y`; its `rtconfig.h` contains `#define LV_USE_KEYBOARD 1` and `#define LV_USE_TEXTAREA 1`. These files date from November 3, before the current UI source files dated November 10, so they do not prove that the current five-page UI compiles.

### Final state and next action

- The board and Flash were untouched. The build gate remains blocked by the local compiler launch failure, not by a demonstrated UI compile error.
- Restore a working pinned GCC toolchain or resolve the Windows loader error, then rerun `.\scripts\doctor.ps1` and `.\scripts\build.ps1`. Only after a successful build should the current image be considered for board validation; display, touch, keyboard interaction, and animation require separate on-device checks.

## 2026-11-17 - Follow-up: font linkage fixed and firmware built

### Decision and change

- A direct GCC launch outside the restricted execution environment succeeded. The earlier Windows error 623 was specific to that environment, not a damaged installed toolchain.
- The unrestricted firmware build reached linking and failed on unresolved `ui_font_cn_16` and `ui_font_cn_20` symbols. Both font sources already existed under `src/ui/fonts/`, but `src/SConscript` omitted that directory.
- Added `Glob('ui/fonts/*.c')` to `src/SConscript`; no font data or UI behavior was changed.

### Validation and final state

- Reran `.\scripts\build.ps1` for `sf32lb52-lchspi-ulp`; it completed with exit code 0 and generated a new `project/build_sf32lb52-lchspi-ulp_hcpu/main.bin` (2,075,824 bytes, November 17 at 16:17 local time). The existing SDK and linker warnings were non-fatal.
- The newly generated `.config` has `CONFIG_LV_USE_KEYBOARD=y` and `CONFIG_LV_USE_TEXTAREA=y`; `rtconfig.h` defines both as `1`. Both Chinese font objects were compiled and linked.
- `git diff --check` passed. No flash, serial test, or physical display/touch/keyboard/animation validation was performed. The new image is ready for the team's reviewed board validation, which remains the next gate before discussing sensor and motion-model behavior on device.

## 2026-11-17 - Five-page UI board bring-up started

### Scope and preflight

- Confirmed the attached board as USB-SERIAL CH340 on COM8 (`VID_1A86&PID_7523`). Before flashing, `ui_status` from the old image returned `WAITING taps=0`, and the board produced its normal boot log.
- Confirmed the new 2,075,824-byte `main.bin` fits the 8 MiB HCPU code region at `0x12020000`; the 16 MiB factory backup remains at `releases/factory-20261022-full.bin` with SHA-256 `9425D8C0FC25BB8190956D842DE0377B011FF1B5F38DD6239E242220DECAF2C5`.

### Flash and observed result

- Ran `.\scripts\flash.ps1 -Port COM8 -Confirm` and accepted its built-in confirmation. The bootloader at `0x12010000` was unchanged; the new `main.bin` was written to `0x12020000` and verified; the generated flash table was written to `0x12000000` and verified. The command exited 0.
- The flashed `main.bin` SHA-256 is `61BBF031EAC249DC456B125FE2E3836027B46ACCF920B1072E15EE0D4FB2C14F`.
- After flashing, `.\scripts\serial-command.ps1 -Port COM8 -Command 'ui_status' -ReadSeconds 15` returned `[ui] status=WAITING taps=0 last=NONE`. This proves the new shell command runs; no UI touch event has yet been observed.
- Display appearance, five-page navigation, physical touch, keyboard entry, and animations still require human observation. No sensor or motion-model conclusion was drawn from this firmware bring-up.

## 2026-11-17 - Image-enabled UI board test and recovery

### Scope and configuration

- Fast-forwarded the clean `main` branch from `0e5e306` to `da82ff8` with `git pull --ff-only origin main`.
- Trial-built with `VELAPET_UI_SKIN_IMAGES=1` and an explicit `LV_USE_TJPGD=1` define. The pinned LVGL v8 has no separate `LV_USE_TJPGD` option; its enabled `LV_USE_SJPG=1` decoder contains TJpgDec and accepts RAW JPEG. `LV_IMG_CACHE_DEF_SIZE=16` already satisfies the requested minimum.
- `.\scripts\build.ps1` passed. The image-enabled `main.bin` was 2,190,936 bytes, SHA-256 `8254D05CDDD0BF246E6DBE62717E245528C48A50124D94841BA8806A06106F54`.

### On-device result and recovery

- Flashed the image-enabled build to the CH340 board on COM8 with `.\scripts\flash.ps1 -Port COM8 -Confirm`; write verification passed. Two `ui_status` queries returned no output. A bounded RTS reset captured `[ui] init=PASS` followed by `HAL assertion failed` in SDK `bf0_hal_epic.c:3302` during the first display frame, with fatal error on the main thread. Therefore the requested five-page/touch/keyboard/animation/thumbnail checklist could not be completed on this build.
- Removed the trial build defines without editing the external SDK, rebuilt successfully, and flashed the prior geometric-avatar configuration back to COM8 with write verification. A bounded RTS reset then showed normal UI initialization, LCD `ON`, BLE stack/service/advertising `PASS`, and no assertion during the observation window.
- The board is currently running the recovered image without embedded skin pictures. Physical screen appearance, finger taps, five-page navigation, keyboard entry, single/double tap animations, breathing, and skin thumbnails remain unverified. The image path needs a product-side fix for SiFli EPIC handling of RAW JPEG before another image-enabled flash.

## 2026-11-17 - Remote commit check and repeat flash gate

- Fetched `origin/main` and all remote refs, then ran `git pull --ff-only origin main`. Both local and remote `main` remained at `da82ff8`; the pull reported `Already up to date.` No newer firmware fix was present on the remote.
- Rebuilt the current `main` with `.\scripts\build.ps1`; exit code 0. The resulting `main.bin` remained 2,075,824 bytes with SHA-256 `61BBF031EAC249DC456B125FE2E3836027B46ACCF920B1072E15EE0D4FB2C14F`, identical to the recovered board image.
- Ran `.\scripts\flash.ps1 -Port COM8 -Confirm` and accepted the built-in prompt. The tool connected to the CH340 board, compared bootloader, main, and flash table, and skipped all three as already identical; exit code 0. No Flash bytes were rewritten.
- A subsequent `ui_status` query returned `[ui] status=WAITING taps=0 last=NONE`. The board remains on the bootable geometric-avatar firmware. Skin-image validation is still blocked by the recorded EPIC assertion; no physical interaction result was claimed.

## 2026-11-17 - Chat waiting and pet flicker triage

- The watch has no registered on-device AI worker or verified IP transport. `ui_ai_submit()` nevertheless accepted a quick message, and the chat page waited for a result indefinitely. Updated `ui_chat.c` to show the existing local offline reply immediately whenever `ui_ai_mode()==0`; no cloud reply is claimed.
- The home pet's continuous breathing animation used repeated zoom or opacity updates on the geometric avatar. Replaced that idle effect with a small two-pixel vertical motion to avoid the visible repeated flash while retaining a minimal idle movement. Single-tap and double-tap callbacks remain connected to the happy and dance animations; these are whole-object style transforms, not the planned pose-frame animation.
- `.\scripts\build.ps1` passed and `.\scripts\flash.ps1 -Port COM8 -Confirm` wrote and verified the new main and flash-table images. A bounded RTS reset showed `[ui] init=PASS`, LCD `ON`, BLE advertising `PASS`, and no assertion during the capture. Physical chat tapping, appearance, and animation smoothness require on-screen confirmation.
- The PC FastAPI backend and one historical host-to-provider request do not establish a board-to-cloud path. The ESP-01S is still uninstalled, so watch AI integration remains separate work.

## 2026-11-17 - Reassign watch work and add Web management ownership

### Decision and change

- Reassigned the former member two business and local-state responsibilities, together with member three's UI responsibilities, to member three as one watch-side module.
- Assigned member two the Web management module for synchronized watch information: personal usage trends and product content for users, plus aggregated usage statistics and analysis for management staff.
- Updated `AGENTS.md` ownership, module boundaries, cross-module data contract, directory plan, capacity allocation, and branch naming. This is a responsibility change only; no Web feature or synchronization endpoint was implemented.

### Validation and final state

- Reviewed the responsibility table and related rules, and ran `git diff --check` for the documentation change. No firmware build or board test was needed for this documentation-only update.
- Existing uncommitted firmware and board bring-up changes were preserved and excluded from this assignment update.

## 2026-11-17 - Motion model core (platform-independent)

### Objective and scope

- Add the first slice of the VelaPet motion model: a pure C, OS-free activity state machine between the sensor adapter and `velapet_service`.
- Out of scope: RT-Thread sensor adapter, diagnostics commands, task/reward integration, persistence, reminder UI, gyro gestures, and any board flashing.

### Decisions and changes

- Added `src/app/velapet_motion.h` and `src/app/velapet_motion.c`. Callers feed timestamped 25 Hz acceleration samples, 16-bit step-counter readings, and ambient-light raw counts. The model outputs activity state, wear state, daily step/active-minute/continuous-walk counters, sedentary duration, and event bits (`ACTIVE_MINUTE`, `WALK_MINUTE`, `SEDENTARY`, `INACTIVITY`).
- The step counter is treated as the primary source. Wrapped deltas are accepted; deltas above 500 per read are discarded as counter reset or glitch, and the baseline is re-established. The model exposes pending step deltas for batched `velapet_service_record_steps()` calls.
- Sedentary timing resets on walking or when 60-second steps reach the configured threshold. Removing the watch (still plus uncalibrated light threshold, disabled by default) pauses and clears the sedentary timer; light-based wear detection stays off until the raw threshold is measured.
- No existing public interface changed. The file is picked up by the existing `src/SConscript` glob for `src/app/*.c`.
- Added `tests/unit/velapet_motion_test.c` and registered it, with `src/app/velapet_motion.c`, in `scripts/test-unit.ps1`.

### Validation

- Ran `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test-unit.ps1`; native GCC was unavailable so the script used its WSL GCC fallback. `VELAPET_CORE_TEST result=PASS cases=5`, `VELAPET_SERVICE_TEST result=PASS cases=6`, and `VELAPET_MOTION_TEST result=PASS cases=7`.
- `git diff --check` passed.
- Firmware build not run: this clone has no `.env.local.ps1`, so `SIFLI_SDK_ROOT`/toolchain activation is unavailable. No board, serial port, or Flash operation was performed.

### Final state and risks

- The motion model is host-verified only; thresholds are initial defaults and still need real sensor traces from the board.
- Step-counter semantics (wrap, reset on reboot, per-read limits) remain unverified on hardware; the 500-step guard assumes a poll interval of about 2 seconds.
- Next: sensor adapter and bounded diagnostics for step-counter validation, then service integration and reminder policy.

## 2026-11-17 - Motion model system design and handoff

### Objective and scope

- Turn the motion-model discussion into a complete system document and a task-level handoff for the watch/frontend and backend owners.
- The physical board work is assigned to the frontend/watch owner; this change delivers design, the platform-independent core, and work orders only.

### Decisions and changes

- Added `docs/motion-model.md`: sensor input matrix, sampling configuration, one-second feature pipeline, activity state machine with hysteresis, step-counter wrap/reset model, task/reward mapping, sedentary and inactivity reminder policy, persistence fields, proposed interfaces, threading, power strategy, failure handling, validation plan, roadmap, ownership, and risks.
- Added `docs/motion-handoff.md`: frozen API list, frontend tasks FE-1..FE-7, backend tasks BE-1..BE-2, integration tasks INT-1..INT-2, acceptance criteria, validation commands, definition of done, branch conventions, and coordination risks.
- Proposed a fifth cross-layer interface `vp_sensor_*` for sampling. It is explicitly marked as requiring PR review before adoption; `AGENTS.md` was not changed in this commit.
- Documented the current gap that `velapet_motion_*` has no restore-day API, and listed it as required for the P2 persistence task.
- The existing `velapet_motion.h/.c` and host tests are included in the same change set as the design they implement.

### Validation

- `VELAPET_CORE_TEST result=PASS cases=5`, `VELAPET_SERVICE_TEST result=PASS cases=6`, `VELAPET_MOTION_TEST result=PASS cases=7` via the WSL GCC fallback.
- `git diff --check` passed for the documentation and source changes.
- No firmware build, board access, serial command, or Flash operation was performed. No real sensor data was collected.

### Final state and risks

- Design and host-verified core are ready for review and handoff; thresholds and step-counter behavior remain unvalidated on hardware.
- The main coordination item is approving or rejecting `vp_sensor_*`; the design and handoff both treat it as pending approval.
- Next: frontend demonstrates step-counter semantics and records golden traces before claiming motion-related task or reminder functionality.

## 2026-11-20 - Integrate VelaPet Web platform

### Objective and scope

- Add the completed VelaPet user dashboard, operations admin, FastAPI data service, Windows BLE bridge, protocol tests, migrations, and integration documentation under the established `host/web/` ownership boundary.
- Preserve all existing SF32LB52 firmware, hardware, board, project, and AI backend files. This change does not claim real-device BLE validation or PostgreSQL runtime validation.

### Decisions and changes

- Added the pnpm workspace with Vue user/admin applications and shared TypeScript API/types packages.
- Added the FastAPI/SQLAlchemy service, Alembic migrations, Docker Compose development configuration, Demo-labelled seed data, authentication/RBAC, device uploads, pet data, and admin statistics.
- Added the Windows Bleak bridge, Fake/transport tests, BLE Sync v1 documentation, and platform-independent candidate C modules under `host/web/firmware/`; the candidate modules were not copied into product `src/` and still require cross-line review and hardware integration.
- Strengthened `host/web/.gitignore` for local environments, caches, databases, logs, generated builds, and credential-bearing files. Only example environment files with development placeholders are included.
- Updated the root README directory map and adjusted Web documentation commands for the repository-relative `host/web/` location.

### Validation

- `pnpm install --frozen-lockfile`: passed for all five workspace projects.
- `pnpm typecheck`: passed for four applicable workspace projects.
- `pnpm test`: 6 tests passed; the two Vue apps intentionally have no direct Vitest files and use `--passWithNoTests`.
- `pnpm build`: user and admin production builds passed; the existing Vite warning for chunks larger than 500 kB remains.
- FastAPI: `14 passed` using the existing isolated Python environment against the moved `host/web/server/tests` tree.
- BLE bridge: `21 passed` using the moved `host/web/tools/ble-bridge/tests` tree.
- Firmware build and board tests were not run because no product firmware file changed. PostgreSQL runtime validation was not run because Docker/psql are unavailable on this machine.

### Final state and risks

- The Web platform is ready for branch review under `host/web/`; no generated `dist`, `node_modules`, Python virtual environment, cache, local database, real `.env`, API key, private key, or access token is part of the change.
- Real SF32LB52 GATT integration, physical device identity confirmation, BLE radio testing, Flash persistence, and PostgreSQL runtime acceptance remain separate follow-up gates.

## 2026-11-24 - Motion/sync decisions, ownership correction, and sync review

### Objective and scope

- Record and apply four lead-level decisions: AGENTS.md section 4 ownership correction, conditional approval of `vp_sensor_*`, reassignment of FE-1/FE-2 to the hardware line, and conditional project approval for the `sf32lb52-sync` candidate C modules.
- Documentation and ownership only; no firmware source behavior changed and no board work was done.

### Decisions and changes

- Corrected `AGENTS.md` section 4 to the 2026-11-24 final assignment: watch side = member 2, Web management = member 3, including the Web collaboration line and section 5 directory ownership.
- Added the motion sampling adapter to the hardware-line boundary and `src/app/velapet_motion.*` to the watch-side boundary.
- Updated `docs/motion-model.md` and `docs/motion-handoff.md`: sampling adapter and calibration now belong to the hardware line, watch side keeps FE-3..FE-7, branch naming uses member-1/member-2, and the Web counterpart is member 3.
- Added `docs/motion-decisions-2026-11-24.md` with the four decisions, pending items, and sync review gates.
- `vp_sensor_*` is recorded as conditionally approved pending three review modifications whose text is not yet archived; AGENTS.md's four-interface contract was deliberately left unchanged until they arrive.
- Reviewed `host/web/firmware/sf32lb52-sync`: compiled and ran its host tests with WSL GCC, result `VELAPET_SYNC_PROTOCOL_TEST result=PASS cases=3`. Conditional approval is subject to gates: explicit 28-byte record codec with cross-language golden vectors, struct ABI/RAM correction, reboot-safe record IDs, BLE-worker ownership, MTU/fragment/NACK handling, authorization closure, and expanded tests.

### Validation

- `git diff --check` passed for all documentation changes.
- Candidate sync tests: `VELAPET_SYNC_PROTOCOL_TEST result=PASS cases=3`.
- Not run: firmware build, board/serial/Flash access, and any real sensor or BLE validation.

### Final state and risks

- Ownership and handoff documents now match the 2026-11-24 assignment.
- `vp_sensor_*` remains conditionally approved until the three review modifications are supplied; the formal fifth interface is not yet recorded in AGENTS.md.
- The sync candidate remains under `host/web/firmware/` and must not move into `src/` until every listed gate is closed.
## 2026-11-17 - Inventory motion sensor inputs and data gaps

### Objective and scope

- Check the board's populated sensors, every field currently exposed by the pinned SDK sensor wrappers, and which data the active VelaPet firmware can actually return before designing an activity model.

### Findings and changes

- Added `docs/motion-sensor-inventory.md` with the three board sensor ICs, five SDK data streams, evidence levels, unused silicon functions, data-quality defects, and a first-pass motion-model collection contract.
- Confirmed COM8 as the CH340 board port. Initial shell requests were silent; one bounded RTS reset returned the VelaPet boot log, successful UI initialization, and BLE startup. A subsequent `list_device` listed no sensor devices or `i2c3`.
- The current generated `.config` disables `RT_USING_SENSOR` and `BSP_USING_I2C3`; no live sensor measurement can be obtained from this product image. The older factory-image evidence includes stationary acceleration, gyro, magnetometer, and zero-step samples, but no verified changing light sample or walking step increments.
- Pinned SDK inspection found an out-of-bounds MMC56x3 Z-axis read, LTR303 raw CH1 data mislabeled as lux, incomplete read-error checking in the LSM6 wrapper, and timestamps too coarse for cadence when RTC time is used. These require product-side adaptation and validation before model training.

### Validation and final state

- Cross-checked the inventory against the board vendor's hardware and sensor documentation, pinned SDK source, current build configuration, prior hardware log, and live `list_device` output. No product source or Flash was changed; the board was left running the same VelaPet image after restart.
- No movement trial or new live sensor sample was collected. Next gate: enable a bounded sensor diagnostic build, review the image and recovery path, then collect labeled multi-condition logs on the device.

## 2026-11-24 - Motion design revision after sensor inventory

### Objective and scope

- Incorporate the sensor inventory findings into the motion-model design and handoff, and correct claims that the current code does not support.
- Documentation only; no firmware source, board, serial, or Flash operation.

### Decisions and changes

- `docs/motion-model.md` v1.1: status now states the core has no real-device input; v1 scope is limited to LSM6DS3TR-C acceleration plus the chip step counter. Gyro, MMC5603NJ, and LTR-303 are not used in v1, and light-based wear detection remains disabled.
- Removed the unsupported "acceleration fallback" claim. Whether acceleration step detection is implemented is deferred to the FE-2 error result: chip steps remain primary; >5% error triggers a separate proposal.
- Added the SDK wrapper risks (MMC Z-axis out-of-bounds read, LTR raw CH1 mislabeled as lux, incomplete LSM6 error checking, RTC-second sensor timestamps) and required the adapter to provide monotonic milliseconds, valid/invalid sample flags, and read-error counts.
- Added the sensor-enablement gate: `RT_USING_SENSOR` and `BSP_USING_I2C3` must be enabled and evidenced before any real-device motion claim.
- Documented slow-consumer behavior: minute-based tasks must use monotonic counter deltas instead of relying on event bits, which merge between reads.
- Added the no-valid-sample boundary: pause motion reminders after 60 seconds without valid samples, mark the sensor unavailable, and do not backfill reminders on recovery.
- Updated `docs/motion-handoff.md` FE-1/FE-2/FE-3/FE-5 acceptance criteria and the risk table; updated `docs/motion-decisions-2026-11-24.md` with the follow-up section and new action A-6.
- No code or interface signature changed; `velapet_motion_*` remains the host-verified algorithm core.

### Validation

- Re-ran the motion unit test suite previously recorded: core 5, service 6, motion 7 pass with synthetic input. No new test was required for a documentation-only revision.
- `git diff --check` passed.
- Not run: firmware build, sensor enablement, serial command, board or Flash access, real trace replay.

### Final state and risks

- Design and handoff now state that real-device motion functionality does not exist yet and list the exact prerequisites.
- Next gate: hardware line enables the sensor framework and I²C3, adds bounded motion diagnostics, and collects labeled traces for FE-2; watch side then integrates counters and reminders.

## 2026-11-24 - VelaPet Web AI 集成

### 目标与范围
- 将已本地验收的 `host/web/` AI 阶段增量合入独立功能分支，包括 DeepSeek 运动建议、豆包 Seedream 图片生成、持久化任务 Worker、前端展示、迁移、配置模板和测试。
- 不修改 SF32LB52 产品固件、BLE 协议、宠物 EXP/等级规则或用户认证机制；不执行真实付费 AI 请求。

### 决策与修改
- 复用现有 `host/web/`，按内容差异同步 45 个已审查文件；保留目标结构，不使用镜像删除或覆盖仓库其他模块。
- 文本与图片 Provider 保持独立，真实失败不回退 Mock；图片任务继续使用数据库持久化队列、独立 Worker 和私有本地存储。
- 补齐安全的 `.env.example`、Docker Compose 变量透传和离线配置测试；真实 `.env`、密钥、数据库、私有图片、依赖和构建产物均不纳入提交。

### 验证
- `python -m pytest tests -q`（在 `host/web/server`）：86 项通过。
- `pnpm test`：共享包与 API 共 7 项通过；用户端和管理端无独立测试文件并按配置正常退出。
- `pnpm typecheck`：共享包、API、用户端、管理端全部通过。
- `pnpm build`：用户端和管理端生产构建通过；仅有既存的大 chunk 警告。
- Alembic 使用一次性 SQLite 空库执行 `upgrade head`，到达 `20261124_0005 (head)`。

### 最终状态与风险
- 软件离线验证完成；本次未调用 DeepSeek 或豆包付费接口，也未新增或提交任何真实密钥。
- PostgreSQL/Docker 运行验收和新的线上 AI 冒烟测试未在本次提交流程中执行；现有真实联调结论不由本次离线验证替代。

## 2026-11-29 - Merge appearance registry and flash UI build

### Goal and scope
- Review `origin/member-2/appearance-registry`, merge it into `main`, and flash the resulting firmware to check the watch UI.
- Preserve the unrelated uncommitted `integration/hardware` and `fix/ui-skin-rgb565` worktrees.

### Decisions and changes
- Fetched `origin`, fast-forwarded local `main` to `b91ffd4`, then merged `origin/member-2/appearance-registry` without conflicts in an isolated worktree.
- This branch adds the appearance registry, default-skin pose assets, and a frame player. `VELAPET_UI_POSE_FRAMES` and `VELAPET_UI_SKIN_IMAGES` remain disabled in the default firmware, and the new Chinese display names are documented but not yet changed in `ui_common.c` or `ui_avatar.c`.

### Verification
- `git diff --cached --check`: PASS.
- `scripts/doctor.ps1`: PASS in the normal host environment; locked SiFli SDK commit `ce2001468`, board `sf32lb52-lchspi-ulp`, and CH340 `COM8` detected.
- `scripts/test-unit.ps1`: PASS, core 5, service 6, motion 7 cases.
- `scripts/build.ps1`: PASS, complete clean target build. `main.bin`: 2,076,608 bytes, SHA-256 `4B9E726A0BFBB9F476CB2DA1BB3556AB87120CF76DD331BB1C8A6F4195C8D4A0`, below the 8 MiB main partition limit.
- Factory 16 MiB backup SHA-256 `9425D8C0FC25BB8190956D842DE0377B011FF1B5F38DD6239E242220DECAF2C5` matches the recovery record.
- `scripts/flash.ps1 -Port COM8`: PASS; bootloader unchanged, main written at `0x12020000` and flash table at `0x12000000`, both verified by sftool.
- Bounded reboot log: `ui init=PASS skin=default level=1`, `ui-test init=PASS resolution=390x450`; LCD CO5300 detected and state reached `ON`. `ui_status` responded over the shell.

### Final state and risks
- The board runs the new build on COM8. Serial logs support UI startup and LCD initialization; visible pixels, page navigation, touch response, and animation quality still require human observation.
- Default-skin pose frames are only staged assets until the image and pose build switches and image decode path are validated. The appearance-registry names are not yet reflected in firmware UI text.
## 2026-11-29 - Restore illustrated watch avatars after appearance merge

### Goal and scope
- Investigate the reported regression from the illustrated yellow electric-mouse avatar and themed skins to the geometric placeholder, and locate the interactive avatar demo.

### Findings and changes
- The previous `main` build left `VELAPET_UI_SKIN_IMAGES` disabled, so `ui_skin_image_full()` returned `NULL` and the home/avatar pages created the geometric placeholder. All five source JPG skins were still present.
- Ported the previously board-tested RGB565 conversion from the isolated `fix/ui-skin-rgb565` worktree into `main`: `scripts/gen-skin-images.js`, `scripts/gen-skin-rgb565.py`, `src/SConscript`, `src/ui/assets/ui_skin_img_data.c/.h`, and `src/ui/ui_skin_image.h`. Kept the source JPGs intact and the pose-frame switch disabled pending a compatible frame conversion.
- Located `docs/动效与形象方案汇报.html`: its inline SVG/CSS/JavaScript demo supports idle motion, single click, double click, and five theme buttons. This browser demonstration is separate from the watch's LVGL implementation. No dedicated guest mode was found in the watch or web source.

### Verification
- Regenerated the five full and five thumbnail RGB565 assets; the generated C file's SHA-256 remained identical. `git diff --check` passed.
- `scripts/build.ps1 -Jobs 8`: PASS. `main.bin` is 2,579,160 bytes, SHA-256 `396EE245465750EAA01EC6C8FE2407B3571D16433CEF0228A34BEB14C452F424`, below the 8 MiB partition limit.
- `scripts/ports.ps1`: COM8 was the only CH340 device. `scripts/flash.ps1 -Port COM8`: main written to `0x12020000`, flash table written to `0x12000000`, both verified; bootloader unchanged.
- Bounded reboot log: `[ui] init=PASS skin=default`, `[ui-test] init=PASS resolution=390x450`, LCD `ON`, BLE advertising PASS; no EPIC assertion observed. `ui_status` responded.
- HTML demo's one inline script parsed successfully with Node; all five referenced theme JPG files exist. The browser-use policy blocked opening its local `file:` URL and explicitly forbade an alternate browser route, so no browser interaction was performed.

### Final state and risks
- The board is running the RGB565 image-enabled build. The user confirmed the home screen now shows the complete yellow electric-mouse illustration. Color accuracy, the other four themes, touch navigation, and frame animation remain unverified.
- Five watch skins are present, but the new pose frames are still JPG data and disabled in firmware. The HTML demo's richer part-by-part animation does not prove the same motion on the watch.

## 2026-11-29 - Preserve the visually accepted 13-frame frontend

- Based on front-end commit `02a649b`, enabled `VELAPET_UI_POSE_FRAMES=1` in `src/SConscript` alongside the existing skin image flag. No animation or UI source was changed.
- The 13-frame RGB565 generator was deterministic, a full build passed, and the 3,431,768-byte main image had SHA-256 `DFD756EB0D1DCD609717342D696305AB32E42B75C5C6686E20731B119BD83461`.
- Flash verification and bounded boot/tap diagnostics passed; the user visually accepted idle, single tap, and double tap alignment. Reproduction details are in `docs/verified-frontend-baseline-2026-11-29.md`.
- A later Wi-Fi test build from a separate worktree omitted both UI image build defines and displayed the geometric avatar. The accepted frontend image remains recoverable from this source branch. Wi-Fi integration has not been verified together with it.

## 2026-12-01 - Verify six-frame breathing and merge frontend update

- Reviewed front-end commit `335cbdb` against `02a649b`. It adds five gradual breathing images, a six-frame 3 s cycle, and per-frame timing tables for actions. Generated 17 RGB565 frames without changing the checked-in data; the supplied duration checks passed 33/33.
- Built with both skin and pose flags: trial `main.bin` 3,741,824 bytes, SHA-256 `FC23EC43F4015196D28136A45BDE5FFABA3F63FAB5050D39EC5482A73EBCE539`; the merged worktree rebuild produced the same size and SHA-256 `AEFC990F69537FDB192A913444568F7DDC7C2258AD5617B4AD128157C6E6F6D2`. COM8 trial flash verification passed; bounded boot showed UI PASS, LCD ON, BLE advertising PASS and no EPIC assertion. One injected tap gave `PET_TAP1` and `ui_status=PASS`.
- The user observed smooth idle breathing and acceptable double-tap dancing without cropping. Merged the front-end commit into a new verified baseline, preserving the previous `02a649b` branch for recovery. Main and Wi-Fi integration were not changed.


## 2026-12-01 - Stage official Fufu Web generation and firmware handoff boundary

### Goal and scope
- Preserve the existing free-form Web pet studio while adding a server-enforced `official_fufu` mode with fixed identity DNA and theme-only input.
- Define the authenticated review and source-image handoff boundary without implementing device image download, OTA, firmware writes, or paid AI calls.

### Decisions and changes
- Added separate custom/official prompt builders. Official Fufu fixes `pet_id=fufu`, name `伏伏`, primary color `#FFD44D`, round dark-tipped ears, pink cheeks, lightning tail, chibi proportions, and a soft 2D style. Four generation themes are a backend whitelist and are not firmware built-in skin IDs.
- Added generation mode/theme persistence and asset review metadata. Old rows default to `custom_pet`; official output starts `pending`. Only an authenticated administrator can approve/reject, and only approved official assets receive `ai_YYYYMMDDHHMMSS` and can use the firmware-source endpoint.
- Seedream 5.0 Flash supports reference-image input; the provider now accepts an optional validated backend-local data URI. The supplied 1024×1024 PNG has a visible AI/WORKBUDD watermark and unconfirmed usage rights, so it remains local, ignored, unconfigured, and not approved.
- Documented the real owner-only content endpoint, the admin-only candidate endpoint, conversion requirements, and the absence of a confirmed device file-download channel. Firmware inspection still finds five v1.1 skins; `christmas` has no frozen Chinese name, constant, or assets and is shown read-only as pending specification.

### Verification
- Isolated Python 3.12 full backend suite: 97 tests passed, including 9 official-Fufu regressions; Fake/Mock providers only.
- Frontend: shared/API Vitest 2 + 6 passed; user/admin had no test files and exited successfully with `--passWithNoTests`. User/admin/shared/API type checks passed. User and admin production builds passed with only existing chunk-size warnings.
- Alembic upgraded a fresh SQLite database from base through `20261201_0006 (head)`.
- No real Seedream/DeepSeek request, firmware build, flash, BLE image transfer, or hardware validation was performed.

### Final state and risks
- Changes are intentionally unstaged and uncommitted on local branch `feat/velapet-official-fufu` for owner review.
- A rights-cleared, watermark-free reference must be supplied and one explicitly authorized paid generation must pass the documented visual checklist before any asset can be described as official visual QC passed.
- PostgreSQL migration/runtime validation and the firmware-side file transport remain unverified.

## 2026-12-02 - Record official Fufu real-business acceptance

### Verified
- Seedream 5.0 Flash generated and persisted one `official_fufu + forest_adventure` result; the five fixed DNA traits received an initial human visual check.
- The real admin API login succeeded. Downloading the pending asset returned HTTP 409, then an authenticated administrator approved it and downloaded the firmware-candidate source successfully.
- Pillow independently decoded the local handoff file as a non-animated 2048×2048 RGB PNG of 6,807,250 bytes.

### Boundaries
- The generated image and the watermarked, rights-unconfirmed reference remain private local files and are not part of the Git worktree.
- This acceptance proves the Web/database/provider/review/source-download chain. It does not establish formal asset usage rights, 220×176/120×96 JPG conversion, device file transport, BLE/OTA delivery, Flash replacement, or SF32LB52 display validation.
- The appearance registry remains v1.1 with five formal skins. `christmas` still has no frozen formal display name, firmware constant, or verified asset and was not invented or added to firmware.



## 2026-11-17 - 冻结 UI 聊天信箱并接入方舟生图

### 修改
- 核对 main 5863e0a 的前端答疑；保留 ui_ai_bridge.h。正式模式由 AI 线程按值取件和回填，使用 UI 请求 ID，携带提交时的业务快照；修正未就绪时收单、切页后残留回包的问题。
- 新增 vp_net_chat 适配器入口和 Windows 中继可复用的后端 REST 客户端。硬件适配器缺省为空。
- 接入 SeedreamProviderClient，读取方舟配置并兼容旧模型变量。生成图解码、原子写入后发布 SHA-256 清单；下载前复核大小与 SHA-256。

### 验证
- 后端 pytest 33 项通过；模拟方舟 200、三种产物下载和同长度篡改已覆盖。临时回环 HTTP smoke 的鉴权、降级、REST 中继通过，无真实模型调用。
- scripts/test-ai-mailbox.ps1 两种模式通过；scripts/test-unit.ps1 通过 core 5 例与 service 6 例。
- 运行 doctor 和完整构建时均因本机缺少锁定的 SiFli SDK 配置而停止。未烧录。当前 main 缺硬件组已跑通的 BLE 中继与固件源码，真机 BLE 和图片落盘仍待联调。


## 2026-11-24 - 共同仓库交付、真实 ARK 生图与 BLE 聊天中继

- 将 de0deed 生图及聊天代码推至共同仓库 member-4/cloud-ui-seedream 分支，并同步 main 5eb4239。变更日志冲突以追加方式保留双方内容。
- 真实调用一次 doubao-seedream-5-0-pro-260628，HTTP 200，耗时 66.24 秒。1024×1024 图片下载 137085 字节，解码及 SHA-256 校验成功。签名 URL 和图片仅存本机 test-results，不将模型 Key 或签名下载地址提交到 Git。
- 新增一次调用工具 live_image_check.py，URL 响应后下载并校验图像。
- 复用 host/web/tools/ble-bridge 的 v1 分片和 4 条/64 KiB 重组队列，新增 chat CLI、聊天消息映射、HTTP 中继、UI ID 回填、重复结果缓存与按片 NACK 重发。新增 ai_chat_v1 扩展需端侧联合评审。
- 桥接 24 项测试通过，含现有 21 项及聊天默认 MTU、乱序重组、重复请求、NACK、local_fallback、HTTP 超时用例。
- 当前没有连接或烧录开发板。新 GATT、设备聊天编码和能力位尚需集成，真机链路待验收。完整固件构建依赖未配置的锁定 SiFli SDK。

## 2026-12-01 - 组员四进度确认与署名迁移
- 按用户要求以 GitHub 账号 36tar 署名。交付代码通过 GitHub API 逐提交重放到 main 184d4dc，保留原历史本地备份。变更日志与 BLE README 冲突保留双方内容。
- 新增 docs/member4-progress-2026-12-01.md，列明端侧真实适配器、网络库启用、离线兜底及生图等待队列尚未完成。真机完成率不以主机测试代替。
- 当前电脑没有配置锁定 SiFli SDK，完整固件构建受阻。本次未操作开发板或调用付费模型。

- 本次复测：后端 33 项、BLE relay 24 项、C 信箱 formal/mock、core 5/service 6/motion 7 例均通过，HTTP smoke 的 auth/fallback/relay PASS。完整 build.ps1 因 SIFLI_SDK_ROOT 未配置停止。

## 2026-12-01 - 手表聊天离线回复

- 工作线程在未配置网络适配器时也可启动。没有连接或请求超时时，按请求类型生成本地话术，通过原信箱回填。界面使用通用的离线降级提示。
- 主机执行 scripts/test-ai-mailbox.ps1，formal、无适配器和 mock 均通过。补测提交前断网、提交后掉线、超时和无效响应。目标板固件和中文显示仍待真机验证。

## 2026-12-01 - 伏伏皮肤人设与手表生图队列

- 按外观字典为伏伏的日常、晨跑、火花、星夜、泡泡编写系统提示词。聊天后端按 context.current_skin 选择，AI 定制皮肤回到日常，保留旧客户端显式人设与会话兼容。
- Web 后端保留已有数据库队列。设备 API 新增两条并行处理和四条等待容量，保留设备 Token 鉴权、幂等、文件大小与 SHA-256 检查。满载返回 429，重启中断不自动重发模型请求。
- 后端 40 项测试及回环 HTTP 冒烟通过。改动包含产品接口真实模型冒烟工具，用于独立验证设备聊天及生图提交、等待和下载。固件 doctor/build 仍因锁定 SDK 未配置而无法进入目标板编译。
- 从设备产品接口实测一次 deepseek-flash 星夜对话，HTTP 200、source=deepseek。一次 Seedream 生图提交 HTTP 202，queued → processing → succeeded，三张 PNG 均获鉴权下载并通过尺寸和 SHA-256 校验。此验证在电脑执行，真机传输和显示待验收。

## 2026-12-01 - 手表 AI 直连 HTTPS 适配

- 手表工作线程可通过可选的直连适配器调用设备聊天 API。cJSON 编码当前皮肤和业务快照，按会话 ID 续聊，结果仍通过原信箱交给 UI。
- 在具备 SAL IP 连接的配置启用 VELAPET_AI_HTTP，选择 cJSON、Mbed TLS、WebClient。固定 SDK 的 webclient_post 会打印正文，聊天改用 Mbed TLS 的安全连接，验证信任链、主机名及证书日期。设备 Token 由被忽略的本地头文件提供，模型 Key 留在后端。
- 使用实际 SDK cJSON、上游 Mbed TLS 2.28.9 和本机 TLS 服务。两次聊天请求与会话复用通过，拒绝错误证书主机名后未发送业务请求。信箱 formal、无网络适配器、mock 三项通过。
- scripts/doctor.ps1 和 scripts/build.ps1 因本机未配置 SIFLI_SDK_ROOT 停止。当前没有可识别的板卡串口，设备 IP、目标固件内存和显示未验收，Windows relay 的设备侧 GATT 仍需正式接入。构建与真机验收步骤见 docs/watch-ai-https.md。

## 2026-12-08 - 手表蓝牙聊天与 Web 生图联调准备

- 将手表信箱接到 BLE Sync v1 聊天适配。原诊断服务保留，实验聊天服务按配置注册，支持订阅与能力握手、分片与 NACK、连接切换隔离和 UI 请求编号核对。Windows relay 增加固定回复探针、空闲等待、有限重连及 MTU 上限。
- C 主机 GATT 桩测试通过默认 MTU 23、缺片重传、重连与请求编号校验。Windows relay 25 项通过。Web 当前 main 的生图任务、官方形象审批、资产业务集成共 31 项使用模拟供应商通过。没有发起付费模型调用。
- 新增 VELAPET_AI_SDK_LIB_CHECK 供编译 webclient、Mbed TLS、cJSON 使用，不打开直连聊天。运行 doctor 和 build 均因本机未配置锁定 SDK 而停止。未检测到串口，尚未构建或烧录真机。ESP-01S 端到端聊天按本轮范围暂缓。
- 会同组员一确认锁定 SDK、工具链和板卡，再与组员三按 docs/watch-ble-lab.md 验收。实验 GATT 联调只用固定文本，待验证可信配对后再使用真实内容。

## 2026-12-15 - BLE 单会话连续连接验证

### 目标与范围
- 以同一会话持续可读为目标，断线后恢复不计连续通过。仅测试诊断通道。

### 决策与修改
- 原硬件工作树仅追加本日志，另在忽略目录 test-results 放置 ble-link.py、ble-awake.py。用串口当日地址直接连接并持有单个 BleakClient，约每 10 秒一次非缓存读取，起始 8 次后每 12 次记一行。异常退出连接上下文后会退避重试，计数重新开始。
- 经用户确认临时阻止电脑空闲睡眠，进程结束、检测到断线或日志停更超过 160 秒即释放。不改变永久电源设置。

### 验证
- scripts/ports.ps1 确认 CH340，scripts/serial-command.ps1 -Port COMx -Command 'ble_test' 初始 connected=0。scripts/ble-scan.py --seconds 12 --name VelaPet-BLE 未发现目标。依次执行 ble_test stop/start、一次 RTS 复位、经确认关闭再开启电脑蓝牙。扫描未发现目标，按板端地址直连成功。
- 本机虚拟环境运行 python test-results/ble-link.py <当日地址>、python test-results/ble-awake.py <连接进程PID>。15:54:57 首次读取成功，15:58:52 第 24 次成功，15:57:23 至 15:59:59 串口观察起止均 connected=1，期间未见断开或重新连接事件。主机日志未见首次成功后的异常或重连。
- 核对试烧版 ble_service.c，300 秒超时只停止广播。未改固件，无需构建，未测试 AI、写入、强制断开或长时间运行。

### 最终状态与风险
- 12 月 8 日固件，未写 Flash。调试串口已释放，电脑蓝牙开启，BLE 诊断连接及临时防睡眠程序保持运行。需要主动结束时在仓库根目录执行 New-Item -ItemType File -Path test-results/ble-link.stop，后续再启动前需移除停止标记。
- 无法保证无线零中断。建议持续检查 ble-link.log，断线、错误或计数重置需单独记录。防睡眠增加耗电。

## 2026-12-15 - 六皮肤固件扬声器真机测试

### 目标与范围
- 组员一及集成负责人复核本地扬声器播放，保留 UI 和 BLE，不启用蓝牙音频。用户确认 SPK、供电及跳线，授权备份并仅烧录主程序。

### 决策与修改
- 旧镜像 help 仅有无自动清理的 codec_hp_sin1k_test，未使用。保留试烧工作树 test-results/pose-merge-c1fd074 原有 UI 修复，在该工作树 project/proj.conf 启用 HCPU 音频，src/SConscript 纳入从产品仓库同路径复用的 src/diagnostics/speaker_test.c。未更改接口，未提交。
- 烧录前复制并核对本地旧主程序 releases/pre-speaker-20261215-c1fd074-main.bin，SHA256 C84696DC526097495D285FF96496058600249A4FDA0D8C7C9CA759EF5685D96E，匹配上次烧录记录，非本次 Flash 回读。

### 验证
- scripts/ports.ps1 确认 CH340，scripts/serial-command.ps1 -Port COMx -Command 'ble_test' 确认已连接。试烧工作树 scripts/doctor.ps1 在沙箱遇 DLL 错误，本机通过。scripts/build.ps1 -Jobs 8 完整构建通过，保留 SDK 链接警告。确认皮肤及动作开关和资源编译，主程序 6264940 字节，SHA256 63CB7A52745BDF3E197AC9EADB63748575DBCAA47D82859A1AAA73D3E891A9D2。
- sftool -p COMx -c SF32LB52 -m nor write_flash --verify <main.bin>@0x12020000 通过，未写引导程序与分区表。ui_status PASS。烧录中断旧 BLE 会话并释放临时防睡眠，16:06:44 恢复 GATT 读取。
- scripts/serial-command.ps1 -Port COMx -Command 'speaker_test' -ReadSeconds 5 输出 MANUAL_CONFIRM，1 kHz、16 kHz 单声道、1500 ms，audio_close done，随后 ble_test connected=1。

### 最终状态与风险
- 用户人工确认听到清晰连续的测试音，本地扬声器短音验收通过。音频已关闭，串口释放，保留六皮肤音频测试固件和 BLE 后台连接，恢复后连续 8 次读取成功。未测试长音频、语音播报或音质指标，后续可验证短语音播放。原临时防睡眠按旧会话结束释放。

## 2026-12-15 - 集成手表、硬件、Web 中继与 AI 后端

### 目标与范围
- 以 c6258cd 为基础，合入组员二 adfd905 和组员四 24f22e4。项目负责人授权本轮测试通过后合入 main，再由各线复核。未发布镜像。

### 决策与修改
- 保留六皮肤 UI 和两个图像开关。接入 HCPU 音频、扬声器、麦克风、语音采集和中继。默认使用本地回复与四字节诊断，实验 BLE Sync v1、旧 20 字节中继、串口中继及 HTTPS 互斥，避免多个消费者争抢 UI 请求。
- 保留新版 AI 后端、Web BLE 协议、中继和资产处理，并从旧 PR #1 的 5013cd6 提取三个桌面工具。两侧开发日志均保留。更新进度与构建交接说明，不引入旧备份分支、环境配置、构建产物或设备录音。

### 验证
- git fetch origin、git worktree list、git diff、git rev-list 和 gh pr list 核对分支。在独立工作树运行 scripts/doctor.ps1 通过。git checkout-index 导出短英文路径快照运行 scripts/build.ps1 -Jobs 10 通过，默认 main.bin 6269692 字节。分别单独启用 CONFIG_VELAPET_AI_BLE_CHAT、CONFIG_VELAPET_LEGACY_BLE_RELAY、CONFIG_VELAPET_SERIAL_RELAY 并运行 scripts/build.ps1 -Jobs 12 均通过。保留 SDK 链接警告。
- scripts/test-unit.ps1 通过 5/6/7 组，node scripts/test-frame-durations.js 通过 56 项，scripts/test-ai-mailbox.ps1 三种模式通过。scripts/test-watch-ble.ps1 -CJsonDir <SDK-cJSON> 通过。python scripts/test-watch-https.py --cjson-dir <SDK-cJSON> --mbedtls-source <上游源码> 用厂商移植版缺 timing_alt.h，改按脚本要求使用上游 Mbed TLS v2.28.10 后通过。
- scripts/test-ai-backend.ps1 通过 40 项，保留 TestClient 弃用警告。host/ai-backend/tools 下 smoke_http.py、desktop_smoke.py、export_default_pets.py 通过。host/web/tools/ble-bridge 下 python -m pytest -q tests 通过 25 项。python -m unittest discover -s host/local-asr/tests 通过 7 项，python host/ble-ai-bridge/current_bridge.py --self-test 通过。

### 最终状态与风险
- 未烧录、未操作蓝牙、未调用付费模型。新集成固件仍待 UI、音频、BLE 和语音真机回归。请组员一复核音频与传输，组员二复核聊天 UI，组员三、四复核 BLE 协议、vp_net_chat 与后端兼容性。


## 2026-12-19 - 电脑端表宠回复朗读与真机试播素材

- 在 Windows 桌面 Demo 添加按需朗读。使用主机本地 Kokoro 的三套默认表宠音色，并使用发送请求时选中的宠物。语音依赖可以单独安装。
- 增加任意聊天文本的 WAV 和板端 16 kHz、16 位、单声道裸 PCM 导出。说明见 `docs/pet-voice.md`。
- `scripts/test-ai-backend.ps1` 通过 40 项，保留一条 Starlette 弃用提示。`desktop_smoke.py --voice` 用临时回环后端生成回复、运行真实语音模型、捕获 Windows 播放入口的 WAV 并检查 PCM。用命令行单独导出短样音通过。手表播放及扬声器试听待现场确认。

## 2026-12-22 - 固定回复验收包交接

- 在 `docs/pet-voice.md` 登记六条固定回复的发布附件和试播步骤。核对公开附件可见、SHA-256 与本地一致。板端试播待现场确认。

## 2026-12-22 - 本地合并展示主页与桌面语音、检查 Web 和试播伏伏

### 目标与范围
- 在独立工作树 codex/integrate-velapet-1222 合并本轮队员交付，保留原硬件工作区和 main。用户确认供电、跳线、USB、扬声器，授权两轮先备份后仅写主分区、各播放一次问候、恢复中继和本地提交。未推送或发布。

### 决策与修改
- git fetch --no-tags origin、git ls-remote --heads origin 和 gh pr list/view 核对分支与分叉库 PR。origin/main 为 430ecbf，Web 分支 166d62f、862c942、49820ea 和组员四 24f22e4 已在主线。git merge --ff-only origin/member-2/pose-rgb565-fix 到 40e0515，包含 9970091。git fetch origin refs/pull/8/head:refs/remotes/origin/pr/8，git merge --no-ff --no-commit origin/pr/8 后本地提交 5fc9724，合入 990398f 的桌面朗读与 PCM 导出。PR #1 的桌面工具已于上轮提取，旧 PR 与主线冲突，未重复合入。历史备份及姿态试验分支保留。
- 9c86ffc 修正 src/ui/ui_audio.*、ui_chat.c、ui_home.c，新增 src/services/pcm_playback.*、tests/unit/test_pcm_playback.c 和 tests/hardware-in-loop 下准备脚本及试播命令。同步 src/SConscript、tools/stub、.gitignore 和 docs/watch-voice-trial-2026-12-22.md。请组员二复核手势、字幕计时与聊天，硬件线复核播放服务，组员四复核桌面导出。88f782d 单独在 project/proj.conf 启用 20 字节开发中继，不作为默认发布配置。
- SDK 实际由 audio_server.h 提供类型，删除无效 audio_types.h 引用，补 add_system_line 和 add_bubble 的前置声明。处理短写、排空超时、连点和气泡一次性定时器失效。保留 11/15 音量。线上模型文本没有对应手表实时语音合成，仅完全离线预设分支有聊天播音。

### 验证
- scripts/verify-sdk-lock.ps1 -SdkRoot <外置 SDK>、scripts/doctor.ps1、scripts/test-unit.ps1（5/6/7）、scripts/test-ai-mailbox.ps1（三种模式）通过。沙箱内工具链报 WinError 623，授权后可用。node scripts/test-frame-durations.js 57 项、node scripts/test-talk-audio.js 46 项通过。首轮编译发现前述头文件和声明错误，修复后完整构建通过。PCM 主机测试修正桩重置时钟的问题后通过，覆盖短写、零写超时、中断、对齐与关闭失败。
- Web 隔离环境按锁文件执行 pnpm install --frozen-lockfile --ignore-scripts 和 pnpm check，通过类型检查、共享库 2 项、API 6 项和双端构建，保留分包过大警告。两个页面应用没有自带测试。server 与 tools/ble-bridge 分别执行 python -m pytest tests，97 和 25 项通过。无头 Edge 用本机 pages.cjs 及 real-pages.cjs 分别验证 Mock 与 Real，用户 7 页、管理 5 页均能登录后加载。Real 使用临时 SQLite 种子数据，登录前会话查询返回 401，登录及后续 33 个请求为 200。未验证真机运动同步、PostgreSQL 或付费生图。导出按钮未绑定，部分转化及成长历史仍静态，未见商品或订单路由。
- scripts/test-ai-backend.ps1 40 项通过，保留 Starlette 弃用提示。按 docs/pet-voice.md 校验 Kokoro 模型并执行 python host/ai-backend/tools/desktop_smoke.py 及 --voice，两次通过，系统播放入口被测试桩拦截。用 tests/hardware-in-loop/prepare_greeting.py 核对来源仓库 36tar/huangshan-ulp-device 发布 pet-voice-acceptance-v0.1.0，六条 PCM 和 WAV 一致。VELAPET_GREETING_TEST=1 下 scripts/build.ps1 -Jobs 12，保留 SDK 链接警告。两轮均确认 AUDIO、AUDIO_USING_MANAGER、图像、中继配置及镜像内 38 个姿态、12 个皮肤数组、13 段内置语音和原始问候。
- 在原会话释放串口后，scripts/ports.ps1、scripts/serial-command.ps1 -Port COMx -Command ble_test、scripts/flash-main-trial.ps1 -Port COMx -Confirm。首轮备份 releases/pre-voice-trial-20261222-164600-main-8MiB.bin 的 SHA256 为 2E3B60AF28487B02B1AAD148EEBDA7DB993EDC83041BA06DEAAD42B511F99990，程序匹配 e57bf06。首版 7129868 字节，SHA256 2BF7C55845F0D27D81AD7392FC0C88D77F1A70D1C65695B95C8147B9CC9C7DF7，Verify success。help、ui_status、greeting_test 核对，用户确认整句清晰、无杂音截断、音量合适。首版写入 56412 字节，drained=0 close=0，未通过缓存排空检查。恢复 BLE 和语音后再经用户授权复测。
- 锁定 SDK 的音频服务每次只取整块 1600 字节，修正版增加 1188 字节静音。第二轮备份 releases/pre-voice-trial-20261222-165354-main-8MiB.bin 的 SHA256 为 48B39FC97ACD35C36A67B33C8C69C272FEA3EA8FE6065B36821C0AA914DAE495，逐字节匹配首版程序。
- 第二轮在 0x12020000 写入并校验成功，未动引导程序和分区表。88f782d 对应 releases/watch-voice-88f782d-20261222.bin，7130068 字节，SHA256 DB5E07E8B0FBF5AAE138A35AE6A6DA7558E6AB49F3824B4790934E48850CAA71。greeting_test 回执 MANUAL_CONFIRM bytes=56412 padding=1188 drained=1 close=0，音频关闭。用户确认第二次问候同样完整清晰、无杂音、音量合适。
- 16:58:27 本机中继重连，session=1，20 字节、connected=1、VOICE_READY。最初 ui_status WAITING taps=0，随后有真实导航、签到和 PET_TAP1、PET_TAP2、PET_LONG 事件。用户确认三种手势动作与声音对应、字幕同步、连点正常、音量合适。17:00:50 PET_LONG 后一秒出现 PET_TAP1，clip=7 在 56000 字节时被打断，不能仅凭日志区分用户另点与松手误触。
- 锁定 SDK 的 lv_indev.c 在长按松手后仍发 CLICKED。在本机 test-results/check-hold.c 用提取的回调模拟按下、长按、释放，复现 LONG SINGLE。69497b5 修正 src/ui/ui_anim.c 和 ui_anim.h，已处理长按时忽略本次松手点击。gcc -std=c99 test-results/check-gestures.c -o test-results/check-gestures.exe 并执行，模拟长按释放、单击、双击通过。帧与语音脚本、完整构建及镜像资源复核均通过。候选镜像 7130076 字节，SHA256 C6D2DB74AB9959A0CD1480C346713D35D27F5EC6E3D93294403DAE3127753159。

### 最终状态与风险
- 保留用户已验收的 88f782d 主程序，另存长按修复候选镜像 releases/watch-voice-69497b5-20261222.bin。候选未烧录，长按释放后不再误触的真机确认待下一轮。真实画面与听感按用户反馈记录，不能推断所有皮肤或连续压力场景均通过。
- 电脑蓝牙开启，CH340 由联合语音中继占用，回环后端和中继保持运行。在原产品工作区的 test-results/session-20261222-final 下查看 voice-relay.log、voice-backend.log，创建 stop 文件可结束本机服务。17:02:30 同一会话读取 502 次。新版已核对 BLE 和语音握手，尚未在此版重复云端请求或完整语音转写。测语音时保持 USB 连接，点语音后检查转写，手动发送，复核后端来源与板端回执。
- Web 复核细节见 docs/web-review-2026-12-22.md。正式版 Web 同步、运营导出与商品功能待组员三、四评审。编译和验证过程未更改外置 SDK。

## 2026-12-22 - 管理端用浏览器直连手表并可视化诊断采样

### 目标与范围
- 在本地集成分支 codex/integrate-velapet-1222 的 db0f56c 上开发，供组员三评审。使用已有 GATT 读取能力，不改固件、跨线接口、账号权限或后台同步统计。模拟演示和本机蓝牙分离。

### 决策与修改
- host/web/apps/admin/src 下的 router.ts、layouts/AdminLayout.vue、pages/DevicesPage.vue、pages/LoginPage.vue 增加管理员入口、深链接登录回跳和后台桥接标识。新增 pages/BluetoothPage.vue、bluetooth/watchGatt.ts、bluetooth/useWatchLink.ts、bluetooth/useWatchLink.test.ts。新增 host/web/docs/WEB_BLUETOOTH.md，更新 host/web/README.md。
- 按 src/services/ble_service.c 的广播名称筛选 VelaPet-BLE，首次读到 4 字节诊断数据才显示连接成功。按 src/services/vp_ble_chat_gatt.c 选读 Sync v1 的序列号、协议和传输状态。保留手表当前配置，页面不访问 AI 特征，不下发指令，不将调试值映射为步数、电量或云端连接状态。
- 首次读取后支持单次和每批 10 次串行读取、停止、断连、曲线、成功与总次数与标明来源的 CSV。最近 60 条保留在页面内存，新会话清空。模拟模式不请求蓝牙，设备身份与后端账号无绑定关系。

### 验证
- 在 host/web 执行 pnpm check。首轮构建后补入测试，单独执行 pnpm --filter @velapet/admin test 与 typecheck，修正测试中 DataView 泛型不一致，新增连接晚到和断开时跨会话隔离两例。最终 pnpm check 通过类型检查、管理端 11 项、共享库 2 项、API 6 项及管理端和用户端构建。用户端无自带测试。保留原有分包超过 500 kB 的提示。
- 5174 端口被 Windows 拒绝监听。用 Vite preview --host 127.0.0.1 --port 18553 --strictPort 启动本机管理端，/bluetooth 返回 200。执行本地 node test-results/ble-page.cjs，无头 Edge 核对鉴权回跳、设备页入口、模拟演示首次加 10 次读取、曲线、CSV 共 11 条且来源为 demo、390 像素宽布局、无蓝牙时提示。通过注入 GATT 测试替身核对只读特征、单次、停止、意外断开、重连和离页释放。截图在本地 test-results/ble-demo.png 与 ble-mobile.png。
- VITE_API_MODE=real 下执行管理端 pnpm exec vite build，临时 SQLite 演示库搭配 uvicorn 和 node test-results/ble-real.cjs。登录前 me 和 refresh 均为 401，登录后 14 个请求返回 200。管理端 6 页能加载且模拟手表可用。临时后端已停止。git diff --check、新增文件空白检查和文档相对链接检查通过。

### 最终状态与风险
- scripts/ports.ps1 确认一块 CH340，端口仍由原语音中继占用。18:57:19 原中继会话 2 心跳 reads=2563、mode=backend。本轮未由浏览器实际选择手表，未打开串口执行 ble_test 或改动蓝牙、供电、Flash。未修改固件，无需重建。沿用 88f782d，未重测语音或云模型。保留本机管理端 Mock 预览。未提交或推送。
- 后续须在有人可操作浏览器选表时短暂释放中继，按 host/web/docs/WEB_BLUETOOTH.md 对照板端 ble_test、实采 CSV 与恢复后的中继心跳。诊断服务不提供实时运动、任务或电池数据。真实业务同步与授权写入仍需对应负责人评审。
- 19:07 最终复查更新。原中继最后正常心跳为 18:57:49，18:57:59 出现 SerialException，随后连接超时，19:07:41 仍在重试。重新执行 scripts/ports.ps1 和 Get-PnpDevice -PresentOnly -Class Ports，只有蓝牙虚拟串口，已无 CH340，无法执行 ble_test。BleakScanner.discover(timeout=10, return_adv=True) 能发现其他广播，未发现 VelaPet-BLE，未建立额外连接。后端 /health 正常，管理端预览 /bluetooth 返回 200。未切换中继或重启蓝牙。恢复真机前须确认 USB 数据线、供电和手表广播，再核对自动重连及语音就绪。

## 2026-12-22 - 浏览器选表真机复测与语音中继恢复

### 目标与范围
- 在现有 codex/integrate-velapet-1222 工作树及手表 88f782d 上验证管理端浏览器直连。用户允许短时切换中继，测试后恢复 AI 和语音转写。本轮没有修改产品代码、固件、公共接口或外置 SDK，不构建、不烧录、不提交和推送。

### 决策与修改
- 仅追加日志。一次性 Windows 诊断和验收辅助脚本留在本地忽略目录 test-results，包括 web-native.ps1、web-native.cjs、web-local.ps1、lab-host.cjs、lab-client.js 和 web-restart-radio.ps1。普通管理端预览保留在本机 18553 端口。临时回环验收页为同一管理端构建提供手动启动、信号及恢复提示，使用完毕后自动退出，不作为常规入口。测试期间不在浏览器存储设备凭据。
- 本地证据位于 test-results/native-192734，含 screen.log、bleak-only.csv、report.html、report.png 和本轮原生命令快照 diagnose-once.ps1。此快照含测试结束保护条件，仅作命令复核。中继日志位于原产品工作区的 test-results/session-20261222-final。

### 验证
- scripts/ports.ps1 与 scripts/serial-command.ps1 -Port COMx -Command ble_test 核对唯一 CH340。USB 重新接入后调试端口发生变化，原进程仍使用旧端口，蓝牙已连但 VOICE_RETRY SerialException。板端地址与原中继目标一致，恢复时改用重新枚举的端口。未将地址或设备凭据写入验收记录。
- test-results/web-native.ps1 首次选表未返回目标，随后独立窗口未操作成功，超时后均恢复中继。改用 test-results/web-local.ps1 本机单页验收。无头 Edge 验证登录准备按钮，用独立模拟验证采样和退出逻辑。19:29:22 用户在单页启动真机测试，19:29:23 原中继断开。用户反馈浏览器找不到兼容设备，未获得浏览器真机样本。电脑操作技能禁止代为处理隐私或安全授权，选表由用户操作。
- 板端 powered=1 advertising=1 connected=0。执行 ble_test stop 和 ble_test start 均 PASS，广播时限 300 秒。BleakScanner.discover 多次按名称和板端地址未发现目标。依照已有授权运行 web-restart-radio.ps1，Windows 蓝牙 On → Off → On。重启后一轮能发现两条其他设备广播，未找到对应手表。按厂商标记 VP 01 和地址再次复查未发现。尚不能区分固件广播、扫描响应和 Windows 发现问题。
- 19:32:48 至 19:32:59 以当日板端地址建立独立 BleakClient，匹配 01000000 诊断服务，read_gatt_char 读取 02000000 特征且 use_cached=False。每次等待约 1 秒，共 11 次全部读到 4 字节，值均为 00 00 00 00。平均 75.3 ms，范围 18.4 至 125.1 ms。未写入诊断特征。已断开独立客户端。该结果只证明 Windows 按地址连接和 GATT 读取，不能计入 Web Bluetooth 直连通过。Edge 复查本地报告 11 个数据点，390 像素宽无横向溢出。
- 19:33:19 MODEL_READY，19:33:27 CONNECTED bytes=20、VOICE_READY、connected=1。19:34:17 VOICE_CAPTURE bytes=66560，19:34:18 VOICE_RESULT board=READY bytes=6。用户确认转写正确并手动发送。19:34:24 板端 request=PASS id=1 kind=4，后端 POST /api/v1/chat 返回 200，19:34:26 source=deepseek，19:34:27 板端 result=PASS id=1 和 DELIVERED source=cloud bytes=69，用户确认表端收到回复。没有记录语音或对话正文。

### 最终状态与风险
- 蓝牙开启，主程序仍为 88f782d，未改动 Flash。原本机 DeepSeek 后端、蓝牙和语音中继均已恢复，CH340 保持由语音中继占用。19:35:28 同一会话读取 254 次。继续使用语音输入需保持 USB 数据连接。
- 后续建议硬件线和组员三在中继暂停时以手机扫描器交叉核对主广播包、厂商标记与扫描响应中的完整名称，再验证浏览器选表。现有证据不足以将问题归因于某个单独模块。

## 2026-12-22 - 修正 BLE 广播发现并完成浏览器真机直连

### 目标与范围
- 在本地集成分支 codex/integrate-velapet-1222 的 db0f56c 工作树排查按地址可连但浏览器找不到手表的问题。修复发现后用真机核对 Web Bluetooth 读取、断连及 AI 和语音恢复。未提交或推送。用户确认硬件，授权备份后只烧主程序，含此前 69497b5 的长按释放修复。

### 决策与修改
- 硬件线复核 src/services/ble_service.c。固定版本 SDK 的 bf0_sibles_advertising.c 默认返回 GAPM_ADV_MODE_NON_DISC，原固件使用可连接模式但未覆盖发现模式，完整名称仅在扫描响应中。现在显式选择 GAPM_ADV_MODE_GEN_DISC，主广播同时放完整名称 VelaPet-BLE 和原厂商标记，扫描响应列出诊断服务的 128 位 UUID。未修改 SDK、GATT 特征、20 字节聊天协议、广播时长或发射功率。
- 组员三复核 host/web/apps/admin/src/bluetooth/watchGatt.ts 与 useWatchLink.test.ts，筛选由仅匹配名称改为匹配名称或诊断服务 UUID，仍需有效的 4 字节诊断值。新增 tests/hardware-in-loop/check_ble_discovery.py，补充 host/web/docs/WEB_BLUETOOTH.md。Windows 辅助扫描使用 DeviceWatcher 触发终端发现，AdvertisementWatcher 读取广播，不发起 GATT 连接，不把缓存中的名称当作实时广播。
- 本轮使用忽略目录 test-results 下的 compare-air.ps1、aep-check.py、web-adv.ps1 及之前的本机临时验收入口。仅处理选表期间的中继切换、扫描与采样证据。普通管理端仍需手动协调中继和浏览器的连接时段。

### 验证
- scripts/verify-sdk-lock.ps1 -SdkRoot <固定外置 SDK>、scripts/doctor.ps1 通过。VELAPET_GREETING_TEST=1 下 scripts/build.ps1 -Jobs 12 构建通过，保留 SDK 的链接及分区警告。核对目标 sf32lb52-lchspi-ulp_hcpu、AUDIO 与 AUDIO_USING_MANAGER、图像和 20 字节中继配置，以 arm-none-eabi-nm 确认 38 个姿态、12 组皮肤图像、13 段内置音频、问候 PCM 与诊断命令均保留。未更改素材，未播放额外测试音。
- 在 host/web 执行 pnpm --filter @velapet/admin test，11 项通过。pnpm --filter @velapet/admin build 类型检查与打包通过，保留大分包警告。node test-results/ble-page.cjs 无头 Edge 复核模拟采样、CSV、移动布局、断连与不支持时提示通过。
- scripts/ports.ps1 与 scripts/serial-command.ps1 -Port COMx -Command ble_test 确认唯一 CH340 和同一手表。test-results/compare-air.ps1 调用 scripts/flash-main-trial.ps1 -Port COMx -Confirm，先备份 8 MiB 主分区，原程序前缀哈希匹配 88f782d。备份 releases/pre-voice-trial-20261222-194319-main-8MiB.bin，SHA256 F9E850BE1C15870C8A192361CCFF41DD35BFCE73FD3D58E9108C86ECF0BF1A75。新程序 releases/watch-ble-discovery-403dcb5e-20261222.bin，7130132 字节，SHA256 403DCB5EC412DFA5511640B893759F0A814D5FC93E516278FB8589FD3431C43E。按 0x12020000 写入并 Verify success，未动引导程序和分区表。启动后 ui_status 为 WAITING，ble_test 为 powered=1 advertising=1 connected=0。
- test-results/discovery-194249 下记录 Windows 11 普通主动 9 秒与低延迟 8 秒扫描。新旧镜像在这些时段均为附近设备总数 0，新版另一次被动 6 秒也为 0。不能据此推断手表没有广播。开启 Windows 未配对 BLE 终端发现和扩展广播接收后，5 秒收到 28 台附近设备的实时广播。随后普通扫描 5 秒有 26 台，当时手表由中继连接。
- 真机测试前 19:52:08 释放中继。19:52:14 接收与板端地址一致的实时数据，主广播 Flags=0x1E，名称和厂商标记均匹配，扫描响应有诊断服务 UUID。用户确认电脑能搜到，手机本轮未搜到。19:52:23 浏览器完成首次诊断读取，串口同时为 connected=1，随后 10 次均成功。19:52:33 结束，断开后 advertising=1 connected=0。所有 11 条均为 00 00 00 00，平均 64.1 ms，范围 19.7 至 127.5 ms。证据在 test-results/native-194952 下的 air.log、screen.log、board.log、watch.csv、report.html、report.png。无头 Edge 复核报告 11 点、CSV 链接、390 像素布局。
- 将现场辅助扫描逻辑整理为 check_ble_discovery.py --windows-discovery，9 组合成数据包逻辑测试通过。已恢复中继后运行 6 秒，只读扫描收到 27 台附近设备且回调无错误，手表已连接不再广播，目标 0、脚本返回 FAIL。该次仅验证接口运行，真机发现依据为中继释放期间的现场记录。
- 19:52:43 联合中继重新连接，20 字节、VOICE_READY、connected=1。19:53:10 与 19:53:22 两次 VOICE_RESULT board=READY。两次 POST /api/v1/chat 均返回 200，source=deepseek，19:53:16 和 19:53:27 分别回传 81、72 字节，板端均 request=PASS、result=PASS。用户确认转写正确且收到 AI 回复。不保存语音与对话正文。

### 最终状态与风险
- 保留上述新版主程序。原语音中继占用 CH340，USB 继续供电及传输音频，电脑蓝牙开启。19:55:17 心跳为同一会话读取 319 次。常规管理端预览 18553 返回 200，临时 18555 入口已退出。新一轮直连仍须先释放中继。
- 电脑真机直连通过。固件、浏览器匹配和 Windows 发现共同作用，未独立证明哪个因素是唯一原因。手机兼容性及长按修复的单独真机验收仍待后续，按新文档在手机专用观察时段核对，不与电脑抢连接。

## 2026-12-22 - 手表实况与 Web 蓝牙、AI 和语音共享验收

### 目标与范围
- 在 codex/integrate-velapet-1222 工作树 db0f56c 上继续开发本地演示。浏览器直读运动、电源与表宠快照，同一台 Windows 电脑的共享中继负责 AI 对话和本地转写。未改 SDK、正式 Sync v1、云端接口或业务公共头文件，未提交或推送。

### 决策与修改
- 硬件线复核 project/proj.conf、src/services/watch_telemetry.c 与 .h、live_frame.h、ble_service.c 和 src/diagnostics/asr_capture.c 与 .h。开启 I²C3 和 ADC1，核对 QADSPI 屏、BSP 传感器供电、PA40/39 和 IMU 标识后设置 26 Hz、±2 g 与硬件计步。独立线程约 40 ms 读取加速度，2 秒读取累计计步，10 秒读取经 SDK 校准的 bat1 通道 7，采音期间推迟 ADC。失效样本不冒充有效零值。
- 手表端复核 src/main.c 的主线程接入。沿用 velapet_motion 模型和 velapet_service_record_steps，首个计步值作基线。UI 线程每秒从唯一业务快照编码，GATT 回调只复制 20 字节缓存。新增 04000000 开头的只读特征，保留 4 字节诊断和原有 AI 信箱。主机测试补充 scripts/test-unit.ps1 和 tests/unit/live_frame_test.c。
- 组员三复核 host/web/apps/admin/src/bluetooth 下的 liveFrame、watchGatt、useWatchLink 与测试，以及 components/WatchOverview.vue、WatchJoin.vue、pages/BluetoothPage.vue。实况和诊断错开读取，各保留最近 60 条。实况按序号去重，过期、旧固件、无效值与模拟来源分别展示。页面只读诊断与实况，CSV 为诊断采样。使用说明见 host/web/README.md 和 host/web/docs/WEB_BLUETOOTH.md。
- 后端线复核 host/ble-ai-bridge 下的 current_bridge.py、shared_gatt.py、watch_session.py、web_admin.py、windows_discovery.py、tests 和 README.md，host/local-asr 下的 device_asr.py、voice_session.py、requirements-session.txt，以及 tests/hardware-in-loop/check_ble_discovery.py 和 check_live_watch.py。参考原产品工作树已有联合中继脚本，保留单一 AI 消费者、CH340 音频采集与本地模型，改为 WinRT 显式共享打开后再枚举特征。旧中继实测导致第二客户端被拒绝，Windows 返回 SHARING_VIOLATION。共享预览仅监听回环地址，同源请求只能查询状态、申请短时释放、通知恢复。选表后自动重连，未完成选表时 60 秒后重试。
- 只在忽略的 test-results 下使用临时脚本和日志。未记录用户语音、聊天正文、地址和凭证到版本库。实况仅限受控开发环境，当前开发服务无设备级身份校验。各线合入前仍须复核新增协议与采样范围。

### 验证
- scripts/test-unit.ps1 通过核心 5、业务服务 6、运动模型 7 例以及快照向量与边界检查。保持 VELAPET_GREETING_TEST=1，scripts/build.ps1 -Jobs 12 在固定 SiFli-SDK 下完整构建 sf32lb52-lchspi-ulp_hcpu 通过，保留 SDK 链接警告。核对 AUDIO、AUDIO_USING_MANAGER、VELAPET_LEGACY_BLE_RELAY、皮肤与姿态开关，用 arm-none-eabi-nm 核对 38 个姿态、12 组皮肤图像、13 段语音、问候 PCM 与诊断符号。
- 用户确认供电、跳线、USB 及烧录范围。scripts/ports.ps1 枚举唯一 CH340，scripts/serial-command.ps1 -Port COMx -Command ble_test 核对设备。test-results/flash-live.ps1 调用 scripts/flash-main-trial.ps1 -Port COMx -Confirm。先备份 8388608 字节至 releases/pre-voice-trial-20261222-200722-main-8MiB.bin，SHA256 C80A12B186E3685F70D97FCB085D915A9B16780718A72CE72E3E4B4BCBF0D770，主程序前缀匹配 403DCB5E 版。仅在 0x12020000 写入新版并收到 Verify success。releases/watch-live-107dc42d-20261222.bin 与构建结果均为 7136544 字节，SHA256 107DC42DD422A18F8658ECAA6EC3DCDAADF7A8AA3556C8F83810CDA0D20523E2。未动引导程序和分区表。
- 启动后 ble_test 为 powered=1 advertising=1 connected=0。live_status 三次返回版本 1、序号 10/12/15、有效标志 7、静止、4331 至 4332 mV、等级 1。串口摘要见 test-results/live-board-200710。实机有界脚本 python tests/hardware-in-loop/check_live_watch.py 在共享中继运行时 6 次读取通过，见 test-results/shared-start-201626/shared.log。
- host/web 下 pnpm check 类型、23 项测试和两个应用构建通过，保留大分包提示。node test-results/live-page.cjs 与隔离的 dry-share.py、dry-share.cjs 使用无头 Edge 验证图表、暂停恢复、CSV、断线、旧固件、移动布局及同源选表流程。python -m unittest discover -s host/ble-ai-bridge/tests 通过 5 项，host/local-asr/tests 通过 7 项。watch_session.py 与 check_ble_discovery.py 的 --help 可运行。18 个文档相对链接存在，git diff --check 未发现空白错误。
- 20:18 首次在中继已连接时打开浏览器超时。释放广播并由网页先连接后，中继 20:18:59 重新加入。test-results/browser-live-201744/screen.log 在 20:18:52 至 20:25:41 记录到 355 帧页面观测，包含 8 位序号回绕。20:19:33 板端收到转写，20:19:39 DeepSeek 回复 81 字节并 result=PASS，同期网页持续刷新。用户摆动手表后观测到静止、轻活动、行走和静止，步数从 0 到 9、15、20、25。用户确认状态变化、步数增加、转写与回复正常。
- 续接时原管理端和后端已停止，重新枚举并读取 ble_test、ui_status 和 live_status，确认同一手表和有效快照，无需再次写入。23:50:22 恢复本机共享管理端与联合中继。test-results/console-resume-235014/shared.log 复测六帧通过，累计 25 步、VBAT 4305 mV、静止、等级 1、经验 0/100。
- 正式入口复测，23:50:57 主动释放中继，23:51:07 自动恢复 session=2、VOICE_READY、connected=1。23:51:25 转写回执 board=READY，23:51:27 request=PASS，23:51:30 source=deepseek、result=PASS、DELIVERED source=cloud，84 字节。用户确认网页同时持续刷新。证据见 test-results/session-console/voice-relay.log。23:53:52 页面 HTTP 200、共享状态 online、后端 ok 且鉴权开启。

### 最终状态与风险
- 当前运行 107DC42D 主程序，电脑蓝牙开启，唯一 CH340 交由语音中继占用。共享管理端 http://127.0.0.1:18555/bluetooth 与 AI 后端保留运行。首连或重新授权可能短暂中断聊天与转写，稳定后已验证并行运行。仅本机当前会话，关闭服务或重启后需按文档启动。
- 本轮仅 USB 供电，无电池。实测 VBAT 不换算电池百分比。当前步数是开机累计，摆动触发计数不能证明行走精度。后续需验证已知步数、静止误计、日切与持久化、实际升级变化和接入真实电池后的电量标定。

## 2026-12-23 - 汇合手表试烧、桌面语音与 Web 蓝牙实况

### 目标与范围
- 在独立分支 codex/watch-voice-1223 上整合组员二、组员四、昨日手表试烧以及共享中继与 Web 实况。项目负责人授权同一份 PR，评审由负责人安排，满足仓库评审要求后才可合入 main。保留原硬件与试烧工作树。

### 决策与修改
- git fetch --no-tags origin main member-2/pose-rgb565-fix、gh pr view 8 核对 main 为 9ea30f9，PR #8 最终源提交为 071aa33。相比试烧时的 990398f，新增声库交接文档与日志。8fd1e5c 在主线基础上合并 db0f56c，保留双方的日志、固定音库链接与历史提交。e41f957 合并组员二的 239ce95，保留其前置声明位置，消除 Git 自动合并后出现的重复声明。src/ui/ui_chat.c 与 239ce95 内容一致。
- 用 git merge-base --is-ancestor 验证 e57bf06、763e7e9、24600bb、9970091、40e0515、239ce95、9ea30f9、5fc9724、9c86ffc、88f782d、69497b5、db0f56c 均已纳入。保留短写重试、尾块补齐、排空等待、单次气泡定时器清理及长按松手保护。固定 SDK 的 middleware/audio/include/audio_server.h 同时声明 audio_open 和 audio_open2。核查 audio_manager/audio_server.c，普通播放可自动路由，板载扬声器由 pcm_playback_run 显式指定 AUDIO_DEVICE_SPEAKER。更新 docs/pet-voice.md 和 docs/watch-voice-trial-2026-12-22.md，区分 8 KiB 播放写缓存和 16 KiB 诊断写缓存。
- f7616a4 按清单核对并纳入昨日 37 个改动文件和追加日志。包括 project/proj.conf、src/main.c、src/diagnostics、src/services、host/ble-ai-bridge、host/local-asr、host/web、测试脚本与文档，详见上一条。硬件线复核 ADC、IMU、GATT 和音频，手表端复核手势及快照，Web 线复核页面、协议和访问范围，后端线复核中继与桌面语音对接。当前默认配置保留已验收的 20 字节实验中继，不与正式 Sync v1 同时启用。

### 验证
- scripts/verify-sdk-lock.ps1 -SdkRoot <外置 SDK>、scripts/doctor.ps1 和 scripts/build.ps1 -Jobs 12 通过，目标 sf32lb52-lchspi-ulp_hcpu。默认镜像 7079860 字节，SHA256 38AFB8F40F7133913B7018812B296295A8663E254032AE0D487D7DAD577351B6，无问候试验命令。python tests/hardware-in-loop/prepare_greeting.py <验收包> 六条校验通过，VELAPET_GREETING_TEST=1 构建 7136544 字节，SHA256 689A4ED90E16EDC359CE05026504CE868A89E8FB0EAF5A78B63202BAB415BFD4。逐字节对比昨日 107DC42D 镜像，仅偏移 0x97F9F 的编译日期由 22 日变为 23 日。两次检查固件符号均有 38 个姿态、12 组皮肤、13 个内置语音及 audio_open2、共享中继和快照诊断。
- scripts/test-unit.ps1 通过 5/6/7 例与快照向量测试，scripts/test-ai-mailbox.ps1 三种模式通过。node scripts/test-frame-durations.js 57 项、node scripts/test-talk-audio.js 46 项通过。按试播文档用 gcc 编译并执行 tests/unit/test_pcm_playback.c 通过。将当前手势回调放入昨日的主机模拟环境，gcc -std=c99 test-results/gesture.c -o test-results/gesture.exe 后运行，长按松手、单击与双击回归通过。
- host/web 下 pnpm install --offline --frozen-lockfile --ignore-scripts 和 pnpm check 通过，23 项测试与双端构建成功，保留大分包提示。python -m unittest discover -s host/ble-ai-bridge/tests 5 项、host/local-asr/tests 7 项、scripts/test-ai-backend.ps1 40 项通过，保留 Starlette 弃用提示。文档相对链接及 git diff --check 通过。新增内容检查未发现实际蓝牙地址、凭证或本机配置，测试仅使用全零占位地址。

### 最终状态与风险
- 本轮只做源码汇合、构建和主机测试，未烧录、未开串口或中断中继。69497b5 长按松手待真机复测。动态 TTS 下发、真实行走精度和电池电量标定未验收。固件、音库验收包、环境和本机日志未加入版本库。合并前等待负责人组织跨线评审。


## 2026-12-23 - 动态语音回复 BLE 协议 v1

- 冻结 `ai_audio_v1` 的可选能力、字节序、分片、CRC、回执、单缓冲所有权及新请求打断语义。与现有 v1 文字、NACK 和历史同步分开验收，动态 PCM 交现有 `pcm_playback_run()` 播放。
- 用共同仓的 C 帧编解码与 Python 分片、重组器对照 5 个线向量，验证两边编码相同、坏帧 CRC 拒绝、1,024 字节消息在 182/82 字节 Frame 下的 7/16 片和倒序重组。当前交付为协议文档，板端及中继实现和真机试听待联调。

## 2026-12-23 - 语音播放接口对齐说明

- 保留 `e61238a` 的 SDK 双接口核对记录，按 PR #9 的实际代码修订业务路径。旧 `ui_audio` 使用自动路由，当前 `pcm_playback_run()` 与扬声器诊断均通过 `audio_open2()` 选定板载扬声器。
- 交叉核对锁定的 SiFli SDK 声明、实现、当前播放线程及诊断源码。在线 PCM 下发与独立板端回归仍待联调。


## 2026-12-23 - Windows 中继下发动态语音

- 为 `velapet-bridge chat` 增加 `--voice`。保留现有文字回复，设备协商 `ai_audio_v1` 后在 Windows 本地合成裸 PCM，按 BEGIN、DATA、COMMIT 停等发送。分片和状态回执可重传。新请求取消旧合成或下发，已入队的播放通过手表回报最终状态。
- Windows 桥接 31 项测试通过。另用真实 Kokoro 合成问候，生成 63,162 字节（约 1.97 秒），模拟接收端验证缺片 NACK、整段 CRC32 及丢失 COMMIT 回执后的幂等重传。新请求测试覆盖合成、传输和模拟播放三个时机。检查了 `chat --help` 的实用入口。
- 据 12 月 23 日真机回传，镜像 `107DC42D` 上三个长按稳定，验收包问候句回执为 `bytes=56412 padding=1188 drained=1 close=0`。这台电脑扫描时蓝牙无线电处于关闭状态，当前主线手表还未实现 `ai_audio_v1` 的接收路径。动态语音真机联调待板端接入。
