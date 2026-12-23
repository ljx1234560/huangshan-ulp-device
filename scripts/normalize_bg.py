"""帧背景归一化：把每帧背景统一重写为前端页面背景场的精确值。

问题：JPEG 源的背景带压缩噪声，RGB565 量化后分布在相邻多个桶里；
帧播放时背景在桶间抖动，整个"图片矩形"微微闪变——观感是"幻灯片在
播"而不是"宠物真的动了起来"。

方案（在 RGB565 域操作，源 JPG 不动）：
1. 用行端点插值估计每帧的旧背景场（抗主体贴边污染：取行两端 10px 中值）；
2. 从画面四边 flood fill（可通行条件：与旧背景场距离 ≤ T2），得到背景
   连通区——主体内部即使颜色接近背景也不会被波及；
3. 连通区内：
   - 距离 ≤ T1（纯背景+噪声）  -> 精确写入页面背景场该位置的 565 值；
   - T1 < 距离 ≤ T2 且满足"暗化模型"（像素 ≈ 背景 × k，k∈[0.45,1.0] 且
     三通道一致）-> 判为阴影：按暗化比例重缩放到新背景场（形状浓度保留）；
   - T1 < 距离 ≤ T2 且"亮化一致"（像素 ≈ 背景 × k，k∈(1.0,1.15] 且三通道
     一致，如雪花/亮噪点）-> 擦除写背景场：这类元素随呼吸位移逐帧漂移，
     保留会变成闪烁残留；
   - 其余（主体边缘 halo，色相偏向主体）-> 原样保留（1~2px 窄带，随主体
     移动，无感）。

页面背景场与 ui_common.c init_themes 保持一致（lv_color_hex 与本管线均为
截断转换，565 桶逐位一致）：
- default：纯色 0xF7EBDE；
- christmas：垂直渐变 0xC6D3E7 -> 0xFFF7F7（页面 450px 高），帧内容映射到
  页面 y 50..226（页面 pad 9 + title 30 + row 6 + hero 内居中 5）。
"""

from collections import deque

T1 = 15.0  # 纯背景阈值（888 域欧氏距离；背景 JPG 噪声实测 <10）
T2 = 40.0  # flood 可通行上界（浅阴影/边缘带）
EDGE_W = 10  # 行端点采样宽度（px）
SHADOW_RATIO_MAX = 1.0  # 阴影 = 背景的暗化，不可能亮于背景场
BRIGHT_NOISE_MAX = 1.15  # 亮化噪声（雪花/亮斑）上界：一致亮化直接擦除
LOCK_T = 30.0  # 主图基准锁定阈值：≤此距离视为重编码噪声/缓变区，写回主图值
               # （30 时 christmas 装饰区帧间差异归零，主体强运动区 43% 保留）
SHADOW_RATIO_SPREAD = 0.12  # 三通道比例一致性容差

# 页面背景场配置（skin_id -> 模式）；未配置的皮肤不做归一化。
CONFIG = {
    "default": {
        "mode": "solid",
        "target888": (247, 235, 222),  # 0xF7EBDE，ui_themes[0] bg
    },
    "christmas": {
        "mode": "vgrad",
        "c1_888": (198, 211, 231),  # 0xC6D3E7 页面顶（帧顶带实测均值）
        "c2_888": (255, 247, 247),  # 0xFFF7F7 页面底（外推值）
        "page_h": 450,
        "y0": 50,     # 帧内容第 0 行在页面上的 y
        "span": 176,  # 帧内容在页面上的纵向跨度
    },
}


def _565_to_888(v):
    r5 = (v >> 11) & 0x1F
    g6 = (v >> 5) & 0x3F
    b5 = v & 0x1F
    return ((r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4), (b5 << 3) | (b5 >> 2))


