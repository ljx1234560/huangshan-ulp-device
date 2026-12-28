#!/usr/bin/env node
/*
 * 程序化呼吸帧生成（替代 AI 生图路线）。
 *
 * 背景：AI 图生图对"几乎不变"的指令控制力弱——生成吸气帧时角色膨胀/背景
 * 重绘，逐像素差异 16-17%，慢切下呈"膨胀闪变"（11-29 真机教训）。
 * 呼吸动作的本质只是"身体轻微上移"，程序化实现：主图角色 bbox 区域整体
 * 上移 dy 像素，区域外背景零改动——帧间差异仅角色位移，零风格漂移。
 *
 * 渐变模式（默认，11-29 割裂感修复）：
 * 两帧硬切（正常↔上移3px）每 1.5s 跳变一次，无中间过渡，真机观感割裂。
 * 曾用 12 帧 0.5px 步进亚像素（垂直双线性插值）——12-15 真机反馈重影：
 * 0.5px 位移 = 上下两行各 50% 混合，卡通深色描边被混成双线软边
 * （重影帧每帧停留 220-280ms，非常显眼）。改整像素位移序列：
 * 0→1→2→3→屏息→3→2→1→0→休息，1px 步进零混合、轮廓锐利，
 * 顶/底停留帧自然形成"屏息/休息"节奏。帧 1 = 主图（0px），
 * 本脚本输出 breathe_2..12（1,2,3,3,3,2,1,0,0,0,0 px）；
 * dy=0 帧 = 主图字节复制（gen-pose-rgb565.py 按字节指纹复用主图
 * dsc，零闪存成本）。每帧独立从主图出发，不做增量。
 *
 * 单帧模式（兼容）：node scripts/make-breathe-frame.js <skin> <dy>
 * 只输出 breathe_2.jpg（位移 dy px）。
 *
 * 区域取黄色角色 bbox 外扩安全边（上 +30 盖深棕耳尖、左右 +12、下 +8 盖阴影），
 * 边缘须落在背景光晕内否则断裂。
 *
 * 用法：node scripts/make-breathe-frame.js <skin> [dy]
 */
const fs = require('fs');
const path = require('path');

let Jimp;
try
{
    Jimp = require('jimp');
}
catch (e)
{
    console.error('缺少依赖：npm install jimp@0.22.12 --prefix .tooling 后运行');
    process.exit(1);
}

const REPO = path.resolve(__dirname, '..');

/* 渐变呼吸序列：帧 2..12 的上移量（px，仅整数），帧 1 = 主图 0px。
 * 12 帧 0→3→0：吸气三步 + 顶部屏息三帧 + 呼气三步 + 底部休息五帧
 * （配 ui_pose_durations 吸气 220ms/呼气 280ms 共 3s 周期）。
 * 12-15 重影修复：0.5px 亚像素 = 50% 行混合，卡通描边重影，已废；
 * 整数位移零混合，循环衔接 f12(0)→f1(0) 无跳变。 */
const GRADIENT_DY = [1, 2, 3, 3, 3, 2, 1, 0, 0, 0, 0];

/* ---- 主体掩码（12-15 割裂感根治）----
 * 旧 bbox 矩形位移的缺陷：外扩矩形内的一切（背景装饰/雪花/白块）都随
 * 宠物一起动，JPEG 重编码噪声叠加后整帧逐帧微变——观感是"整张图在
 * 播放"而非"宠物在动"。改为 flood 背景反选掩码（与 scripts/normalize_bg.py
 * 同思路）：只有距背景场远的主体（含红帽/围巾等非黄色部位）位移，
 * 背景/装饰/雪地逐像素静止。
 * 掩码从主图计算一次，全部帧共用（每帧独立 clone 主图，掩码不变）。 */
const BG_T2 = 40;      // flood 可通行距离上限（888 域欧氏）
const EDGE_W = 10;     // 行端点采样宽度
const DILATE_R = 2;    // 掩码膨胀半径（盖住主体边缘反锯齿带）
const FEATHER_R = 2;   // 羽化半径（掩码边缘软过渡，防位移撕裂）

