#!/usr/bin/env node
/*
 * 转圈出场帧生成（程序化，零 AI 风险）。
 *
 * 用途：换肤出场动画——换肤成功后主页舞台创建时，宠物蹦跳着转一个小圈
 * 出场（ui_anim_enter_stage 路径），替代平静呼吸启动，仪式感拉满。
 * 场景选择理由：换肤是低频操作，出场动画不会高频骚扰；且不需要扩展
 * 单击/双击手势判别器。
 *
 * 原理：角色 bbox 区域沿圆周轨迹整像素平移（R=9px，8 步 45°），
 * 区域外背景零改动；区域外扩（±12/30/8，同 make-breathe-frame.js）
 * 覆盖平移半径，角色不会被区域边裁切。源坐标越界时 clamp（背景
 * 渐变光晕下痕迹轻微）。
 *
 * 输出：assets/poses/<skin>/spin_1..8.jpg（8 帧一圈，110ms/帧）。
 * spin_1 = 主图右移位（θ=0°），逆时针旋转（屏幕 y 向下，dy 取负 sin）。
 *
 * 用法：NODE_PATH=.tooling/node_modules node scripts/make-spin-frames.js [skin]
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
    console.error('缺少依赖：NODE_PATH=.tooling/node_modules 运行');
    process.exit(1);
}

const REPO = path.resolve(__dirname, '..');
const STEPS = 8;
const RADIUS = 9;

/* 明黄角色掩码 bbox（与 make-breathe-frame.js 同逻辑） */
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

/* 主图角色区域平移 (dx, dy) 的帧：区域内新(x,y)=主图(x-dx,y-dy)，
 * 越界 clamp（背景延伸填补）；区域外保持主图原样。 */
async function makeSpinFrame(mainImg, box, dx, dy, outPath)
{
    const img = mainImg.clone();
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    const src = mainImg.bitmap.data;
    const d = img.bitmap.data;

    const x0 = Math.max(0, box.minX - 12);
    const x1 = Math.min(W - 1, box.maxX + 12);
    const y0 = Math.max(0, box.minY - 30);
    const y1 = Math.min(H - 1, box.maxY + 8);

    for (let y = y0; y <= y1; y++)
    {
        for (let x = x0; x <= x1; x++)
        {
            const sx = Math.min(Math.max(x - dx, 0), W - 1);
            const sy = Math.min(Math.max(y - dy, 0), H - 1);
            const p = (y * W + x) * 4;
            const q = (sy * W + sx) * 4;
            d[p] = src[q];
            d[p + 1] = src[q + 1];
            d[p + 2] = src[q + 2];
        }
    }

    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    img.quality(90);
    await img.writeAsync(outPath);
    console.log(`OK: ${outPath} (平移 dx=${dx}, dy=${dy})`);
}

async function main()
{
    const skin = process.argv[2] || 'default';
    const mainPath = path.join(REPO, 'assets', 'skins', `skin_${skin}.jpg`);
    const mainImg = await Jimp.read(mainPath);
    const box = petBBox(mainImg);
    if (!box)
    {
        console.error('FAIL: 主图未检出角色 bbox');
        process.exit(1);
    }

    for (let i = 0; i < STEPS; i++)
    {
        const theta = (i / STEPS) * 2 * Math.PI;
        const dx = Math.round(RADIUS * Math.cos(theta));
        const dy = -Math.round(RADIUS * Math.sin(theta));
        const outPath = path.join(REPO, 'assets', 'poses', skin, `spin_${i + 1}.jpg`);
        await makeSpinFrame(mainImg, box, dx, dy, outPath);
    }
    console.log(`OK: 转圈 ${STEPS} 帧（R=${RADIUS}px 逆时针）`);
}

main().catch((e) => { console.error(e); process.exit(1); });
