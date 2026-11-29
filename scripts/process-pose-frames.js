#!/usr/bin/env node
/*
 * 姿态帧裁切脚本（示范帧一次性入库用，量产帧走 Seedream 管线时复用逻辑）。
 *
 * 输入：assets/poses_raw/ 下的 1024x1024 PNG（AI 生图产物，底部带水印区）
 * 处理：中心裁 5:4（同 process-skin-assets.js，裁掉底部水印）→ 缩放 220x176 → JPG q90
 * 输出：assets/poses/<skin>/<action>_<n>.jpg
 * 另：把主图 skin_<skin>.jpg 字节复制为各动作的 _1 帧（帧 1 = 静态基准帧），
 *     gen-pose-frames.js 检测到与主图字节一致时直接引用 ui_skin_img_full，
 *     不产生重复数据。
 *
 * 用法：node scripts/process-pose-frames.js <raw.png> <skin> <action> <n>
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
const SRC_SIZE = 1024;
const OUT_W = 220;
const OUT_H = 176;
const JPEG_QUALITY = 90;

/* 明黄角色掩码 bbox（黄色身体+闪电尾；米色背景 R-B 小不会误入）。
 * step 降采样加速：1024 全图步长 4 足够 bbox 精度。 */
async function petBBox(img, step)
{
    const d = img.bitmap.data;
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    let minX = W, minY = H, maxX = -1, maxY = -1;
    for (let y = 0; y < H; y += step)
    {
        for (let x = 0; x < W; x += step)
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
    return { cx: (minX + maxX) / 2, cy: (minY + maxY) / 2 };
}

async function main()
{
    const [rawPath, skin, action, n] = process.argv.slice(2);
    if (!rawPath || !skin || !action || !n)
    {
        console.error('用法: node scripts/process-pose-frames.js <raw.png> <skin> <action> <n>');
        process.exit(1);
    }
    const img = await Jimp.read(rawPath);

    /* 内容感知对齐裁切（11-29 真机反馈：独立裁切导致帧间角色跳位/膨胀）：
     * 5:4 窗口大小固定（帧间角色尺度一致），垂直位置按该帧角色 bbox 定位——
     * 使帧角色在成品中的落点与主图基准一致：切帧只有姿态变化、无位置跳动。
     * 水平全宽不裁；窗口上下限 clamp，bbox 检测失败回退中心裁切。 */
    const W = img.bitmap.width;
    const H = img.bitmap.height;
    const cropW = Math.min(W, SRC_SIZE);
    const cropH = Math.round(cropW * 4 / 5);
    let cropY = Math.round((H - cropH) / 2);
    const baseImg = await Jimp.read(path.join(REPO, 'assets', 'skins', `skin_${skin}.jpg`));
    const baseBox = await petBBox(baseImg, 1);
    const baseRatio = baseBox ? baseBox.cy / baseImg.bitmap.height : 0.5;
    const box = await petBBox(img, 4);
    if (box)
    {
        const raw = Math.round(box.cy - baseRatio * cropH);
        cropY = Math.max(0, Math.min(H - cropH, raw));
        if (raw !== cropY)
        {
            console.log(`WARN: 对齐窗口触界 (期望 ${raw} -> 实际 ${cropY})，角色可能贴边`);
        }
    }
    else
    {
        console.log('WARN: 未检出角色 bbox，回退中心裁切');
    }
    img.crop(0, cropY, cropW, cropH);
    img.resize(OUT_W, OUT_H);
    img.quality(JPEG_QUALITY);

    const outDir = path.join(REPO, 'assets', 'poses', skin);
    fs.mkdirSync(outDir, { recursive: true });
    const outPath = path.join(outDir, `${action}_${n}.jpg`);
    await img.writeAsync(outPath);
    console.log('OK:', outPath);

    /* 帧 1 = 主图字节复制（仅限以静坐基准帧开场的动作：呼吸/开心跳。
     * 跳舞/欢呼是连续循环动作，帧 1 有自己的舞姿/预备姿态，
     * 覆盖为主图会在循环播放中每圈插入一个静止坐姿。） */
    const BASE_FIRST = { breathe: true, happy: true };
    if (parseInt(n, 10) === 1 && BASE_FIRST[action])
    {
        const mainImg = path.join(REPO, 'assets', 'skins', `skin_${skin}.jpg`);
        if (fs.existsSync(mainImg))
        {
            fs.copyFileSync(mainImg, outPath);
            console.log('OK(帧1=主图复制):', outPath);
        }
    }
}

main().catch((e) => { console.error(e); process.exit(1); });
