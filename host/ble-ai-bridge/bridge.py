"""Relay VelaPet BLE chat requests to the local AI backend.

The board has no IP route yet.  This development bridge keeps provider keys on
the PC, polls the board's GATT mailbox, calls the loopback VelaPet backend, and
returns an ASCII reply in ATT-sized chunks.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from bleak import BleakClient


CHAT_CHARACTERISTIC_UUID = "02000000-0000-0000-0074-6550616c6556"
PROTOCOL_VERSION = 1
MESSAGE_REQUEST = 1
MESSAGE_RESPONSE_CHUNK = 2
MESSAGE_RESPONSE_DONE = 3
MESSAGE_ERROR = 4
FRAME_SIZE = 20
PAYLOAD_SIZE = FRAME_SIZE - 4
MAX_REPLY_BYTES = 156

PROMPT_CUES = (
    "a tiny adventure",
    "a cheerful walking companion",
    "a playful stretch break",
    "a proud little victory",
    "a calm moment to recharge",
    "a curious discovery nearby",
)


def parse_frame(data: bytes) -> tuple[int, int, bytes] | None:
    if len(data) < 4 or data[0] != PROTOCOL_VERSION:
        return None
    payload_length = data[3]
    if payload_length > PAYLOAD_SIZE or 4 + payload_length > len(data):
        return None
    return data[1], data[2], data[4 : 4 + payload_length]


def make_frame(message_type: int, sequence: int, payload: bytes = b"") -> bytes:
    if len(payload) > PAYLOAD_SIZE:
        raise ValueError("BLE chat payload exceeds one ATT frame")
    return bytes((PROTOCOL_VERSION, message_type, sequence, len(payload))) + payload


def display_text(text: str) -> bytes:
    punctuation = str.maketrans(
        {
            "\u2018": "'",
            "\u2019": "'",
            "\u201c": '"',
            "\u201d": '"',
            "\u2013": " - ",
            "\u2014": " - ",
            "\u2026": "...",
        }
    )
    normalized = unicodedata.normalize("NFKD", (text or "").translate(punctuation))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    compact = " ".join(ascii_text.split()).strip()
    if not compact:
        compact = "NOVA is here and ready for a new adventure!"
    return compact.encode("ascii")[:MAX_REPLY_BYTES]


def request_ai_reply(backend_url: str, token: str, timeout: float) -> tuple[bytes, str]:
    cue = random.choice(PROMPT_CUES)
    nonce = f"{time.time_ns():x}"[-8:]
    body = {
        "device_id": "huangshan-watch-dev",
        "prompt_type": "custom",
        "message": (
            "Write one fresh, friendly English sentence from NOVA for the watch. "
            f"Use the theme '{cue}'. Variation id: {nonce}."
        ),
        "locale": "en-US",
        "max_chars": 80,
        "context": {
            "pet_name": "NOVA",
            "level": 1,
            "exp": 35,
            "exp_to_next": 100,
            "title": "egg_baby",
            "current_skin": "default",
            "unlocked_skins": ["default"],
            "total_steps": 1280,
            "consecutive_days": 0,
            "tasks": [],
        },
    }
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-VelaPet-Token"] = token
    request = Request(
        backend_url.rstrip("/") + "/api/v1/chat",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"backend returned HTTP {exc.code}") from exc
    except URLError as exc:
        raise RuntimeError(f"backend is unavailable: {exc.reason}") from exc
    reply = payload.get("reply")
    source = payload.get("source", "unknown")
    if not isinstance(reply, str) or not reply.strip():
        raise RuntimeError("backend returned an empty reply")
    return display_text(reply), str(source)


async def send_reply(client: BleakClient, sequence: int, reply: bytes) -> None:
    for offset in range(0, len(reply), PAYLOAD_SIZE):
        chunk = reply[offset : offset + PAYLOAD_SIZE]
        await client.write_gatt_char(
            CHAT_CHARACTERISTIC_UUID,
            make_frame(MESSAGE_RESPONSE_CHUNK, sequence, chunk),
            response=True,
        )
    await client.write_gatt_char(
        CHAT_CHARACTERISTIC_UUID,
        make_frame(MESSAGE_RESPONSE_DONE, sequence),
        response=True,
    )


async def send_error(client: BleakClient, sequence: int) -> None:
    await client.write_gatt_char(
        CHAT_CHARACTERISTIC_UUID,
        make_frame(MESSAGE_ERROR, sequence, b"AI bridge error"),
        response=True,
    )


async def relay_once(
    client: BleakClient,
    backend_url: str,
    token: str,
    timeout: float,
    poll_seconds: float,
    last_sequence: int | None,
) -> tuple[int | None, bool]:
    raw = bytes(await client.read_gatt_char(CHAT_CHARACTERISTIC_UUID))
    frame = parse_frame(raw)
    if frame is None:
        return last_sequence, False
    message_type, sequence, _ = frame
    if message_type != MESSAGE_REQUEST or sequence == last_sequence:
        return last_sequence, False

    print(f"BLE_AI_BRIDGE state=REQUEST sequence={sequence}", flush=True)
    try:
        reply, source = await asyncio.to_thread(
            request_ai_reply, backend_url, token, timeout
        )
        print(
            f"BLE_AI_BRIDGE state=AI_REPLY sequence={sequence} "
            f"source={source} bytes={len(reply)} text={reply.decode('ascii')}",
            flush=True,
        )
        await send_reply(client, sequence, reply)
        print(f"BLE_AI_BRIDGE state=DELIVERED sequence={sequence}", flush=True)
    except Exception as exc:
        print(
            f"BLE_AI_BRIDGE state=ERROR sequence={sequence} "
            f"message={type(exc).__name__}: {exc}",
            flush=True,
        )
        try:
            await send_error(client, sequence)
        except Exception:
            pass
    await asyncio.sleep(poll_seconds)
    return sequence, True


async def run(args: argparse.Namespace) -> int:
    token = os.getenv("VELAPET_DEVICE_TOKEN", "").strip()
    while True:
        try:
            print(
                f"BLE_AI_BRIDGE state=CONNECTING address={args.address} "
                f"backend={args.backend_url}",
                flush=True,
            )
            async with BleakClient(args.address, timeout=args.connect_timeout) as client:
                print(
                    f"BLE_AI_BRIDGE state=CONNECTED address={args.address}", flush=True
                )
                last_sequence: int | None = None
                while True:
                    last_sequence, handled = await relay_once(
                        client,
                        args.backend_url,
                        token,
                        args.request_timeout,
                        args.poll_seconds,
                        last_sequence,
                    )
                    if handled and args.once:
                        return 0
                    await asyncio.sleep(args.poll_seconds)
        except Exception as exc:
            print(
                f"BLE_AI_BRIDGE state=RETRY error={type(exc).__name__} "
                f"delay_s={args.retry_seconds:g}",
                flush=True,
            )
            await asyncio.sleep(args.retry_seconds)


def self_test() -> int:
    payload = b"hello"
    frame = make_frame(MESSAGE_RESPONSE_CHUNK, 7, payload)
    assert parse_frame(frame) == (MESSAGE_RESPONSE_CHUNK, 7, payload)
    assert display_text("NOVA says: caf\u00e9 \u2728").startswith(b"NOVA says: cafe")
    assert display_text("buddy\u2014let\u2019s go") == b"buddy - let's go"
    assert len(display_text("x" * 300)) == MAX_REPLY_BYTES
    print("BLE_AI_BRIDGE_SELF_TEST result=PASS", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", help="VelaPet BLE address")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000")
    parser.add_argument("--poll-seconds", type=float, default=0.35)
    parser.add_argument("--connect-timeout", type=float, default=20.0)
    parser.add_argument("--request-timeout", type=float, default=35.0)
    parser.add_argument("--retry-seconds", type=float, default=3.0)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--legacy-mailbox", action="store_true",
                        help="explicitly target historical 20-byte chat firmware")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.legacy_mailbox:
        parser.error("current firmware has no legacy chat mailbox; use --legacy-mailbox only with the historical image")
    if not args.address:
        parser.error("--address is required unless --self-test is used")
    if args.retry_seconds <= 0:
        parser.error("--retry-seconds must be positive")
    try:
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        print("BLE_AI_BRIDGE state=STOPPED", flush=True)
        return 130
    except Exception as exc:
        print(
            f"BLE_AI_BRIDGE state=FAILED error={type(exc).__name__} "
            f"message={exc}",
            file=sys.stderr,
            flush=True,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
