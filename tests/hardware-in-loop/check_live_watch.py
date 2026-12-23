"""Bounded Windows GATT read alongside the AI relay. No scan, writes or AI access."""
import asyncio
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "host" / "ble-ai-bridge"))
from shared_gatt import LIVE, SharedGatt


async def read_live(address):
    async with SharedGatt(address, LIVE) as client:
        sequence = set()
        for _ in range(6):
            raw = await asyncio.wait_for(client.read_gatt_char(LIVE, use_cached=False), 5)
            v, flags, seq, soc, steps, mv, level, exp, target = struct.unpack("<BBBBIHHII", raw)
            if v != 1 or flags & 0xc8 or (soc > 100 and soc != 255):
                raise ValueError("invalid frame")
            if (flags & 7) != 7 or not (1000 <= mv <= 4700 and level and target):
                raise ValueError("required fields missing")
            print(f"seq={seq} steps={steps} mv={mv} activity={flags >> 4} "
                  f"level={level} exp={exp}/{target} soc={soc if soc != 255 else 'NA'}", flush=True)
            sequence.add(seq)
            await asyncio.sleep(1)
        if len(sequence) < 3:
            raise ValueError("frozen sequence")


if __name__ == "__main__":
    addr = os.getenv("VELAPET_SCAN_ADDRESS", "")
    if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", addr):
        sys.exit("Set VELAPET_SCAN_ADDRESS from the current board first.")
    try:
        asyncio.run(asyncio.wait_for(read_live(addr), timeout=35))
    except Exception as exc:
        if isinstance(exc, (ConnectionError, ValueError)):
            print(str(exc))
        sys.exit("LIVE FAIL " + type(exc).__name__)
    print("LIVE PASS")
