#!/usr/bin/env node
/*
 * 跳舞补间帧生成（程序化 blend，零 AI 风险）。
 *
 * 背景（12-01 量化）：AI 生成的 dance 6 关键帧相邻差异 24.6%~39.5%，
 * 100ms 均匀硬切下每个衔接都在"跳变"——不是个别衔接突变，是整条舞步
 * 全部跳变，"只补最差 2-3 个衔接"不成立，需全补间。
 *
 * 补间帧 = 相邻两关键帧的 bbox 区域内 cross-blend（0.5/0.5），区域外取
 * A 帧（背景零鬼影）。快速切换（40ms）下的半透明叠加观感即运动模糊/
 * 拉伸帧（smear），是动画工业处理快速动作的标准手法，非缺陷。
 *
 * 帧序（12 帧 = 6 关键 + 6 补间，环形闭合；文件名 = 播放序，gen 脚本按
 * 文件名数字排序即帧表播放序）：
 *   奇数位 dance_1,3,5,7,9,11  = K1..K6（AI 关键帧）
 *   偶数位 dance_2,4,6,8,10,12 = blend(K_i, K_i+1)，dance_12 = blend(K6, K1) 循环衔接
 * 播放序 1→2→...→12→1 无缝循环。
 * 节奏表（ui_pose_frame.c）：K 80ms 关键姿态停留 / T 40ms 快速带过，
 * 720ms/圈 x 3 圈 ~= 2.16s。
 *
 * blend 区域取 A/B 两帧 bbox 的并集外扩（跳舞姿态差异大，下蹲压缩/跳跃
 * 位移，单帧 bbox 不够覆盖），保证两个姿态的角色都落在混合区内。
 *
 * 用法：node scripts/make-dance-tweens.js [skin]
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
    console.error('缺少依赖：NODE_PATH=.tooling/node_modules node scripts/make-dance-tweens.js');
    process.exit(1);
}

const REPO = path.resolve(__dirname, '..');
const ALPHA = 0.5;
/* 播放序映射：奇数位 = 关键帧 K1..K6，偶数位 = 前后关键帧的补间。
 * (11,1) 为循环衔接（K6→K1）。 */
const KEYS = [1, 3, 5, 7, 9, 11];
const TWEENS = [[1, 3], [3, 5], [5, 7], [7, 9], [9, 11], [11, 1]]; /* 输出 = a+1 */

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

/* 并集区域（A/B bbox 外扩）：角色位移/压缩下两帧都落在混合区内 */
function unionBox(boxA, boxB, W, H)
{
    return {
        x0: Math.max(0, Math.min(boxA.minX, boxB.minX) - 12),
        x1: Math.min(W - 1, Math.max(boxA.maxX, boxB.maxX) + 12),
        y0: Math.max(0, Math.min(boxA.minY, boxB.minY) - 30),
        y1: Math.min(H - 1, Math.max(boxA.maxY, boxB.maxY) + 8),
    };
}

/* 补间帧：区域内 A*ALPHA + B*(1-ALPHA)，区域外 = A（背景零鬼影） */
async function makeTween(frameA, frameB, box, outPath)
{
    const img = frameA.clone();
    const W = img.bitmap.width;
    const dA = frameA.bitmap.data;
    const dB = frameB.bitmap.data;
    const d = img.bitmap.data;
    for (let y = box.y0; y <= box.y1; y++)
    {
        for (let x = box.x0; x <= box.x1; x++)
        {
            const p = (y * W + x) * 4;
            for (let c = 0; c < 3; c++)
            {
                d[p + c] = Math.round(dA[p + c] * ALPHA + dB[p + c] * (1 - ALPHA));
            }
        }
    }
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    img.quality(90);
    await img.writeAsync(outPath);
    console.log(`OK: ${outPath} (区域内 blend ${ALPHA}/${1 - ALPHA})`);
}

async function main()
{
    const skin = process.argv[2] || 'default';
    const frames = [];
    for (const n of KEYS)
    {
        const p = path.join(REPO, 'assets', 'poses', skin, `dance_${n}.jpg`);
        if (!fs.existsSync(p))
        {
            console.error(`FAIL: 缺少 ${p}，先跑 AI 关键帧管线`);
            process.exit(1);
        }
        frames.push(await Jimp.read(p));
    }
    const W = frames[0].bitmap.width;
    const H = frames[0].bitmap.height;

    for (let i = 0; i < TWEENS.length; i++)
    {
        const [a, b] = TWEENS[i];
        const ia = KEYS.indexOf(a);
        const ib = KEYS.indexOf(b);
        const frameA = frames[ia];
        const frameB = frames[ib];
        const boxA = petBBox(frameA);
        const boxB = petBBox(frameB);
        if (!boxA || !boxB)
        {
            console.error(`FAIL: dance_${a} 或 dance_${b} 未检出角色 bbox`);
            process.exit(1);
        }
        const box = unionBox(boxA, boxB, W, H);
        const outPath = path.join(REPO, 'assets', 'poses', skin, `dance_${a + 1}.jpg`);
        await makeTween(frameA, frameB, box, outPath);
        console.log(`  (dance_${a} -> dance_${b} 补间，输出 dance_${a + 1})`);
    }
    console.log(`OK: 补间 ${TWEENS.length} 帧，播放序 dance_1..12 环形闭合`);
}

main().catch((e) => { console.error(e); process.exit(1); });
