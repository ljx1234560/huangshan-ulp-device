#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语音资产生产线：预设台词 -> edge-tts 合成 -> miniaudio 解码/重采样 -> WAV 存档
-> RGB565 同风格的 C 数组产物（src/ui/assets/ui_voice_data.c/h）。

- 音频规格：16kHz / 单声道 / s16 小端 PCM（SiFli audio_server 客户端直喂
  codec，零文件系统、零解码器依赖；audio_test_api.c 官方范例同路径）。
- 峰值归一化到 24000（约 -2.6dBFS）+ 首尾 30ms 淡入淡出（防爆音）。
- 台词逐字校验中文字体子集覆盖（GB2312 一级字，scripts/gen-cn-font.sh 同
  字符集）：越界字直接 FAIL，防真机显示 '?'。
- 全部数据真实调用微软 Edge 在线 TTS 生成（zh-CN-XiaoxiaoNeural）。

用法：python scripts/gen-voice.py [--force]
  --force 跳过 wav 缓存（默认按台词哈希缓存，改词才重新合成）。
"""

import asyncio
import hashlib
import os
import struct
import sys
import wave
from pathlib import Path

import edge_tts
import miniaudio

REPO = Path(__file__).resolve().parent.parent
VOICE_DIR = REPO / "assets" / "voices"
OUT_C = REPO / "src" / "ui" / "assets" / "ui_voice_data.c"
OUT_H = REPO / "src" / "ui" / "assets" / "ui_voice_data.h"

VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "+8%"
SAMPLE_RATE = 16000
PEAK_TARGET = 24000
FADE_MS = 30

# ---------------------------------------------------------------------------
# 台词表：(asset_id, 台词)。
# 主页三场景（tap=单击夸夸 / dance=双击跳舞 / cheer=长按鼓励）+ 对话模块五
# 离线降级回复（与 ui_chat.c offline_lines 文本逐字一致——文字语音必须同文）。
# ---------------------------------------------------------------------------
LINES = [
    ("touch_1",       "嘿嘿，被你挠到痒痒肉啦！"),
    ("touch_2",       "哇，是你呀！今天也要元气满满哦！"),
    ("touch_3",       "再摸摸我嘛，我的电量充到满格啦！"),
    ("dance_1",       "音乐走起，看我跳舞！"),
    ("dance_2",       "充上电了，我们一起摇摆！"),
    ("cheer_1",       "加油加油，你是最棒的！"),
    ("cheer_2",       "别灰心呀，我永远陪着你！"),
    ("cheer_3",       "胜利就在前方，冲呀！"),
    ("chat_greeting", "我在呢～现在联系不上云端，先陪我散散步吧"),
    ("chat_cheer",    "你今天已经很努力啦！等联网了再让我好好夸夸你"),
    ("chat_task",     "去任务页看看还差多少，完成后记得回来领奖励"),
    ("chat_level",    "快升级啦！联网后我可以帮你规划升级路线"),
    ("chat_custom",   "现在联系不上云端，等网络好了再来找我聊天吧"),
]

FORCE = "--force" in sys.argv


def font_charset():
    """GB2312 一级常用字（0xB0A1-0xD7F9）+ 标点，与 gen-cn-font.sh 同规则。"""
    chars = []
    for row in range(0xB0, 0xD8):
        for col in range(0xA1, 0xFF):
            try:
                chars.append(bytes([row, col]).decode("gb2312"))
            except Exception:
                pass
    punct = "，。！？：；、“”‘’（）《》…—～·％＋－【】"
    return set(chars) | set(punct)


def validate_lines(charset):
    bad = []
    for _id, text in LINES:
        miss = [c for c in text
                if not (c in charset or c.isascii() or c.isspace())]
        if miss:
            bad.append((_id, "".join(miss)))
    if bad:
        for _id, miss in bad:
            print(f"FAIL: {_id} 字体子集缺字形: {miss!r}")
        raise SystemExit("台词含字体子集外字符，请改词或扩字体")


async def tts_bytes(text):
    comm = edge_tts.Communicate(text, voice=VOICE, rate=RATE)
    chunks = []
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def mp3_to_pcm16k(mp3):
    """mp3 -> 16kHz mono s16，峰值归一 + 淡入淡出。返回 array('h')。"""
    dec = miniaudio.decode(mp3, output_format=miniaudio.SampleFormat.SIGNED16,
                           nchannels=1, sample_rate=SAMPLE_RATE)
    samples = list(dec.samples)
    peak = max(abs(s) for s in samples) or 1
    gain = PEAK_TARGET / peak
    fade_n = min(SAMPLE_RATE * FADE_MS // 1000, len(samples) // 2)
    for i, s in enumerate(samples):
        v = int(s * gain)
        if i < fade_n:
            v = v * i // fade_n
        elif i >= len(samples) - fade_n:
            v = v * (len(samples) - 1 - i) // fade_n
        samples[i] = max(-32768, min(32767, v))
    import array
    return array.array("h", samples)


def save_wav(path, pcm):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())


def c_identifier(vid):
    return "ui_voice_" + vid + "_pcm"


def gen_c(pcm_map):
    """产物 C/H：s16 小端字节数组 + 描述符表。"""
    ids = [vid for vid, _ in LINES]
    h = ["/* 自动生成：scripts/gen-voice.py，勿手改。",
         " * 预设语音资产：16kHz mono s16 小端 PCM，SiFli audio_server 客户端",
         " * 直喂 codec（ui_audio.c）；台词见脚本 LINES，真机无解码/文件系统依赖。",
         " */",
         "#ifndef VELAPET_UI_VOICE_DATA_H",
         "#define VELAPET_UI_VOICE_DATA_H",
         "",
         "#include <stdint.h>",
         "",
         "typedef struct",
         "{",
         "    const uint8_t *pcm; /* s16 小端样本字节流 */",
         "    uint32_t bytes;     /* 字节数（样本数 = bytes / 2） */",
         "} ui_voice_clip_t;",
         "",
         "#define UI_VOICE_COUNT " + str(len(ids)) + "U",
         "",
         "/* 下标与 ui_voice_id_t（src/ui/ui_talk.h）一致 */"]
    for i, vid in enumerate(ids):
        h.append("#define UI_VOICE_%s %dU" % (vid.upper(), i))
    h += ["",
          "/* 语音片段表：下标即 UI_VOICE_* */",
          "extern const ui_voice_clip_t ui_voice_table[UI_VOICE_COUNT];",
          "",
          "#endif",
          ""]
    OUT_H.write_text("\n".join(h), encoding="utf-8", newline="\n")

    c = ["/* 自动生成：scripts/gen-voice.py，勿手改。",
         " * 16kHz mono s16 PCM；峰值归一 + 30ms 淡入淡出。 */",
         "#include \"ui_voice_data.h\"",
         ""]
    for vid, _ in LINES:
        pcm = pcm_map[vid]
        raw = pcm.tobytes()
        c.append("static const uint8_t %s[] = {" % c_identifier(vid))
        for i in range(0, len(raw), 16):
            c.append("    " + "".join("0x%02X," % b for b in raw[i:i + 16]))
        c.append("};")
        c.append("")
    c.append("const ui_voice_clip_t ui_voice_table[UI_VOICE_COUNT] = {")
    for i, (vid, text) in enumerate(LINES):
        c.append("    /* UI_VOICE_%s */" % vid.upper())
        c.append("    { %s, %uU }, /* \u201c%s\u201d */"
                 % (c_identifier(vid), len(pcm_map[vid]) * 2, text))
    c.append("};")
    OUT_C.write_text("\n".join(c), encoding="utf-8", newline="\n")


def main():
    charset = font_charset()
    validate_lines(charset)
    VOICE_DIR.mkdir(parents=True, exist_ok=True)

    pcm_map = {}
    total = 0
    for vid, text in LINES:
        # 缓存文件名带台词哈希：改词自动失效重合成
        h = hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
        cache = VOICE_DIR / f"{vid}_{h}.wav"
        if cache.exists() and not FORCE:
            with wave.open(str(cache), "rb") as w:
                frames = w.readframes(w.getnframes())
            import array as _arr
            pcm_map[vid] = _arr.array("h")
            pcm_map[vid].frombytes(frames)
            total += len(frames)
            print(f"  {vid}: cache {len(frames) / 32000:.1f}s")
            continue

        print(f"  {vid}: 合成中…")
        mp3 = asyncio.run(tts_bytes(text))
        if len(mp3) < 1000:
            raise SystemExit(f"FAIL: {vid} TTS 输出过小({len(mp3)}B)")
        pcm = mp3_to_pcm16k(mp3)
        save_wav(cache, pcm)
        pcm_map[vid] = pcm
        total += len(pcm) * 2
        print(f"  {vid}: {len(pcm) / SAMPLE_RATE:.1f}s ({len(pcm) * 2 // 1024}KB)")

    gen_c(pcm_map)
    print(f"OK: {len(LINES)} clips, PCM total {total//1024}KB -> {OUT_C.name}")


if __name__ == "__main__":
    main()
