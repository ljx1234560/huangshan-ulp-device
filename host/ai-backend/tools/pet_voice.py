"""Render VelaPet chat replies with the local Kokoro Chinese voice bank."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from io import BytesIO
from math import gcd
import os
from pathlib import Path
import wave


@dataclass(frozen=True)
class PetVoice:
    speaker_id: int
    speed: float


PET_VOICES = {
    "nova-cat": PetVoice(speaker_id=8, speed=0.95),
    "biscuit-dog": PetVoice(speaker_id=59, speed=1.10),
    "mint-rabbit": PetVoice(speaker_id=14, speed=0.90),
}
MAX_REPLY_CHARS = 500
WATCH_SAMPLE_RATE = 16000
DEFAULT_MODEL_DIR = (
    Path(__file__).resolve().parents[3] / "test-results" / "pet-voice-lab" /
    "kokoro-int8-multi-lang-v1_1"
)


class PetSpeech:
    def __init__(self, model_dir: Path | None = None):
        model_dir = model_dir or Path(os.environ.get("VELAPET_TTS_MODEL_DIR") or DEFAULT_MODEL_DIR)
        model = model_dir / "model.int8.onnx"
        if not model.is_file():
            raise FileNotFoundError("请先按 docs/pet-voice.md 安装本地语音模型。")

        try:
            import sherpa_onnx
        except ImportError as exc:
            raise RuntimeError("请先按 docs/pet-voice.md 安装 Sherpa-ONNX 语音依赖。") from exc

        voices = model_dir / "voices.bin"
        tokens = model_dir / "tokens.txt"
        lexicons = [model_dir / "lexicon-us-en.txt", model_dir / "lexicon-zh.txt"]
        rules = [model_dir / f"{name}-zh.fst" for name in ("date", "phone", "number")]
        if not all(path.is_file() for path in (voices, tokens, *lexicons, *rules)):
            raise FileNotFoundError("本地语音模型资源不完整，请重新解包。")

        kokoro = sherpa_onnx.OfflineTtsKokoroModelConfig(
            model=str(model), voices=str(voices), tokens=str(tokens),
            lexicon=",".join(str(path) for path in lexicons),
        )
        config = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(kokoro=kokoro, num_threads=2, provider="cpu"),
            rule_fsts=",".join(str(path) for path in rules),
            max_num_sentences=1,
        )
        if not config.validate():
            raise ValueError("本地语音模型配置无效。")
        self.engine = sherpa_onnx.OfflineTts(config)
        if self.engine.num_speakers <= max(voice.speaker_id for voice in PET_VOICES.values()):
            raise ValueError("当前模型缺少表宠音色，请使用文档指定版本。")

    def render(self, pet_id: str, reply: str, *, raw_pcm: bool = False) -> bytes:
        voice = PET_VOICES.get(pet_id)
        if voice is None:
            raise ValueError("未知的表宠音色。")
        text = " ".join(reply.split())
        if not 1 <= len(text) <= MAX_REPLY_CHARS:
            raise ValueError(f"可朗读的回复长度为 1 至 {MAX_REPLY_CHARS} 字符。")

        audio = self.engine.generate(text, sid=voice.speaker_id, speed=voice.speed)
        return encode_audio(audio.samples, audio.sample_rate, raw_pcm=raw_pcm)


def encode_audio(samples, sample_rate: int, *, raw_pcm: bool) -> bytes:
    import numpy as np

    samples = np.asarray(samples, dtype=np.float32)
    if samples.size == 0 or not np.isfinite(samples).all() or not samples.any():
        raise RuntimeError("语音模型未生成有效音频。")
    if raw_pcm and sample_rate != WATCH_SAMPLE_RATE:
        from scipy.signal import resample_poly

        divisor = gcd(sample_rate, WATCH_SAMPLE_RATE)
        samples = resample_poly(samples, WATCH_SAMPLE_RATE // divisor, sample_rate // divisor)
    peak = float(np.abs(samples).max())
    if peak > 0.92:
        samples = samples * (0.92 / peak)
    pcm = (samples * 32767).astype("<i2").tobytes()
    if raw_pcm:
        return pcm

    output = BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    return output.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--pet", choices=PET_VOICES, required=True)
    parser.add_argument("--text", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--format", choices=("wav", "pcm"), default="wav",
                        help="wav: desktop playback; pcm: 16 kHz mono S16LE without a header")
    args = parser.parse_args()
    try:
        audio = PetSpeech(args.model_dir).render(args.pet, args.text, raw_pcm=args.format == "pcm")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as destination:
            destination.write(audio)
    except ImportError:
        parser.exit(1, "请先按 docs/pet-voice.md 安装语音依赖。\n")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
