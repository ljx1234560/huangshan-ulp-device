#!/usr/bin/env python3
"""皮肤主图重制管线：AI 生成的高清源图 -> skin_<id>.jpg + thumb_<id>.jpg。

背景处理（888 域，在缩放前执行，保证 make-breathe-frame.js 的 flood
掩码（BG_T2=40）与 gen-pose-rgb565.py 的背景归一化干净工作）：
  1. 统计外圈环带背景场众数 bg_mode；
  2. d = 与 bg_mode 的 888 欧氏距离；
     d <= T1          : 直接写目标背景色（拉平噪声/色偏）；
     T1 < d <= T2     : 过渡带。其中三通道一致低于背景的像素按
                        "阴影 = 背景色相 x 亮度比" 重写（阴影形状保留、
                        色相并入目标背景），其余按 t 线性混合防 halo；
     d > T2           : 主体，保留；
  3. LANCZOS 缩放到目标尺寸，JPEG quality 92。

用法：
  python scripts/make-skin-main.py \
      --src assets/source/nova-cat/nova-cat-main-b.png \
      --skin default            # -> assets/skins/skin_default.jpg + thumb_default.jpg
"""
import argparse
import collections
import os
import sys

from PIL import Image

T1 = 25.0   # 拉平阈值（888 欧氏）
T2 = 60.0   # 过渡带外沿：> 此值保留主体


def mode_bg(im, w, h):
    """外圈环带（避开中央角色）的背景色众数（8 级分桶）。"""
    cnt = collections.Counter()
    for x in range(0, w, 5):
        for y in range(0, h, 5):
            if 0.18 * w < x < 0.82 * w and 0.10 * h < y < 0.92 * h:
                continue
            r, g, b = im.getpixel((x, y))
            cnt[(r // 8 * 8, g // 8 * 8, b // 8 * 8)] += 1
    (br, bg_, bb), _ = cnt.most_common(1)[0]
    # 精化：桶内均值
    rs = gs = bs = n = 0
    for x in range(0, w, 5):
        for y in range(0, h, 5):
            if 0.18 * w < x < 0.82 * w and 0.10 * h < y < 0.92 * h:
                continue
            r, g, b = im.getpixel((x, y))
            if (r // 8 * 8, g // 8 * 8, b // 8 * 8) == (br, bg_, bb):
                rs += r; gs += g; bs += b; n += 1
    return (rs / n, gs / n, bs / n)


def clean_bg(im, w, h, target, gradient=None):
    """按距离分支重写背景（原地返回新图）。

    target: 纯色 (r,g,b)；gradient=(顶色, 底色) 时改为按行垂直渐变，
    公式与 normalize_bg.py christmas 配置逐位一致（888 域浮点）：
      t = (50 + y * 176 / (h-1)) / 449   # 帧内容映射到页面 y 50..226 / 450
      target(y) = c1 + (c2 - c1) * t
    """
    bg = mode_bg(im, w, h)

    if gradient is not None:
        c1 = tuple(int(v) for v in gradient[0].split(",")) \
            if isinstance(gradient[0], str) else tuple(gradient[0])
        c2 = tuple(int(v) for v in gradient[1].split(",")) \
            if isinstance(gradient[1], str) else tuple(gradient[1])
        page_h, y0, span = 450, 50, 176

        def tgt(y):
            t = (y0 + y * span / (h - 1)) / (page_h - 1)
            return (c1[0] + (c2[0] - c1[0]) * t,
                    c1[1] + (c2[1] - c1[1]) * t,
                    c1[2] + (c2[2] - c1[2]) * t)
        tr, tg, tb = tgt(0)
        tr2, tg2, tb2 = tgt(h - 1)
        print(f"bg_mode = ({bg[0]:.0f},{bg[1]:.0f},{bg[2]:.0f}) -> "
              f"vgrad ({tr:.0f},{tg:.0f},{tb:.0f})..({tr2:.0f},{tg2:.0f},{tb2:.0f})")
    else:
        def tgt(y):
            return target
        print(f"bg_mode = ({bg[0]:.0f},{bg[1]:.0f},{bg[2]:.0f}) -> target {target}")

    px = im.load()
    flat = 0; shadow = 0; blend = 0
    for y in range(h):
        row = tgt(y)
        tr, tg, tb = int(row[0]), int(row[1]), int(row[2])
        for x in range(w):
            r, g, b = px[x, y]
            d = ((r - bg[0]) ** 2 + (g - bg[1]) ** 2 + (b - bg[2]) ** 2) ** 0.5
            if d <= T1:
                px[x, y] = (tr, tg, tb); flat += 1
                continue
            if d > T2:
                continue
            t = (d - T1) / (T2 - T1)
            # 阴影判定：三通道一致低于背景（各通道低于 bg 5+，且色相不偏）
            if (bg[0] - r > 4 and bg[1] - g > 4 and bg[2] - b > 4
                    and abs((r - g) - (bg[0] - bg[1])) < 18
                    and abs((g - b) - (bg[1] - bg[2])) < 18):
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / \
                      (0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2])
                lum = max(lum, 0.35)
                px[x, y] = (int(tr * lum), int(tg * lum), int(tb * lum))
                shadow += 1
                continue
            px[x, y] = (int(tr * (1 - t) + r * t),
                        int(tg * (1 - t) + g * t),
                        int(tb * (1 - t) + b * t))
            blend += 1
    total = w * h
    print(f"flat={100*flat/total:.1f}% shadow={100*shadow/total:.1f}% "
          f"blend={100*blend/total:.1f}% keep={100*(total-flat-shadow-blend)/total:.1f}%")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--skin", required=True)
    ap.add_argument("--bg", default="247,235,222")
    ap.add_argument("--bg-gradient", default=None,
                    help="垂直渐变 顶色:底色，如 198,211,231:255,247,247（christmas）；"
                         "设置后覆盖 --bg，公式与 normalize_bg.py 逐位一致")
    args = ap.parse_args()

    target = tuple(int(v) for v in args.bg.split(","))
    gradient = tuple(args.bg_gradient.split(":")) if args.bg_gradient else None
    im = Image.open(args.src).convert("RGB")
    w, h = im.size
    clean_bg(im, w, h, target, gradient)

    main_path = os.path.join("assets", "skins", f"skin_{args.skin}.jpg")
    im.resize((220, 176), Image.LANCZOS).save(main_path, quality=92)
    print(f"OK: {main_path}")
    thumb_path = os.path.join("assets", "skins", f"thumb_{args.skin}.jpg")
    im.resize((120, 96), Image.LANCZOS).save(thumb_path, quality=92)
    print(f"OK: {thumb_path}")


if __name__ == "__main__":
    sys.exit(main())
