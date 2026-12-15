#!/usr/bin/env python3
"""Convert the checked-in pose-frame JPEG art to native RGB565 LVGL assets.

与 scripts/gen-skin-rgb565.py（皮肤主图，db10486）完全同构：
- 同一解码器（Pillow），帧与主图零色差，轮播切换无跳变
- 同一像素格式：LV_IMG_CF_TRUE_COLOR + 小端 RGB565（(r>>3)<<11 | (g>>2)<<5 | (b>>3)）
- 真机直接 blit，不走 TJpgDec 软解码，规避 RAW JPG 路径的 EPIC 断言风险

输入：assets/poses/<skin_id>/<action>_<n>.jpg（220x176，n 从 1 起）
输出：src/ui/assets/ui_pose_img_data.h / .c
帧文件与主图 JPG 字节一致时直接引用 ui_skin_img_full dsc，不重复嵌入。
帧顺序 = 文件名 n 升序；某动作一帧都没有时该槽 count=0（UI 自动回退整图动画）。
产物整体包在 #if VELAPET_UI_POSE_FRAMES 内：开关未定义时编译为空。

运行：python scripts/gen-pose-rgb565.py
"""

import hashlib
import re
from pathlib import Path

from PIL import Image

from normalize_bg import lock_zones, normalize_rgb565

ROOT = Path(__file__).resolve().parent.parent
POSES = ROOT / "assets" / "poses"
SKINS = ROOT / "assets" / "skins"
OUT = ROOT / "src" / "ui" / "assets"

IDS = ("default", "sport_blue", "flame_red", "star_purple", "rainbow", "christmas")
ACTIONS = ("breathe", "happy", "dance", "cheer", "spin")
FULL = (220, 176)
MAX_FRAMES = 12