def _888_to_565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def _row_ends(rows_888, w, h):
    """每行左右端点的 888 色（取两端 EDGE_W px 的逐通道中值，抗主体污染）。"""
    ends = []
    for y in range(h):
        row = rows_888[y]
        left = sorted(range(EDGE_W), key=lambda x: sum(row[x]))
        right = sorted(range(w - EDGE_W, w), key=lambda x: sum(row[x]))
        lc = row[left[len(left) // 2]]
        rc = row[right[len(right) // 2]]
        ends.append((lc, rc))
    return ends


def normalize_rgb565(data: bytes, w: int, h: int, skin_id: str, ref: "bytes | None" = None) -> bytes:
    """归一化一帧 RGB565（小端）数据；未配置的皮肤原样返回。

    ref：同尺寸的同皮肤主图（已归一化）RGB565 数据。提供时做"静止区噪声
    锁定"——帧像素与主图距离 ≤ LOCK_T 的（JPEG 重编码噪声/缓变平坦区）统一
    写回主图值；真实运动区（轮廓/纹理，距离大）保留。主图只有一份，锁定区
    帧间逐位一致。"""
    cfg = CONFIG.get(skin_id)
    if cfg is None or w <= 2 * EDGE_W:
        return data

    # 1) 565 -> 888 行数组
    rows = []
    for y in range(h):
        base = y * w * 2
        row = []
        for x in range(w):
            v = data[base + 2 * x] | (data[base + 2 * x + 1] << 8)
            row.append(_565_to_888(v))
        rows.append(row)

    # 2) 旧背景场：行端点插值
    ends = _row_ends(rows, w, h)
    old_field = []
    for y in range(h):
        lc, rc = ends[y]
        old_field.append([lc, rc])  # 每行存左右端点，取用时按 x 插值

    # 3) 逐像素与旧场的距离
    def old_at(y, x):
        lc, rc = old_field[y]
        t = x / (w - 1)
        return tuple(lc[i] + (rc[i] - lc[i]) * t for i in range(3))

    dist = [[0.0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            p = rows[y][x]
            o = old_at(y, x)
            dist[y][x] = ((p[0] - o[0]) ** 2 + (p[1] - o[1]) ** 2 + (p[2] - o[2]) ** 2) ** 0.5

    # 4) flood fill：从四边出发，d<=T2 的 4 连通区
    bg = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if dist[y][x] <= T2 and not bg[y * w + x]:
                bg[y * w + x] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if dist[y][x] <= T2 and not bg[y * w + x]:
                bg[y * w + x] = 1
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h and not bg[ny * w + nx] and dist[ny][nx] <= T2:
                bg[ny * w + nx] = 1
                q.append((nx, ny))

    # 5) 目标场
    def target_at(y):
        if cfg["mode"] == "solid":
            return cfg["target888"]
        t = (cfg["y0"] + y * cfg["span"] / (h - 1)) / (cfg["page_h"] - 1)
        c1, c2 = cfg["c1_888"], cfg["c2_888"]
        return tuple(c1[i] + (c2[i] - c1[i]) * t for i in range(3))

    # 6) 重写
    out = bytearray(data)
    for y in range(h):
        for x in range(w):
            if not bg[y * w + x]:
                continue
            d = dist[y][x]
            if d <= T1:
                v = _888_to_565(*[int(round(c)) for c in target_at(y)])
                j = (y * w + x) * 2
                out[j] = v & 0xFF
                out[j + 1] = v >> 8
            else:
                # 过渡带：按比例模型区分 阴影(暗化) / 亮化噪声(擦除) / halo(保留)
                o = old_at(y, x)
                p = rows[y][x]
                ratios = []
                ok = True
                for i in range(3):
                    denom = max(o[i], 1.0)
                    r = p[i] / denom
                    ratios.append(r)
                    if r > BRIGHT_NOISE_MAX or r < 0.45:
                        ok = False
                if ok and (max(ratios) - min(ratios)) <= SHADOW_RATIO_SPREAD:
                    j = (y * w + x) * 2
                    if max(ratios) <= SHADOW_RATIO_MAX:
                        # 暗化：阴影 -> 按比例重缩放，形状浓度保留
                        k = sum(ratios) / 3.0
                        tgt = target_at(y)
                        new = [int(round(min(max(tgt[i] * k, 0), 255))) for i in range(3)]
                        v565 = _888_to_565(*new)
                        out[j] = v565 & 0xFF
                        out[j + 1] = v565 >> 8
                    else:
                        # 一致亮化：雪花/亮噪点 -> 擦除写背景场
                        v = _888_to_565(*[int(round(c)) for c in target_at(y)])
                        out[j] = v & 0xFF
                        out[j + 1] = v >> 8
                # 非 shadow（色相偏移的 halo）：原样保留

    # 7) 主图基准噪声锁定：帧与主图差 ≤ LOCK_T 的像素写回主图值。
    #    源帧是主图重编码 JPG（quality 90），保留区（装饰/雪地/halo）带
    #    ±3~5 级独立噪声 → 帧间抖动；锁定后这些区域与主图逐位一致。
    #    真实运动区（主体轮廓/纹理，位移 2~3px + 重采样）距离远，不受影响。
    if ref is not None and len(ref) == len(data):
        lock = 0
        for i in range(w * h):
            j = i * 2
            v = out[j] | (out[j + 1] << 8)
            rv = ref[j] | (ref[j + 1] << 8)
            if v == rv:
                continue
            c = _565_to_888(v)
            r = _565_to_888(rv)
            dd = ((c[0] - r[0]) ** 2 + (c[1] - r[1]) ** 2 + (c[2] - r[2]) ** 2) ** 0.5
            if dd <= LOCK_T:
                out[j] = ref[j]
                out[j + 1] = ref[j + 1]
                lock += 1
    return bytes(out)


def lock_zones(data: bytes, ref: bytes, zones, w: int, feather: int = 8) -> bytes:
    """区域强制锁定：zones 内 (y0, y1, x0, x1) 像素写回 ref 同位值。

    用于 AI 真中间帧（dance 偶数帧）的顶部两角——新生成图的云雾装饰
    与关键帧存在结构性形状差异（888 距离 p50≈150，远超 LOCK_T 锁定
    能力），播放中表现为顶部背景轻微"变形"。区域必须避开主体可达
    范围；贴屏幕边的一侧无需过渡，开放边做 feather px 线性羽化防接缝。"""
    out = bytearray(data)
    h = len(data) // (w * 2)
    for y0, y1, x0, x1 in zones:
        for y in range(y0, y1):
            for x in range(x0, x1):
                d = []
                if y1 < h:
                    d.append(y1 - 1 - y)
                if x0 > 0:
                    d.append(x - x0)
                if x1 < w:
                    d.append(x1 - 1 - x)
                t = 1.0 if not d else max(0.0, min(d)) / feather
                j = (y * w + x) * 2
                v = out[j] | (out[j + 1] << 8)
                rv = ref[j] | (ref[j + 1] << 8)
                if v == rv or t <= 0.0:
                    continue
                if t >= 1.0:
                    out[j] = ref[j]
                    out[j + 1] = ref[j + 1]
                    continue
                c = _565_to_888(v)
                r = _565_to_888(rv)
                m = tuple(round(c[i] * (1 - t) + r[i] * t) for i in range(3))
                nv = _888_to_565(*m)
                out[j] = nv & 0xFF
                out[j + 1] = nv >> 8
    return bytes(out)
