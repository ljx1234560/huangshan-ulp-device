#!/usr/bin/env node
/*
 * 预设台词三件套一致性测试：
 *   1) ui_talk.c 台词文本 == gen-voice.py LINES（语音按台词合成，文字语音
 *      不同文即翻车——对话模块"文字语音配合自然"的验收底线）
 *   2) ui_talk.c voice 字段 == ui_voice_data.h 宏且 < UI_VOICE_COUNT
 *   3) ui_voice_data.c 描述表 bytes == 数组实际字节数
 *   4) 场景结构：主页 tap/dance/cheer 组帧数 >=1，语音互不重复
 */
const fs = require('fs');
const path = require('path');

let passed = 0, failed = 0;
function ok(cond, msg) {
    if (cond) { passed++; console.log('  PASS ' + msg); }
    else { failed++; console.log('  FAIL ' + msg); }
}

const ROOT = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');

/* ---- 1. gen-voice.py LINES ---- */
const genSrc = read('scripts/gen-voice.py');
const lines = {};
{
    const re = /\("([a-z_0-9]+)",\s*"([^"]+)"\)/g;
    let m;
    while ((m = re.exec(genSrc)) !== null) lines[m[1]] = m[2];
}
ok(Object.keys(lines).length === 13, `gen-voice LINES 共 ${Object.keys(lines).length} 条（应 13）`);

/* ---- 2. ui_talk.c 场景表 ---- */
const talkSrc = read('src/ui/ui_talk.c');
const talkClips = [];
{
    /* 每条 {ACTION, loops, "文本", UI_VOICE_X} */
    const re = /\{UI_POSE_[A-Z]+,\s*\d+U,\s*"([^"]+)",\s*UI_VOICE_([A-Z_0-9]+)\}/g;
    let m;
    while ((m = re.exec(talkSrc)) !== null) talkClips.push({ text: m[1], voice: m[2] });
}
ok(talkClips.length === 13, `ui_talk 共 ${talkClips.length} 句（应 13）`);

/* 文本逐字比对（voice 宏名 -> gen-voice id：UI_VOICE_TOUCH_1 -> touch_1） */
for (const clip of talkClips) {
    const id = clip.voice.replace(/^UI_VOICE_/, '').toLowerCase();
    ok(lines[id] === clip.text,
        `台词同文 ${id}: "${clip.text.slice(0, 14)}…"`);
}

/* ---- 3. ui_voice_data.h 宏与表 ---- */
const voiceH = read('src/ui/assets/ui_voice_data.h');
{
    const count = /#define UI_VOICE_COUNT (\d+)U/.exec(voiceH);
    ok(count && +count[1] === 13, `UI_VOICE_COUNT = ${count && count[1]}（应 13）`);
    for (const clip of talkClips) {
        ok(voiceH.includes(`#define UI_VOICE_${clip.voice} `),
            `宏存在 UI_VOICE_${clip.voice}`);
    }
}

/* ---- 4. ui_voice_data.c 表 bytes 与数组字节数一致 ---- */
const voiceC = read('src/ui/assets/ui_voice_data.c');
{
    /* 数组名 -> 数组元素字节数（0x 项数） */
    const arrays = {};
    {
        const re = /static const uint8_t (ui_voice_[a-z_0-9]+)\[\] = \{\n([\s\S]*?)\n\};/g;
        let m;
        while ((m = re.exec(voiceC)) !== null) {
            arrays[m[1]] = (m[2].match(/0x[0-9A-F]{2}/g) || []).length;
        }
    }
    ok(Object.keys(arrays).length === 13, `数组 ${Object.keys(arrays).length} 个（应 13）`);
    /* 表项 { ui_voice_xxx_pcm, 1234U } */
    const tableRe = /\{\s*(ui_voice_[a-z_0-9]+),\s*(\d+)U\s*\}/g;
    let m, total = 0, checked = 0;
    while ((m = tableRe.exec(voiceC)) !== null) {
        const declared = +m[2];
        const actual = arrays[m[1]];
        if (actual === undefined) { ok(false, `${m[1]} 表项缺数组`); continue; }
        ok(declared === actual, `${m[1]} bytes ${declared} == 数组 ${actual}`);
        total += declared; checked++;
    }
    ok(checked === 13, `表项 ${checked} 个（应 13）`);
    console.log(`  PCM 总量: ${(total / 1024).toFixed(0)}KB（16kHz s16 ≈ ${(total / 32000).toFixed(1)}s）`);
}

/* ---- 5. 场景结构：组帧数与语音唯一性 ---- */
{
    const groups = { tap: 0, dance: 0, cheer: 0, chat: 0 };
    const voices = new Set();
    for (const clip of talkClips) {
        voices.add(clip.voice);
        if (/TOUCH_/.test(clip.voice)) groups.tap++;
        else if (/DANCE_/.test(clip.voice)) groups.dance++;
        else if (/CHEER_\d/.test(clip.voice)) groups.cheer++;
        else groups.chat++;
    }
    ok(groups.tap === 3 && groups.dance === 2 && groups.cheer === 3 && groups.chat === 5,
        `场景结构 tap${groups.tap}/dance${groups.dance}/cheer${groups.cheer}/chat${groups.chat}（应 3/2/3/5）`);
    ok(voices.size === 13, `语音引用唯一 ${voices.size}/13`);
}

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
