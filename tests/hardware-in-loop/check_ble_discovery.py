"""Observe VelaPet advertisements on Windows. No pairing, GATT or device writes."""

import argparse
import asyncio
import os
import sys
from pathlib import Path
from uuid import UUID

from winrt.windows.devices.bluetooth.advertisement import (
    BluetoothLEAdvertisementType,
    BluetoothLEAdvertisementWatcher,
    BluetoothLEAdvertisementWatcherStatus,
    BluetoothLEScanningMode,
)

NAME = "VelaPet-BLE"
SERVICE = UUID("01000000-0000-0000-0074-6550616c6556")
MANUFACTURER = 0x0A4C
MARKER = b"VP\x01"


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "host" / "ble-ai-bridge"))
from windows_discovery import windows_discovery


async def scan(seconds, passive, low_latency, assist):
    address = os.environ.get("VELAPET_SCAN_ADDRESS")
    target = int(address.replace(":", ""), 16) if address else None
    watcher = BluetoothLEAdvertisementWatcher()
    watcher.scanning_mode = BluetoothLEScanningMode.PASSIVE if passive else BluetoothLEScanningMode.ACTIVE
    if assist:
        watcher.allow_extended_advertisements = True
    if low_latency:
        from winrt.windows.devices.bluetooth.advertisement import BluetoothLEAdvertisementScanParameters
        watcher.scan_parameters = BluetoothLEAdvertisementScanParameters.low_latency()
    loop = asyncio.get_running_loop()
    packets = set()
    devices = set()
    found = {}
    errors = []

    def observe(event):
        try:
            addr = event.bluetooth_address
            devices.add(addr)
            if target is not None and target != addr:
                return
            adv = event.advertisement
            name = adv.local_name == NAME
            marker = any(item.company_id == MANUFACTURER and bytes(item.data) == MARKER
                         for item in adv.manufacturer_data)
            service = any(uuid == SERVICE for uuid in adv.service_uuids)
            if target is None and not (name or marker or service):
                return
            response = event.advertisement_type == BluetoothLEAdvertisementType.SCAN_RESPONSE
            flags = int(adv.flags or 0)
            packet = (response, flags, name, marker, service)
            if packet not in packets:
                packets.add(packet)
                print(f"packet={'response' if response else 'advertisement'} flags={flags:#04x} "
                      f"name={int(name)} manufacturer={int(marker)} service={int(service)} "
                      f"rssi={event.raw_signal_strength_in_dbm}", flush=True)
            seen = found.setdefault(addr, set())
            if not response and name and marker and flags & 2:
                seen.add("primary")
            if response and service:
                seen.add("response")
        except Exception as exc:
            errors.append(type(exc).__name__)

    token = watcher.add_received(lambda sender, event: loop.call_soon_threadsafe(observe, event))
    try:
        watcher.start()
        with windows_discovery(assist):
            await asyncio.sleep(seconds)
            running = watcher.status == BluetoothLEAdvertisementWatcherStatus.STARTED
    finally:
        watcher.stop()
        watcher.remove_received(token)
    await asyncio.sleep(0.1)
    required = {"primary"} if passive else {"primary", "response"}
    ok = running and not errors and any(required <= seen for seen in found.values())
    print(f"discovery={'PASS' if ok else 'FAIL'} seconds={seconds} passive={int(passive)} "
          f"low_latency={int(low_latency)} assist={int(assist)} running={int(running)} devices={len(devices)} "
          f"targets={len(found)} errors={len(errors)} first_error={next(iter(errors), 'none')}")
    return 0 if ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=10)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--passive", action="store_true")
    mode.add_argument("--windows-discovery", action="store_true",
                      help="Run Windows BLE endpoint discovery in parallel with the radio scan.")
    parser.add_argument("--low-latency", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 60:
        parser.error("--seconds must be between 1 and 60")
    sys.exit(asyncio.run(scan(args.seconds, args.passive, args.low_latency, args.windows_discovery)))
