#!/usr/bin/env bash
# 粒子符号字体生成：♥(U+2665) ★(U+2605) ☆(U+2606) -> LVGL C 数组。
# 独立于中文字体（3.7MB 全集）：仅 3 字形约 4KB，构建体积可忽略。
# 字体：Segoe UI Symbol（Windows 自带，三字形全覆盖；等线/黑体缺 ♥）。
# 注意：lv_font_conv 不支持 .ttc 集合格式，须用单文件 ttf。
# 用法：bash scripts/gen-particle-font.sh
set -euo pipefail

FONT="${1:-C:/Windows/Fonts/seguisym.ttf}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="$SCRIPT_DIR/../src/ui/fonts"

mkdir -p "$OUT_DIR"

npx --yes lv_font_conv \
  --no-compress --no-prefilter --bpp 4 \
  --size 12 --font "$FONT" --symbols "♥★☆" \
  --format lvgl --lv-font-name ui_font_particle \
  -o "$OUT_DIR/ui_font_particle.c"

echo "done: $OUT_DIR/ui_font_particle.c"
