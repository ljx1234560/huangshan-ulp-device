"""Capture one bounded utterance from the board and transcribe it offline."""

from __future__ import annotations

import argparse
import re
import sys
import threading
import time
import wave
from pathlib import Path

import numpy as np
import serial
from faster_whisper import WhisperModel


RATE = 16_000
MAX_BYTES = RATE * 2 * 8
DATA_RE = re.compile(r"\[asr-data\] (\d+) ([0-9a-f]+)")
STREAM_RE = re.compile(r"\[asr\] state=STREAMING rate=(\d+)")
BEGIN_RE = re.compile(r"\[asr\] state=DUMPING bytes=(\d+) rate=(\d+) fnv=([0-9a-f]{8})")
END_RE = re.compile(r"\[asr\] result=PASS bytes=(\d+) fnv=([0-9a-f]{8})")


class NoSpeechError(RuntimeError):
    """The watch reached its bounded wait without detecting an utterance."""


def fnv32(data: bytes) -> int:
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value


def receive_line(port: serial.Serial, deadline: float) -> str:
    while time.monotonic() < deadline:
        raw = port.readline()
        if raw:
            return raw.decode("utf-8", errors="replace").strip()
    raise TimeoutError("board serial response timed out")


def capture(port: serial.Serial, *, auto_go: bool = False,
            watch_button: bool = False,
            reset_input: bool = True,
            recording: threading.Event | None = None,
            ready_event: threading.Event | None = None) -> bytes:
    if reset_input:
        port.reset_input_buffer()
    if watch_button:
        if ready_event is not None:
            ready_event.set()
        print("LOCAL_ASR state=READY tap_watch_voice_button=1", flush=True)
        while True:
            try:
                line = receive_line(port, time.monotonic() + 120)
            except TimeoutError:
                # The user may leave the watch on the chat page indefinitely.
                # Keep the receiver armed until a button press or process stop.
                continue
            if "[asr] result=FAIL" in line:
                raise RuntimeError(line)
            if "[asr] state=CAPTURING" in line:
                if recording is not None:
                    recording.set()
                break
    else:
        port.write(b"asr_capture arm\r\n")
        deadline = time.monotonic() + 30
        while True:
            line = receive_line(port, deadline)
            if "[asr] result=FAIL" in line:
                raise RuntimeError(line)
            if "[asr] state=READY" in line:
                print("LOCAL_ASR state=READY board_microphone=open", flush=True)
                break
        if not auto_go:
            input("Press Enter to start speaking; recording ends after a pause: ")
        port.write(b"asr_capture go\r\n")

    chunks: dict[int, bytes] = {}
    expected_length: int | None = None
    expected_hash: int | None = None
    streaming = False
    deadline = time.monotonic() + 45
    while True:
        line = receive_line(port, deadline)
        if "[asr] result=NO_SPEECH" in line:
            raise NoSpeechError("watch detected no speech")
        if "[asr] result=FAIL" in line or "[asr] result=CANCELLED" in line:
            raise RuntimeError(line)
        if "[asr] state=CAPTURING" in line:
            print("LOCAL_ASR state=CAPTURING automatic_endpoint=1 max_seconds=8", flush=True)
        stream = STREAM_RE.search(line)
        if stream:
            if int(stream.group(1)) != RATE:
                raise ValueError("unexpected board audio rate")
            streaming = True
        begin = BEGIN_RE.search(line)
        if begin:
            expected_length = int(begin.group(1))
            if int(begin.group(2)) != RATE or not 0 < expected_length <= MAX_BYTES:
                raise ValueError("unexpected board audio format or size")
            expected_hash = int(begin.group(3), 16)
            print(f"LOCAL_ASR state=RECEIVING bytes={expected_length}", flush=True)
        data = DATA_RE.search(line)
        if data:
            offset = int(data.group(1))
            chunk = bytes.fromhex(data.group(2))
            if offset < 0 or offset >= MAX_BYTES or len(chunk) > 64:
                raise ValueError("invalid audio chunk")
            chunks[offset] = chunk
        end = END_RE.search(line)
        if end:
            if streaming:
                expected_length = int(end.group(1))
                expected_hash = int(end.group(2), 16)
                if not 0 < expected_length <= MAX_BYTES:
                    raise ValueError("unexpected streamed audio size")
            if expected_length != int(end.group(1)) or expected_hash != int(end.group(2), 16):
                raise ValueError("audio header/trailer mismatch")
            break

    pcm = bytearray()
    for offset in sorted(chunks):
        if offset != len(pcm):
            raise ValueError(f"missing audio chunk at byte {len(pcm)}")
        pcm.extend(chunks[offset])
    received_hash = fnv32(pcm)
    if len(pcm) != expected_length or received_hash != expected_hash:
        raise ValueError(
            f"audio length or checksum mismatch: chunks={len(chunks)} "
            f"received={len(pcm)} expected={expected_length} "
            f"hash={received_hash:08x} expected_hash={expected_hash:08x}"
        )
    print(f"LOCAL_ASR state=RECEIVED bytes={len(pcm)} checksum=PASS", flush=True)
    return bytes(pcm)


