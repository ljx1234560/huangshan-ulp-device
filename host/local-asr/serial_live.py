"""Keep bounded watch-microphone captures and local transcription running over USB."""

from __future__ import annotations

import argparse
import time

import serial
from faster_whisper import WhisperModel

from device_asr import NoSpeechError, capture, transcribe


def run(port_name: str, model_root: str) -> None:
    model = WhisperModel("base", device="cpu", compute_type="int8",
                         download_root=model_root, local_files_only=True)
    port = serial.Serial(port=None, baudrate=1_000_000, timeout=1,
                         write_timeout=3, rtscts=False, dsrdtr=False)
    port.port = port_name
    port.dtr = False
    port.rts = False
    count = 0
    try:
        port.open()
        print("SERIAL_ASR state=LISTENING speak_during_capture_windows=1", flush=True)
        while True:
            try:
                pcm = capture(port, auto_go=True)
                text = transcribe(pcm, model)
            except NoSpeechError:
                text = ""
            count += 1
            if text:
                print(f"SERIAL_ASR result=TEXT capture={count} text={text}", flush=True)
            else:
                print(f"SERIAL_ASR result=NO_SPEECH capture={count}", flush=True)
            time.sleep(0.2)
    finally:
        port.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="verified board CH340 port")
    parser.add_argument("--model-root", default="test-results/local-asr-model")
    args = parser.parse_args()
    try:
        run(args.port, args.model_root)
    except KeyboardInterrupt:
        print("SERIAL_ASR state=STOPPED", flush=True)


if __name__ == "__main__":
    main()