function buildPetMask(img, box)
{
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    const d = img.bitmap.data;

    /* 每行左右端点中值色（抗主体贴边污染） */
    const ends = [];
    for (let y = 0; y < H; y++)
    {
        const l = [], r = [];
        for (let x = 0; x < EDGE_W; x++)
        {
            const p = (y * W + x) * 4;
            l.push([d[p], d[p + 1], d[p + 2]]);
        }
        for (let x = W - EDGE_W; x < W; x++)
        {
            const p = (y * W + x) * 4;
            r.push([d[p], d[p + 1], d[p + 2]]);
        }
        const mid = a => a[Math.floor(a.length / 2)];
        l.sort((a, b) => (a[0] + a[1] + a[2]) - (b[0] + b[1] + b[2]));
        r.sort((a, b) => (a[0] + a[1] + a[2]) - (b[0] + b[1] + b[2]));
        ends.push([mid(l), mid(r)]);
    }
    const oldAt = (y, x) =>
    {
        const [lc, rc] = ends[y];
        const t = x / (W - 1);
        return [lc[0] + (rc[0] - lc[0]) * t, lc[1] + (rc[1] - lc[1]) * t, lc[2] + (rc[2] - lc[2]) * t];
    };

    /* 距离场 + 四边 flood（d≤T2 连通 = 背景区） */
    const isBg = new Uint8Array(W * H);
    const dist = new Float32Array(W * H);
    for (let y = 0; y < H; y++)
    {
        for (let x = 0; x < W; x++)
        {
            const p = (y * W + x) * 4;
            const o = oldAt(y, x);
            const dr = d[p] - o[0], dg = d[p + 1] - o[1], db = d[p + 2] - o[2];
            dist[y * W + x] = Math.sqrt(dr * dr + dg * dg + db * db);
        }
    }
    const q = [];
    const seed = (x, y) =>
    {
        if (!isBg[y * W + x] && dist[y * W + x] <= BG_T2)
        {
            isBg[y * W + x] = 1;
            q.push(x, y);
        }
    };
    for (let x = 0; x < W; x++) { seed(x, 0); seed(x, H - 1); }
    for (let y = 0; y < H; y++) { seed(0, y); seed(W - 1, y); }
    while (q.length)
    {
        const y = q.pop(), x = q.pop();
        if (x > 0) seed(x - 1, y);
        if (x < W - 1) seed(x + 1, y);
        if (y > 0) seed(x, y - 1);
        if (y < H - 1) seed(x, y + 1);
    }

    /* 主体 = 背景反选 ∧ 宠物外扩 bbox：bbox 外的场景装饰（石头/树/礼物）
     * 即使距背景场远也保持静止（它们不是宠物，不该跟着呼吸动）。 */
    let m = new Float32Array(W * H);
    for (let y = 0; y < H; y++)
    {
        for (let x = 0; x < W; x++)
        {
            const inBox = x >= box.minX - 12 && x <= box.maxX + 12 &&
                          y >= box.minY - 30 && y <= box.maxY + 8;
            m[y * W + x] = (!isBg[y * W + x] && inBox) ? 1 : 0;
        }
    }
    for (let r = 0; r < DILATE_R; r++)
    {
        const e = new Float32Array(W * H);
        for (let y = 0; y < H; y++)
        {
            for (let x = 0; x < W; x++)
            {
                let v = 0;
                for (let dy = -1; dy <= 1; dy++)
                {
                    for (let dx = -1; dx <= 1; dx++)
                    {
                        const nx = Math.min(W - 1, Math.max(0, x + dx));
                        const ny = Math.min(H - 1, Math.max(0, y + dy));
                        v = Math.max(v, m[ny * W + nx]);
                    }
                }
                e[y * W + x] = v;
            }
        }
        m = e;
    }
    for (let r = 0; r < FEATHER_R; r++)
    {
        const e = new Float32Array(W * H);
        for (let y = 0; y < H; y++)
        {
            for (let x = 0; x < W; x++)
            {
                let acc = 0, n = 0;
                for (let dy = -1; dy <= 1; dy++)
                {
                    for (let dx = -1; dx <= 1; dx++)
                    {
                        const nx = Math.min(W - 1, Math.max(0, x + dx));
                        const ny = Math.min(H - 1, Math.max(0, y + dy));
                        acc += m[ny * W + nx]; n++;
                    }
                }
                e[y * W + x] = acc / n;
            }
        }
        m = e;
    }
    return m;
}

/* 明黄角色掩码 bbox（与 process-pose-frames.js 同逻辑） */
function petBBox(img)
{
    const d = img.bitmap.data;
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    /* 背景参考色 = 四角 8x8 均值。主图背景已由 make-skin-main.py 拉平为
     * 纯色（default=F7EBDE），通用距离判定替代旧"黄色角色"硬编码
     * （旧判定 R>190&&G>150&&B<140 对紫色星云猫失效，真机换装 12-28 教训）。 */
    let sr = 0, sg = 0, sb = 0, sn = 0;
    const corners = [[0, 0], [W - 8, 0], [0, H - 8], [W - 8, H - 8]];
    for (let ci = 0; ci < corners.length; ci++)
    {
        const cx0 = corners[ci][0], cy0 = corners[ci][1];
        for (let y = cy0; y < cy0 + 8; y++)
        {
            for (let x = cx0; x < cx0 + 8; x++)
            {
                const p = (y * W + x) * 4;
                sr += d[p]; sg += d[p + 1]; sb += d[p + 2]; sn++;
            }
        }
    }
    const BR = sr / sn, BG = sg / sn, BB = sb / sn;
    let minX = W, minY = H, maxX = -1, maxY = -1;
    for (let y = 0; y < H; y++)
    {
        for (let x = 0; x < W; x++)
        {
            const p = (y * W + x) * 4;
            const R = d[p], G = d[p + 1], B = d[p + 2];
            const dist = Math.sqrt((R - BR) * (R - BR) + (G - BG) * (G - BG) +
                                   (B - BB) * (B - BB));
            if (dist > 50)
            {
                if (x < minX) minX = x;
                if (x > maxX) maxX = x;
                if (y < minY) minY = y;
                if (y > maxY) maxY = y;
            }
        }
    }
    if (maxX < 0)
    {
        return null;
    }
    return { minX, minY, maxX, maxY };
}

