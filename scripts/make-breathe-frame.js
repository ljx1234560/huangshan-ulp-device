#!/usr/bin/env node
/*
 * 程序化呼吸帧生成（替代 AI 生图路线）。
 *
 * 背景：AI 图生图对"几乎不变"的指令控制力弱——生成吸气帧时角色膨胀/背景
 * 重绘，逐像素差异 16-17%，1500ms 慢切下呈"膨胀闪变"（11-29 真机教训）。
 * 呼吸动作的本质只是"身体轻微上移"，程序化实现：主图角色 bbox 区域整体
 * 上移 dy 像素，区域外背景零改动——帧间差异仅角色位移，零风格漂移。
 *
 * 区域取黄色角色 bbox 外扩安全边（上 +30 盖深棕耳尖、左右 +12、下 +8 盖阴影），
 * 边缘须落在背景光晕内否则断裂。dy 默认 3（成品高的 ~1.7%，细微自然）。
 *
 * 用法：node scripts/make-breathe-frame.js [skin] [dy]
 * 输出：assets/poses/<skin>/breathe_2.jpg（breathe_1 = 主图，管线自动复制）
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

async function main()
{
    const skin = process.argv[2] || 'default';
    const dy = parseInt(process.argv[3] || '3', 10);

    const mainPath = path.join(REPO, 'assets', 'skins', `skin_${skin}.jpg`);
    const outPath = path.join(REPO, 'assets', 'poses', skin, 'breathe_2.jpg');
    const img = await Jimp.read(mainPath);
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    const box = petBBox(img);
    if (!box)
    {
        console.error('FAIL: 主图未检出角色 bbox');
        process.exit(1);
    }

    /* 安全区域：外扩包住深棕耳尖与脚下阴影，边缘必须落在背景内 */
    const x0 = Math.max(0, box.minX - 12);
    const x1 = Math.min(W - 1, box.maxX + 12);
    const y0 = Math.max(0, box.minY - 30);
    const y1 = Math.min(H - 1, box.maxY + 8);
    if (y1 - y0 + 1 <= dy)
    {
        console.error('FAIL: 区域高度不足');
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
    console.log(`OK: ${outPath} (区域 [${x0},${y0}]-[${x1},${y1}] 上移 ${dy}px)`);
}

main().catch((e) => { console.error(e); process.exit(1); });
