"""Development relay for the current RT-Thread watch chat characteristic."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from urllib.request import Request, urlopen

from bleak import BleakClient


AI_UUID = "03000000-0000-0000-0074-6550616c6556"
KINDS = ("greeting", "cheer", "task", "level", "custom")
FRAME_BYTES = 20
PAYLOAD_BYTES = 16
MAX_REPLY_BYTES = 383


def make_frame(kind: int, sequence: int, payload: bytes = b"") -> bytes:
    if len(payload) > PAYLOAD_BYTES:
        raise ValueError("payload too long")
    return bytes((1, kind, sequence, len(payload))) + payload


def parse_frame(data: bytes) -> tuple[int, int, bytes] | None:
    if len(data) != FRAME_BYTES or data[0] != 1 or data[3] > PAYLOAD_BYTES:
        return None
    return data[1], data[2], data[4 : 4 + data[3]]


async def read_request(client: BleakClient, sequence: int, payload: bytes) -> tuple[str, str]:
    if len(payload) != 3 or payload[0] >= len(KINDS):
        raise ValueError("invalid request header")
    length = payload[1] | (payload[2] << 8)
    if length > 720 or (payload[0] != 4 and length):
        raise ValueError("invalid request length")
    text = bytearray()
    for index in range((length + PAYLOAD_BYTES - 1) // PAYLOAD_BYTES):
        await client.write_gatt_char(AI_UUID, make_frame(5, sequence, bytes((index,))), response=True)
        frame = parse_frame(bytes(await client.read_gatt_char(AI_UUID)))
        if frame is None or frame[0] != 6 or frame[1] != sequence:
            raise ValueError("invalid text chunk")
        text.extend(frame[2])
    if len(text) != length:
        raise ValueError("incomplete request text")
    return KINDS[payload[0]], text.decode("utf-8", errors="strict")


def call_backend(base_url: str, token: str, kind: str, message: str,
                 timeout: float, *, on_source=None) -> tuple[bytes, bool]:
    body = {
        "device_id": "huangshan-watch-dev",
        "prompt_type": kind,
        "message": message,
        "locale": "zh-CN",
        "max_chars": 50,
        "context": {"pet_name": "NOVA"},
    }
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-VelaPet-Token"] = token
    request = Request(base_url.rstrip("/") + "/api/v1/chat",
                      data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                      headers=headers, method="POST")
    with urlopen(request, timeout=timeout) as response:
        result = json.load(response)
    reply = result.get("reply", "")
    if not isinstance(reply, str) or not reply:
        raise ValueError("empty backend reply")
    encoded = reply.encode("utf-8")
    if len(encoded) > MAX_REPLY_BYTES:
        raise ValueError("backend reply exceeds watch buffer")
    source = result.get("source")
    if source not in ("deepseek", "mimo", "local_fallback"):
        raise ValueError("unknown backend source")
    if on_source:
        on_source(source)
    return encoded, source == "local_fallback"


async def deliver(client: BleakClient, sequence: int, reply: bytes,
                  fallback: bool) -> None:
    for offset in range(0, len(reply), PAYLOAD_BYTES):
        await client.write_gatt_char(
            AI_UUID, make_frame(2, sequence, reply[offset:offset + PAYLOAD_BYTES]),
            response=True)
    await client.write_gatt_char(
        AI_UUID, make_frame(3, sequence, bytes((int(fallback),))), response=True)


async def run(args: argparse.Namespace) -> int:
    token = os.getenv("VELAPET_DEVICE_TOKEN", "").strip()
    last_sequence: int | None = None
    handled = 0
    while True:
        try:
            print("BLE_AI_CURRENT state=CONNECTING", flush=True)
            async with BleakClient(args.address, timeout=15) as client:
                print("BLE_AI_CURRENT state=CONNECTED", flush=True)
                last_sequence = None
                while client.is_connected:
                    frame = parse_frame(bytes(await client.read_gatt_char(AI_UUID)))
                    if frame and frame[0] == 1 and frame[1] != last_sequence:
                        sequence = frame[1]
                        last_sequence = sequence
                        print(f"BLE_AI_CURRENT state=REQUEST sequence={sequence}", flush=True)
                        delivered = False
                        try:
                            kind, message = await read_request(client, sequence, frame[2])
                            if kind == "custom" and not message:
                                raise ValueError("custom message is empty")
                            if args.fixed_reply:
                                reply, fallback = b"BLE OK", True
                                source = "fixed_test"
                            else:
                                reply, fallback = await asyncio.to_thread(
                                    call_backend, args.backend_url, token, kind,
                                    message, args.request_timeout)
                                source = "local_fallback" if fallback else "cloud"
                            await deliver(client, sequence, reply, fallback)
                            print(f"BLE_AI_CURRENT state=DELIVERED sequence={sequence} "
                                  f"source={source} "
                                  f"bytes={len(reply)}", flush=True)
                            delivered = True
                        except Exception as exc:
                            print(f"BLE_AI_CURRENT state=ERROR type={type(exc).__name__}",
                                  flush=True)
                            await client.write_gatt_char(
                                AI_UUID, make_frame(4, sequence), response=True)
                        handled += 1
                        if args.once and handled:
                            return 0 if delivered else 1
                    await asyncio.sleep(args.poll_seconds)
        except Exception as exc:
            print(f"BLE_AI_CURRENT state=RETRY type={type(exc).__name__}", flush=True)
            await asyncio.sleep(3)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--request-timeout", type=float, default=30)
    parser.add_argument("--poll-seconds", type=float, default=0.25)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--fixed-reply", action="store_true",
                        help="Return BLE OK as a local test reply without HTTP")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        frame = make_frame(2, 7, b"hello")
        assert parse_frame(frame.ljust(FRAME_BYTES, b"\0")) == (2, 7, b"hello")
        assert parse_frame(b"\0" * FRAME_BYTES) is None
        print("BLE_AI_CURRENT_SELF_TEST result=PASS")
        return 0
    if not args.address or args.request_timeout <= 0 or args.poll_seconds <= 0:
        parser.error("address and positive timeouts are required")
    try:
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
