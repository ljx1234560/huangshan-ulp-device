#!/usr/bin/env node
/*
 * 程序化呼吸帧生成（替代 AI 生图路线）。
 *
 * 背景：AI 图生图对"几乎不变"的指令控制力弱——生成吸气帧时角色膨胀/背景
 * 重绘，逐像素差异 16-17%，慢切下呈"膨胀闪变"（11-29 真机教训）。
 * 呼吸动作的本质只是"身体轻微上移"，程序化实现：主图角色 bbox 区域整体
 * 上移 dy 像素，区域外背景零改动——帧间差异仅角色位移，零风格漂移。
 *
 * 渐变模式（默认，11-29 割裂感修复；同日二阶段升级亚像素）：
 * 两帧硬切（正常↔上移3px）每 1.5s 跳变一次，无中间过渡，真机观感割裂。
 * 先改 6 帧整像素渐变，仍余 1px 台阶感；现 12 帧 0.5px 步进正弦序列
 * （垂直双线性插值），配合 ui_pose_durations 每帧停留（吸气 220ms
 * 呼气 280ms，3s 周期），像素级同源、零漂移、无台阶。
 * 帧 1 = 主图（0px，breathe_1 由 process-pose-frames.js 复制），
 * 本脚本输出 breathe_2..12（0.5,1,1.5,...,3,...,1,0.5 px）。
 * 每帧独立从主图出发，不做增量。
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

/* 渐变呼吸序列：帧 2..12 的上移量（px，支持 0.5 步进亚像素），帧 1 = 主图 0px。
 * 12 帧正弦采样 0→3→0，相邻最大差 0.5px（11-29 割裂感修复二阶段：
 * 整像素 1px 步进仍有台阶感，半像素双线性插值消除）。
 * 循环衔接 0.5px→0px 平滑；升程 220ms/帧呼气 280ms/帧共 3s。 */
const GRADIENT_DY = [0.5, 1, 1.5, 2, 2.5, 3, 2.5, 2, 1.5, 1, 0.5];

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
 * dy 支持半像素（0.5 步进）：垂直双线性插值 dst=(1-f)·src(y+n)+f·src(y+n+1)，
 * 纯亚像素位移无鬼影；整像素时退化为直接位移。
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

    const whole = Math.floor(dy);
    const frac = dy - whole;
    if (y1 - y0 + 1 <= whole + 1)
    {
        console.error(`FAIL: 区域高度不足以位移 ${dy}px`);
        process.exit(1);
    }

    /* 区域内容上移：新(x,y) = 旧(x, y+dy)。亚像素时按 y+whole 与 y+whole+1
     * 两行加权；y 超出 y1 时取主图延伸行，自然填补底部条带；
     * 区域外像素保持主图原样（背景零漂移）。 */
    const d = img.bitmap.data;
    const region = [];
    for (let y = y0; y <= y1; y++)
    {
        const row = [];
        for (let x = x0; x <= x1; x++)
        {
            const pA = (Math.min(y + whole, H - 1) * W + x) * 4;
            const pB = (Math.min(y + whole + 1, H - 1) * W + x) * 4;
            for (let c = 0; c < 4; c++)
            {
                row.push(d[pA + c] * (1 - frac) + d[pB + c] * frac);
            }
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
            d[p] = Math.round(row[q]);
            d[p + 1] = Math.round(row[q + 1]);
            d[p + 2] = Math.round(row[q + 2]);
            d[p + 3] = Math.round(row[q + 3]);
        }
    }

    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    img.quality(90);
    await img.writeAsync(outPath);
    console.log(`OK: ${outPath} (上移 ${dy}px${frac > 0 ? ' 亚像素插值' : ''})`);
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
