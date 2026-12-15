"""Serial PCM integrity and BLE transcript boundary checks."""

from __future__ import annotations

import io
import argparse
import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from device_asr import NoSpeechError, capture, fnv32
import watch_voice
from watch_voice import frames
from serial_watch import deliver_reply, poll_request, send_transcript


class FakeSerial:
    def __init__(self, lines: list[bytes]) -> None:
        self.lines = iter(lines)
        self.written = io.BytesIO()

    def reset_input_buffer(self) -> None:
        pass

    def readline(self) -> bytes:
        return next(self.lines)

    def write(self, data: bytes) -> int:
        return self.written.write(data)


def sample_lines(pcm: bytes) -> list[bytes]:
    checksum = fnv32(pcm)
    lines = [b"[asr] state=CAPTURING max_seconds=8 silence_ms=1200\n",
             f"[asr] state=DUMPING bytes={len(pcm)} rate=16000 fnv={checksum:08x}\n".encode()]
    lines.extend(f"[asr-data] {offset} {pcm[offset:offset + 32].hex()}\n".encode()
                 for offset in range(0, len(pcm), 32))
    lines.append(f"[asr] result=PASS bytes={len(pcm)} fnv={checksum:08x}\n".encode())
    return lines


def streamed_lines(pcm: bytes) -> list[bytes]:
    checksum = fnv32(pcm)
    lines = [b"[asr] state=CAPTURING max_seconds=8 silence_ms=1200\n",
             b"[asr] state=STREAMING rate=16000\n"]
    lines.extend(f"[asr-data] {offset} {pcm[offset:offset + 64].hex()}\n".encode()
                 for offset in range(0, len(pcm), 64))
    lines.append(f"[asr] result=PASS bytes={len(pcm)} fnv={checksum:08x}\n".encode())
    return lines


class VoiceProtocolTests(unittest.TestCase):
    def test_serial_watch_text_request_and_reply(self) -> None:
        text = "什么意思"
        chunks = [text.encode()[i:i + 16] for i in range(0, len(text.encode()), 16)]
        acknowledgements = [b"[voice-serial] part=PASS\n" for _ in chunks]
        acknowledgements.append(b"[voice-serial] text=PASS\n")
        port = FakeSerial(acknowledgements)
        send_transcript(port, text)
        self.assertIn(b"voice_bridge text_done 1 12\r\n", port.written.getvalue())

        port = FakeSerial([
            b"[voice-serial] request=PASS id=7 kind=4 bytes=12\n",
            b"[voice-serial] data=0 e4bb80e4b988e6848fe6809d\n",
            b"[voice-serial] request=END\n",
        ])
        self.assertEqual(poll_request(port), (7, "custom", text))

        port = FakeSerial([b"[voice-serial] reply=PASS\n",
                           b"[voice-serial] done=PASS\n"])
        deliver_reply(port, 7, "你好".encode(), False)
        self.assertIn(b"voice_bridge done 7 0\r\n", port.written.getvalue())

    def test_host_arms_before_transcript_and_ai_handoff(self) -> None:
        writes: list[bytes] = []
        ai_calls: list[str] = []

        class FakeClient:
            def __init__(self, address: str, timeout: int) -> None:
                self.address = address

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def write_gatt_char(self, uuid, frame, response):
                writes.append(bytes(frame))

        class FakePort:
            def __init__(self, **kwargs) -> None:
                pass

            def open(self) -> None:
                pass

            def close(self) -> None:
                pass

        def fake_capture(port, *, watch_button, ready_event):
            ready_event.set()
            return b"pcm"

        async def fake_ai_bridge(args):
            ai_calls.append(args.address)
            return 0

        args = argparse.Namespace(address="test-device", port="COMx",
                                  model_root="unused", backend_url="http://127.0.0.1:8000",
                                  request_timeout=30)
        with patch.object(watch_voice, "BleakClient", FakeClient), \
             patch.object(watch_voice.serial, "Serial", FakePort), \
             patch.object(watch_voice, "WhisperModel", lambda *a, **k: object()), \
             patch.object(watch_voice, "capture", fake_capture), \
             patch.object(watch_voice, "transcribe", lambda *a: "你好"), \
             patch.object(watch_voice, "run_ai_bridge", fake_ai_bridge):
            asyncio.run(watch_voice.run(args))
        self.assertEqual(writes[0], bytes((1, 9, 0, 0)))
        self.assertEqual(writes[-1][1], 8)
        self.assertEqual(ai_calls, ["test-device"])

    def test_full_pcm_reassembly(self) -> None:
        pcm = bytes(range(256)) * 375  # three seconds at 16 kHz/16-bit
        self.assertEqual(capture(FakeSerial(sample_lines(pcm)), watch_button=True), pcm)

    def test_long_pcm_reassembly(self) -> None:
        pcm = bytes(range(256)) * 750  # six seconds, beyond the old limit
        self.assertEqual(capture(FakeSerial(streamed_lines(pcm)), watch_button=True), pcm)

    def test_no_speech_result_is_reported(self) -> None:
        port = FakeSerial([
            b"[asr] state=CAPTURING max_seconds=8 silence_ms=1200\n",
            b"[asr] result=NO_SPEECH bytes=160000\n",
        ])
        with self.assertRaises(NoSpeechError):
            capture(port, watch_button=True)

    def test_missing_serial_chunk_is_rejected(self) -> None:
        pcm = bytes(range(64))
        lines = sample_lines(pcm)
        del lines[2]
        with self.assertRaises(ValueError):
            capture(FakeSerial(lines), watch_button=True)

    def test_ble_text_boundary_and_utf8(self) -> None:
        text = "你好" * 40  # 240 UTF-8 bytes, exactly the upper bound
        packets = frames(text, 17)
        self.assertTrue(all(len(packet) <= 20 for packet in packets))
        self.assertEqual(b"".join(packet[4:] for packet in packets[:-1]).decode(), text)
        self.assertEqual(packets[-1], bytes((1, 8, 17, 2, 240, 0)))
        with self.assertRaises(ValueError):
            frames(text + "好", 17)


if __name__ == "__main__":
    unittest.main()
