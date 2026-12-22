"""Validate the v0.1.0 voice kit and prepare its single greeting for HIL."""
import hashlib
import io
import json
from pathlib import Path
import sys
import wave
import zipfile


def prepare(archive):
    expected = "900ec355adbf05bbd2380783d1383b7375575f027363d4cbbeb0fe146f0e22de"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError("Expected VelaPet-pet-voice-acceptance.zip v0.1.0")
    with zipfile.ZipFile(archive) as kit:
        for clip in json.loads(kit.read("manifest.json"))["clips"]:
            raw = kit.read(clip["pcm"])
            with wave.open(io.BytesIO(kit.read(clip["wav"]))) as wav:
                if (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) != (16000, 2, 1):
                    raise ValueError(clip["wav"])
                if (len(raw) != clip["bytes"] or hashlib.sha256(raw).hexdigest() != clip["sha256"]
                        or wav.readframes(wav.getnframes()) != raw):
                    raise ValueError(clip["pcm"])
            print(clip["event"], len(raw), "PASS")
        pcm = kit.read("pcm/greeting.pcm")
    out = Path(__file__).resolve().parents[2] / "assets/generated/greeting.inc"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(",".join(map(str, pcm[i:i+24])) + ",\n"
                           for i in range(0, len(pcm), 24)), encoding="ascii")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
