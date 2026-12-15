"""One-shot wired microphone capture, local ASR, and BLE text return."""

from __future__ import annotations

import argparse
import asyncio
import secrets
import sys
import threading
from pathlib import Path

import serial
from bleak import BleakClient
from faster_whisper import WhisperModel

from device_asr import NoSpeechError, capture, transcribe

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ble-ai-bridge"))
from current_bridge import run as run_ai_bridge

AI_UUID = "03000000-0000-0000-0074-6550616c6556"
MAX_TEXT_BYTES = 240


def frames(text: str, sequence: int) -> list[bytes]:
    encoded = text.encode("utf-8")
    if not encoded or len(encoded) > MAX_TEXT_BYTES:
        raise ValueError("transcript must be 1..240 UTF-8 bytes")
    chunks = [bytes((1, 7, sequence, len(encoded[i:i + 16]))) + encoded[i:i + 16]
              for i in range(0, len(encoded), 16)]
    return chunks + [bytes((1, 8, sequence, 2, len(encoded) & 255,
                            len(encoded) >> 8))]


async def run(args: argparse.Namespace) -> None:
    model = WhisperModel("base", device="cpu", compute_type="int8",
                         download_root=args.model_root, local_files_only=True)
    async with BleakClient(args.address, timeout=15) as client:
        print("WATCH_VOICE state=CONNECTED", flush=True)
        port = serial.Serial(port=None, baudrate=1_000_000, timeout=1,
                             write_timeout=3, rtscts=False, dsrdtr=False)
        port.port = args.port
        port.dtr = False
        port.rts = False
        port.open()
        ready = threading.Event()
        try:
            recording = asyncio.create_task(asyncio.to_thread(
                capture, port, watch_button=True, ready_event=ready))
            if not await asyncio.to_thread(ready.wait, 5):
                raise TimeoutError("serial capture did not become ready")
            await client.write_gatt_char(AI_UUID, bytes((1, 9, 0, 0)),
                                         response=True)
            print("WATCH_VOICE state=READY", flush=True)
            pcm = await recording
        except NoSpeechError:
            await client.write_gatt_char(AI_UUID, bytes((1, 10, 0, 1, 1)),
                                         response=True)
            print("WATCH_VOICE result=NO_SPEECH", flush=True)
            return
        except Exception:
            try:
                await client.write_gatt_char(AI_UUID, bytes((1, 10, 0, 1, 2)),
                                             response=True)
            except Exception:
                pass
            raise
        finally:
            port.close()
        try:
            text = await asyncio.to_thread(transcribe, pcm, model)
        except Exception:
            await client.write_gatt_char(AI_UUID, bytes((1, 10, 0, 1, 2)),
                                         response=True)
            raise
        if not text:
            await client.write_gatt_char(AI_UUID, bytes((1, 10, 0, 1, 1)),
                                         response=True)
            print("WATCH_VOICE result=NO_SPEECH", flush=True)
            return
        encoded = text.encode("utf-8")
        if len(encoded) > MAX_TEXT_BYTES:
            await client.write_gatt_char(AI_UUID, bytes((1, 10, 0, 1, 2)),
                                         response=True)
            print("WATCH_VOICE result=TOO_LONG", flush=True)
            return
        for frame in frames(text, secrets.randbelow(256)):
            await client.write_gatt_char(AI_UUID, frame, response=True)
        print(f"WATCH_VOICE result=DELIVERED bytes={len(encoded)}", flush=True)
    print("WATCH_VOICE state=WAITING_FOR_CONFIRMED_SEND", flush=True)
    result = await run_ai_bridge(argparse.Namespace(
        address=args.address, backend_url=args.backend_url,
        request_timeout=args.request_timeout,
        poll_seconds=0.25, once=True,
    ))
    if result != 0:
        raise RuntimeError("AI bridge could not deliver the confirmed message")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="verified board CH340 port")
    parser.add_argument("--address", required=True, help="freshly scanned BLE address")
    parser.add_argument("--model-root", default="test-results/local-asr-model")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--request-timeout", type=float, default=30)
    args = parser.parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
