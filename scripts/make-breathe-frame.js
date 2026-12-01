#!/usr/bin/env node
/*
 * 程序化呼吸帧生成（替代 AI 生图路线）。
 *
 * 背景：AI 图生图对"几乎不变"的指令控制力弱——生成吸气帧时角色膨胀/背景
 * 重绘，逐像素差异 16-17%，慢切下呈"膨胀闪变"（11-29 真机教训）。
 * 呼吸动作的本质只是"身体轻微上移"，程序化实现：主图角色 bbox 区域整体
 * 上移 dy 像素，区域外背景零改动——帧间差异仅角色位移，零风格漂移。
 *
 * 渐变模式（默认，11-29 割裂感修复）：两帧硬切（正常↔上移3px）每 1.5s 跳变
 * 一次，无中间过渡，真机观感割裂。改为 6 帧渐变序列 0→1→2→3→2→1 px，
 * 配合 ui_pose_durations 每帧停留（吸气快呼气慢，3s 周期），像素级同源、
 * 零漂移。帧 1 = 主图（0px，breathe_1 由 process-pose-frames.js 复制），
 * 本脚本输出 breathe_2..6（1/2/3/2/1 px）。每帧独立从主图出发，不做增量。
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

/* 渐变呼吸序列：帧 2..6 的上移量（px），帧 1 = 主图 0px。
 * 上升快（吸气）下降慢（呼气），循环衔接 1px→0px 无跳变。 */
const GRADIENT_DY = [1, 2, 3, 2, 1];

/* 明黄角色掩码 bbox（与 process-pose-frames.js 同逻辑） */
function petBBox(img)
{
    const d = img.bitmap.data;
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    let minX = W, minY = H, maxX = -1, maxY = -1;
    for (let y = 0; y < H; y++)
    {
        for (let x = 0; x < W; x++)
        {
            const p = (y * W + x) * 4;
            const R = d[p], G = d[p + 1], B = d[p + 2];
            if (R > 190 && G > 150 && B < 140 && (R - B) > 80)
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

/* 在副本上生成上移 dy 的帧：区域内容上移，区域外零改动。
 * 每（帧, 像素）独立取自主图，避免多次位移的误差累积。 */
async function makeShiftFrame(mainImg, box, dy, outPath)
{
    const img = mainImg.clone();
    const W = img.bitmap.width;
    const H = img.bitmap.height;

    /* 安全区域：外扩包住深棕耳尖与脚下阴影，边缘必须落在背景内 */
    const x0 = Math.max(0, box.minX - 12);
    const x1 = Math.min(W - 1, box.maxX + 12);
    const y0 = Math.max(0, box.minY - 30);
    const y1 = Math.min(H - 1, box.maxY + 8);
    if (y1 - y0 + 1 <= dy)
    {
        console.error(`FAIL: 区域高度不足以位移 ${dy}px`);
        process.exit(1);
    }

    /* 区域内容上移：新(x,y) = 旧(x, y+dy)，y 超出 y1 时取主图(y+dy) 即区域下方背景，
     * 自然填补底部条带；区域外像素保持主图原样（背景零漂移）。 */
    const d = img.bitmap.data;
    const region = [];
    for (let y = y0; y <= y1; y++)
    {
        const row = [];
        for (let x = x0; x <= x1; x++)
        {
            const srcY = y + dy;
            const p = (Math.min(srcY, H - 1) * W + x) * 4;
            row.push(d[p], d[p + 1], d[p + 2], d[p + 3]);
        }
        region.push(row);
    }
    for (let y = y0; y <= y1; y++)
    {
        const row = region[y - y0];
        for (let x = x0; x <= x1; x++)
        {
            const p = (y * W + x) * 4;
            const q = (x - x0) * 4;
            d[p] = row[q];
            d[p + 1] = row[q + 1];
            d[p + 2] = row[q + 2];
            d[p + 3] = row[q + 3];
        }
    }

    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    img.quality(90);
    await img.writeAsync(outPath);
    console.log(`OK: ${outPath} (上移 ${dy}px)`);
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

    if (dyArg !== undefined)
    {
        /* 单帧模式（兼容旧用法） */
        const dy = parseInt(dyArg, 10);
        if (!Number.isInteger(dy) || dy <= 0)
        {
            console.error('FAIL: dy 必须为正整数');
            process.exit(1);
        }
        const outPath = path.join(REPO, 'assets', 'poses', skin, 'breathe_2.jpg');
        await makeShiftFrame(mainImg, box, dy, outPath);
        return;
    }

    /* 渐变模式：输出 breathe_2..6（1/2/3/2/1 px） */
    const outDir = path.join(REPO, 'assets', 'poses', skin);
    for (let i = 0; i < GRADIENT_DY.length; i++)
    {
        const dy = GRADIENT_DY[i];
        const outPath = path.join(outDir, `breathe_${i + 2}.jpg`);
        await makeShiftFrame(mainImg, box, dy, outPath);
    }
    console.log(`OK: 渐变呼吸序列 ${GRADIENT_DY.length} 帧（帧1=主图 0px 由管线复制）`);
}

main().catch((e) => { console.error(e); process.exit(1); });
