"""USB development bridge: watch button -> local ASR -> confirmed AI chat."""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
import threading
import time
from pathlib import Path

import serial
from faster_whisper import WhisperModel

from device_asr import NoSpeechError, capture, transcribe

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ble-ai-bridge"))
from current_bridge import KINDS, call_backend

HEADER = re.compile(r"\[voice-serial\] request=PASS id=(\d+) kind=(\d+) bytes=(\d+)")
DATA = re.compile(r"\[voice-serial\] data=(\d+) ([0-9a-f]+)")


def send_command(port: serial.Serial, command: str, expected: str,
                 seconds: float = 5.0) -> str:
    port.write((command + "\r\n").encode("ascii"))
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        line = port.readline().decode("utf-8", errors="replace").strip()
        if expected in line:
            if "=FAIL" in line:
                raise RuntimeError(f"board rejected {command.split()[1]}")
            return line
    raise TimeoutError(f"board did not acknowledge {command.split()[1]}")


def send_transcript(port: serial.Serial, text: str) -> None:
    encoded = text.encode("utf-8")
    if not 0 < len(encoded) <= 240:
        send_command(port, "voice_bridge error 2", "[voice-serial] error=")
        raise ValueError("transcript exceeds watch input limit")
    sequence = 1
    for offset in range(0, len(encoded), 16):
        payload = encoded[offset:offset + 16]
        send_command(port, f"voice_bridge part {sequence} {payload.hex()}",
                     "[voice-serial] part=")
    send_command(port, f"voice_bridge text_done {sequence} {len(encoded)}",
                 "[voice-serial] text=")


def poll_request(port: serial.Serial) -> tuple[int, str, str] | None:
    port.write(b"voice_bridge poll\r\n")
    deadline = time.monotonic() + 5
    header = None
    chunks: dict[int, bytes] = {}
    while time.monotonic() < deadline:
        line = port.readline().decode("utf-8", errors="replace").strip()
        if "[voice-serial] request=NONE" in line:
            return None
        match = HEADER.search(line)
        if match:
            header = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
        match = DATA.search(line)
        if match:
            chunks[int(match.group(1))] = bytes.fromhex(match.group(2))
        if "[voice-serial] request=END" in line:
            if header is None or header[1] >= len(KINDS):
                raise ValueError("invalid AI request header")
            payload = bytearray()
            for offset in sorted(chunks):
                if offset != len(payload):
                    raise ValueError("missing AI request chunk")
                payload.extend(chunks[offset])
            if len(payload) != header[2]:
                raise ValueError("incomplete AI request")
            return header[0], KINDS[header[1]], payload.decode("utf-8")
    raise TimeoutError("AI request poll timed out")


def deliver_reply(port: serial.Serial, request_id: int, reply: bytes,
                  fallback: bool) -> None:
    for offset in range(0, len(reply), 16):
        chunk = reply[offset:offset + 16]
        send_command(port, f"voice_bridge reply {request_id} {chunk.hex()}",
                     "[voice-serial] reply=")
    send_command(port, f"voice_bridge done {request_id} {int(fallback)}",
                 "[voice-serial] done=")


async def run(args: argparse.Namespace) -> None:
    model = WhisperModel("base", device="cpu", compute_type="int8",
                         download_root=args.model_root, local_files_only=True)
    port = serial.Serial(port=None, baudrate=1_000_000, timeout=1,
                         write_timeout=3, rtscts=False, dsrdtr=False)
    port.port = args.port
    port.dtr = False
    port.rts = False
    port.open()
    try:
        while True:
            ready = threading.Event()
            recording = asyncio.create_task(asyncio.to_thread(
                capture, port, watch_button=True, ready_event=ready))
            if not await asyncio.to_thread(ready.wait, 5):
                raise TimeoutError("serial microphone receiver did not start")
            port.write(b"voice_bridge ready\r\n")
            await asyncio.sleep(0.2)
            print("SERIAL_WATCH state=READY tap_voice_button=1", flush=True)
            try:
                pcm = await recording
                text = await asyncio.to_thread(transcribe, pcm, model)
            except NoSpeechError:
                send_command(port, "voice_bridge error 1", "[voice-serial] error=")
                print("SERIAL_WATCH result=NO_SPEECH", flush=True)
                continue
            except Exception as exc:
                try:
                    send_command(port, "voice_bridge error 2", "[voice-serial] error=")
                except Exception:
                    raise
                print(f"SERIAL_WATCH result=CAPTURE_ERROR type={type(exc).__name__}",
                      flush=True)
                continue
            if not text:
                send_command(port, "voice_bridge error 1", "[voice-serial] error=")
                print("SERIAL_WATCH result=NO_SPEECH", flush=True)
                continue
            send_transcript(port, text)
            print(f"SERIAL_WATCH result=TRANSCRIPT_READY chars={len(text)}", flush=True)
            deadline = time.monotonic() + 120
            request = None
            while time.monotonic() < deadline and request is None:
                request = poll_request(port)
                if request is None:
                    await asyncio.sleep(0.5)
            if request is None:
                print("SERIAL_WATCH result=SEND_TIMEOUT", flush=True)
                continue
            request_id, kind, message = request
            print(f"SERIAL_WATCH state=AI_REQUEST id={request_id} kind={kind}", flush=True)
            try:
                reply, fallback = await asyncio.to_thread(
                    call_backend, args.backend_url,
                    os.getenv("VELAPET_DEVICE_TOKEN", "").strip(),
                    kind, message, args.request_timeout)
                deliver_reply(port, request_id, reply, fallback)
                print(f"SERIAL_WATCH result=AI_DELIVERED id={request_id} "
                      f"source={'local_fallback' if fallback else 'cloud'}", flush=True)
            except Exception as exc:
                send_command(port, f"voice_bridge fail {request_id}",
                             "[voice-serial] fail=")
                print(f"SERIAL_WATCH result=AI_ERROR type={type(exc).__name__}",
                      flush=True)
            if args.once:
                return
    finally:
        try:
            port.write(b"voice_bridge off\r\n")
        except Exception:
            pass
        port.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--model-root", default="test-results/local-asr-model")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--request-timeout", type=float, default=30)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print("SERIAL_WATCH state=STOPPED", flush=True)


if __name__ == "__main__":
    main()