/* 在副本上生成位移帧：掩码内主体位移 (dx 右移, dy 上移)，掩码外零改动。
 * dy 支持半像素（0.5 步进）：垂直双线性插值 dst=(1-f)·src(y+n)+f·src(y+n+1)。
 * 注意（12-15 重影教训）：半像素 = 上下两行 50% 混合，卡通描边会重影，
 * 常规序列只用整数 dy；插值能力保留仅作实验用途。
 * 每（帧, 像素）独立取自主图，避免多次位移的误差累积。
 * dx 支持（12-28 换装 spin 帧）：正=内容右移（取左侧源像素），整数。 */
async function makeShiftFrame(mainImg, mask, dy, outPath, dx)
{
    const img = mainImg.clone();
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    const dxInt = (typeof dx === 'number' && Number.isFinite(dx)) ?
                  Math.round(dx) : 0;

    const whole = Math.floor(dy);
    const frac = dy - whole;
    if (H <= whole + 1)
    {
        console.error(`FAIL: 高度不足以位移 ${dy}px`);
        process.exit(1);
    }

    /* 掩码位移：全帧位移值按主体掩码混合——掩码内只有宠物动，
     * 掩码外（背景/装饰/雪地）逐像素保持主图原样，零漂移。 */
    const d = img.bitmap.data;
    for (let y = 0; y < H; y++)
    {
        for (let x = 0; x < W; x++)
        {
            const p = (y * W + x) * 4;
            const sx = Math.max(0, Math.min(x - dxInt, W - 1));
            const a = (Math.min(y + whole, H - 1) * W + sx) * 4;
            const b = (Math.min(y + whole + 1, H - 1) * W + sx) * 4;
            const mv = mask[y * W + x];
            if (mv <= 0)
            {
                continue; /* 背景区：主图原样 */
            }
            for (let c = 0; c < 3; c++)
            {
                const shifted = d[a + c] * (1 - frac) + d[b + c] * frac;
                d[p + c] = Math.round(shifted * mv + d[p + c] * (1 - mv));
            }
        }
    }

    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    img.quality(90);
    await img.writeAsync(outPath);
    console.log(`OK: ${outPath} (上移 ${dy}px${frac > 0 ? '，含' + frac + ' 亚像素混合（实验）' : ''})`);
}

async function main()
{
    const skin = process.argv[2] || 'default';
    const dyArg = process.argv[3];

    const mainPath = path.join(REPO, 'assets', 'skins', `skin_${skin}.jpg`);
    const mainImg = await Jimp.read(mainPath);
    const box = petBBox(mainImg);
    if (!box)
    {
        console.error('FAIL: 主图未检出角色 bbox');
        process.exit(1);
    }
    const mask = buildPetMask(mainImg, box);
    let maskSum = 0;
    for (let i = 0; i < mask.length; i++) maskSum += mask[i];
    if (maskSum < mask.length * 0.02)
    {
        console.error('FAIL: 主体掩码过小（flood 背景反选失败），检查主图背景');
        process.exit(1);
    }

    if (dyArg !== undefined)
    {
        /* 单帧模式（兼容旧用法）：node make-breathe-frame.js <skin> <dy> [dx] [out] */
        const dy = parseInt(dyArg, 10);
        if (!Number.isInteger(dy) || dy <= 0)
        {
            console.error('FAIL: dy 必须为正整数');
            process.exit(1);
        }
        const dxArg = process.argv[4];
        const dx = dxArg !== undefined ? parseInt(dxArg, 10) : 0;
        const outPath = process.argv[5] !== undefined
            ? path.resolve(REPO, process.argv[5])
            : path.join(REPO, 'assets', 'poses', skin, 'breathe_2.jpg');
        await makeShiftFrame(mainImg, mask, dy, outPath, dx);
        return;
    }

    /* 渐变模式：输出 breathe_2..12（1,2,3,3,3,2,1,0,0,0,0 px） */
    const outDir = path.join(REPO, 'assets', 'poses', skin);
    for (let i = 0; i < GRADIENT_DY.length; i++)
    {
        const dy = GRADIENT_DY[i];
        const outPath = path.join(outDir, `breathe_${i + 2}.jpg`);
        if (dy === 0)
        {
            /* 停留帧 = 主图字节复制：gen-pose-rgb565.py 按字节指纹复用
             * 主图 dsc，零闪存成本，且与主图/循环衔接逐位一致。 */
            fs.copyFileSync(mainPath, outPath);
            console.log(`OK: ${outPath} (0px，主图字节复制)`);
            continue;
        }
        await makeShiftFrame(mainImg, mask, dy, outPath);
    }
    console.log(`OK: 渐变呼吸序列 ${GRADIENT_DY.length} 帧（帧1=主图 0px 由管线复制）`);
}

main().catch((e) => { console.error(e); process.exit(1); });
