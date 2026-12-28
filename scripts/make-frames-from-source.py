#!/usr/bin/env python3
"""批量源图 -> 220x176 动作帧：清洗背景（复用 make-skin-main.clean_bg）
后 LANCZOS 缩放，输出 assets/poses/<skin>/<action>_<n>.jpg。

用法：python scripts/make-frames-from-source.py \
    --dir assets/source/nova-cat --skin default --action dance \
    --map A=1,AB=2,B=3,BC=4,C=5,CD=6,D=7,DE=8,E=9,EF=10,F=11,FA=12
"""
import argparse
import os

from PIL import Image

from make_skin_main import clean_bg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--skin", required=True)
    ap.add_argument("--action", required=True)
    ap.add_argument("--map", required=True, help="源名=帧号,逗号分隔")
    ap.add_argument("--bg", default="247,235,222")
    ap.add_argument("--bg-gradient", default=None,
                    help="垂直渐变 顶色:底色（christmas）；设置后覆盖 --bg")
    args = ap.parse_args()

    target = tuple(int(v) for v in args.bg.split(","))
    gradient = tuple(args.bg_gradient.split(":")) if args.bg_gradient else None
    out_dir = os.path.join("assets", "poses", args.skin)
    os.makedirs(out_dir, exist_ok=True)

    for pair in args.map.split(","):
        src_name, n = pair.split("=")
        src = None
        for ext in (".png", ".jpg", ".jpeg"):
            cand = os.path.join(args.dir, src_name + ext)
            if os.path.exists(cand):
                src = cand
                break
        if src is None:
            raise SystemExit(f"FAIL: 源图不存在 {src_name}.* in {args.dir}")
        im = Image.open(src).convert("RGB")
        w, h = im.size
        clean_bg(im, w, h, target, gradient)
        out = os.path.join(out_dir, f"{args.action}_{int(n)}.jpg")
        im.resize((220, 176), Image.LANCZOS).save(out, quality=92)
        print(f"OK: {out}")


if __name__ == "__main__":
    main()