def transcribe(pcm: bytes, model: WhisperModel) -> str:
    raw_samples = np.frombuffer(pcm, dtype="<i2").astype(np.int32)
    # The first 100 ms can contain a codec startup impulse. Quiet captures on
    # this board have a mean absolute level below 50 after that first block.
    levels = [
        float(np.abs(raw_samples[offset : offset + 1600]).mean())
        for offset in range(1600, len(raw_samples), 1600)
        if len(raw_samples[offset : offset + 1600]) == 1600
    ]
    if sum(level > 70 for level in levels) < 2:
        return ""
    samples = np.clip(raw_samples.astype(np.float32) * (16.0 / 32768.0), -1.0, 1.0)
    samples[:1600] = 0.0
    segments, _ = model.transcribe(
        samples,
        language="zh",
        task="transcribe",
        beam_size=5,
        vad_filter=False,
        condition_on_previous_text=False,
    )
    return "".join(segment.text for segment in segments).strip()


def save_wav(path: Path, pcm: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(pcm)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="verified board CH340 port, such as COMx")
    parser.add_argument("--model-root", default="test-results/local-asr-model")
    parser.add_argument("--wav", type=Path, help="transcribe an existing 16 kHz mono PCM WAV")
    parser.add_argument("--save-wav", type=Path, help="optional local WAV evidence path")
    parser.add_argument("--auto-go", action="store_true", help="capture without Enter prompt")
    args = parser.parse_args()
    if not args.wav and not args.port:
        parser.error("--port or --wav is required")

    print("LOCAL_ASR state=LOADING model=base device=cpu offline=1", flush=True)
    model = WhisperModel(
        "base", device="cpu", compute_type="int8",
        download_root=args.model_root, local_files_only=True,
    )
    if args.wav:
        with wave.open(str(args.wav), "rb") as source:
            if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, RATE):
                raise ValueError("WAV must be 16 kHz mono 16-bit PCM")
            pcm = source.readframes(source.getnframes())
    else:
        port = serial.Serial(port=None, baudrate=1_000_000, timeout=1,
                             write_timeout=3, rtscts=False, dsrdtr=False)
        port.port = args.port
        port.dtr = False
        port.rts = False
        try:
            port.open()
            pcm = capture(port, auto_go=args.auto_go)
        finally:
            port.close()
    if args.save_wav:
        save_wav(args.save_wav, pcm)
    text = transcribe(pcm, model)
    print(f"LOCAL_ASR result={'PASS' if text else 'NO_SPEECH'} text={text}", flush=True)
    return 0 if text else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"LOCAL_ASR result=FAIL reason={exc}", file=sys.stderr, flush=True)
        sys.exit(1)