def rgb565_bytes(path: Path, expected: tuple[int, int]) -> bytes:
    with Image.open(path) as source:
        if source.format != "JPEG" or source.size != expected:
            raise ValueError(f"{path}: expected JPEG {expected}, got {source.format} {source.size}")
        pixels = source.convert("RGB").tobytes()
    out = bytearray(len(pixels) // 3 * 2)
    for i in range(0, len(pixels), 3):
        r, g, b = pixels[i : i + 3]
        color = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        j = i // 3 * 2
        out[j] = color & 0xFF
        out[j + 1] = color >> 8
    return bytes(out)


def c_bytes(data: bytes) -> str:
    return "\n".join(
        "    " + ", ".join(f"0x{x:02x}" for x in data[i : i + 16]) + ","
        for i in range(0, len(data), 16)
    )


def main() -> None:
    if not POSES.exists():
        print("SKIP: assets/poses/ 不存在，无姿态帧素材")
        return

    # 收集 + 解码：poses[skin][action] = [(n, file, rgb565|None, sha)，n 升序]
    poses: dict[str, dict[str, list]] = {}
    total = 0
    for skin in IDS:
        skin_dir = POSES / skin
        if not skin_dir.exists():
            continue
        poses[skin] = {}
        for action in ACTIONS:
            frames = []
            for f in sorted(skin_dir.glob(f"{action}_*.jpg")):
                m = re.fullmatch(rf"{action}_(\d+)\.jpg", f.name)
                if not m:
                    continue
                n = int(m.group(1))
                buf = f.read_bytes()
                sha = hashlib.sha1(buf).hexdigest()
                frames.append((n, f.name, None, sha))
            frames.sort(key=lambda t: t[0])
            if frames:
                poses[skin][action] = frames
                total += len(frames)
                print(f"  {skin}/{action}: {len(frames)} 帧")

    if total == 0:
        print("SKIP: assets/poses/ 下无有效帧素材")
        return

    # 主图指纹：帧 JPG 与主图字节一致 -> 引用 ui_skin_img_full[s]
    digests = {}
    for skin in IDS:
        p = SKINS / f"skin_{skin}.jpg"
        if p.exists():
            digests[skin] = hashlib.sha1(p.read_bytes()).hexdigest()

    # 解码非主图帧（归一化 + 主图基准锁定）
    for skin in IDS:
        ref = None
        if digests.get(skin) and skin in ("default", "christmas"):
            # 归一化后的主图作为锁定基准（与 gen-skin-rgb565.py 同配置）
            ref = normalize_rgb565(
                rgb565_bytes(SKINS / f"skin_{skin}.jpg", FULL), FULL[0], FULL[1], skin)
        for action, frames in poses.get(skin, {}).items():
            for idx, (n, name, _, sha) in enumerate(frames):
                if digests.get(skin) == sha:
                    continue
                data = rgb565_bytes(POSES / skin / name, FULL)
                # 背景归一化：帧背景统一重写为页面背景场精确值（消除帧间
                # 565 桶抖动 -> 播放时只有主体在动，不闪"图片矩形"）。
                data = normalize_rgb565(data, FULL[0], FULL[1], skin, ref=ref)
                # AI 真中间帧（dance 偶数帧）：顶部两角强制锁定上一关键帧
                # 同位值（含 8px 羽化）。中间帧为独立生图，云雾装饰与关键帧
                # 存在结构性形状差异（888 距离 p50≈150），LOCK_T 锁不住；
                # 角落区避开主体可达范围，播放中顶部背景保持零变形。
                if action == "dance" and n % 2 == 0 and idx > 0 and ref is not None:
                    prev = frames[idx - 1][2]
                    if prev is not None:
                        data = lock_zones(data, prev, ((0, 58, 0, 66), (0, 58, 154, 220)), FULL[0])
                frames[idx] = (n, name, data, sha)

    # 生成 .c：dsc + 三维帧表 + count 表
    dscs: list[str] = []
    skin_blocks: list[str] = []
    count_rows: list[str] = []
    NL = "\n"

    for s, skin in enumerate(IDS):
        action_rows = []
        for action in ACTIONS:
            frames = poses.get(skin, {}).get(action, [])
            ptrs = []
            for f in range(MAX_FRAMES):
                if f >= len(frames):
                    ptrs.append("NULL")
                    continue
                n, name, data, sha = frames[f]
                if digests.get(skin) == sha:
                    ptrs.append(f"&ui_skin_img_full[{s}] /* 主图复用 */")
                else:
                    ident = f"ui_pose_{skin}_{action}_{n}"
                    dscs.append(
                        f"/* {skin}/{action} 帧 {n}：{name} -> RGB565 小端 {FULL[0] * FULL[1] * 2} 字节 */\n"
                        f"static const uint8_t {ident}_data[] = {{\n{c_bytes(data)}\n}};\n\n"
                        f"const lv_img_dsc_t {ident} = {{\n"
                        f"    .header.always_zero = 0,\n"
                        f"    .header.w = {FULL[0]},\n"
                        f"    .header.h = {FULL[1]},\n"
                        f"    .header.cf = LV_IMG_CF_TRUE_COLOR,\n"
                        f"    .data_size = sizeof({ident}_data),\n"
                        f"    .data = {ident}_data,\n"
                        f"}};\n"
                    )
                    ptrs.append(f"&{ident}")
            action_rows.append("        { " + ", ".join(ptrs) + f" }}, /* {action} */")
            count_rows.append(f"    {len(frames)}U, /* {skin}/{action} */")
        # 三维表：每个皮肤块外层包一层花括号，内含 ACTION_COUNT 个动作行
        skin_blocks.append("    { /* " + skin + " */\n" + "\n".join(action_rows) + "\n    }")

    c_buf = f"""/* 姿态帧数据（由 scripts/gen-pose-rgb565.py 生成，勿手改） */
#include "ui_pose_img_data.h"
#include "ui_pose_frame.h"
#include "ui_skin_img_data.h"

#if VELAPET_UI_POSE_FRAMES
#if !VELAPET_UI_SKIN_IMAGES
#error "VELAPET_UI_POSE_FRAMES 依赖 VELAPET_UI_SKIN_IMAGES（帧表引用主图 dsc）"
#endif

{NL.join(dscs)}

const lv_img_dsc_t *const ui_pose_frame_table[UI_POSE_IMG_SKIN_COUNT][UI_POSE_IMG_ACTION_COUNT][UI_POSE_IMG_MAX_FRAMES] = {{
{",\n".join(skin_blocks)}
}};

const uint8_t ui_pose_count_table[UI_POSE_IMG_SKIN_COUNT][UI_POSE_IMG_ACTION_COUNT] = {{
{NL.join(count_rows)}
}};

#endif /* VELAPET_UI_POSE_FRAMES */
"""

    h_buf = f"""/* Generated by scripts/gen-pose-rgb565.py; do not edit. */
#ifndef VELAPET_UI_POSE_IMG_DATA_H
#define VELAPET_UI_POSE_IMG_DATA_H

/*
 * 姿态帧数据表：RGB565 小端（LV_IMG_CF_TRUE_COLOR），与皮肤主图
 * gen-skin-rgb565.py 同格式，真机直接 blit、不经 JPG 软解码。
 * 共 {total} 帧；表顺序 = ui_skin_ids x ui_pose_action_t 顺序。
 */

#include "lvgl.h"

#include <stdint.h>

#if VELAPET_UI_POSE_FRAMES

#define UI_POSE_IMG_SKIN_COUNT {len(IDS)}U
#define UI_POSE_IMG_ACTION_COUNT {len(ACTIONS)}U
#define UI_POSE_IMG_MAX_FRAMES {MAX_FRAMES}U

extern const lv_img_dsc_t *const ui_pose_frame_table[UI_POSE_IMG_SKIN_COUNT][UI_POSE_IMG_ACTION_COUNT][UI_POSE_IMG_MAX_FRAMES];
extern const uint8_t ui_pose_count_table[UI_POSE_IMG_SKIN_COUNT][UI_POSE_IMG_ACTION_COUNT];

#endif /* VELAPET_UI_POSE_FRAMES */

#endif /* VELAPET_UI_POSE_IMG_DATA_H */
"""

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ui_pose_img_data.h").write_text(h_buf, encoding="utf-8", newline="\n")
    (OUT / "ui_pose_img_data.c").write_text(c_buf, encoding="utf-8", newline="\n")
    print(f"OK: {total} 帧(RGB565) -> src/ui/assets/ui_pose_img_data.h/.c")


if __name__ == "__main__":
    main()
