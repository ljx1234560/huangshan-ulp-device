#!/usr/bin/env node
/* 播放器 per-frame duration 逻辑 1:1 等价测试（与 ui_frame_seq.c 对齐）。
 * 断言：呼吸 3s 周期、循环衔接、节奏表取值/回退、play 校验、动作总时长。 */
'use strict';
const fs = require('fs');
const path = require('path');

let pass = 0, fail = 0;
function ok(cond, name) {
    if (cond) { pass++; console.log('  PASS', name); }
    else { fail++; console.log('  FAIL', name); }
}

/* ---- 1:1 翻译 slot_frame_ms（ui_frame_seq.c） ---- */
function slotFrameMs(slot, index) {
    if (slot.durations != null && index < slot.count) {
        const ms = slot.durations[index];
        if (ms !== 0) return ms;
    }
    return slot.frameMs;
}

/* 1:1 翻译 play 校验（ui_frame_seq.c） */
function playValid(cfg) {
    return cfg.frames != null && cfg.count > 0 && cfg.loops !== 0 &&
        (cfg.frameMs !== 0 || cfg.durations != null);
}

/* 模拟播放：返回 {frames: 显示序列, total: 总时长} */
function simulate(cfg) {
    if (!playValid(cfg)) return null;
    let index = 0, loopsLeft = cfg.loops < 0 ? -1 : cfg.loops;
    const shown = [0];
    let total = slotFrameMs({ durations: cfg.durations, frameMs: cfg.frameMs, count: cfg.count }, 0);
    let guard = 0;
    while (guard++ < 10000) {
        index = (index + 1) % cfg.count;
        if (index === 0 && loopsLeft >= 0) {
            loopsLeft -= 1;
            if (loopsLeft === 0) return { frames: shown, total };
        }
        shown.push(index);
        total += slotFrameMs({ durations: cfg.durations, frameMs: cfg.frameMs, count: cfg.count }, index);
    }
    throw new Error('guard overflow');
}

/* ---- ui_pose_frame.c 节奏表（g_durations default 行） ---- */
const DUR = {
    breathe: [220, 220, 220, 220, 220, 220, 280, 280, 280, 280, 280, 280],
    happy:   [180, 120],
    dance:   [80, 60, 80, 60, 80, 60, 80, 60, 80, 60, 80, 60],
    cheer:   [200, 90, 140],
    spin:    null, /* 无节奏表：统一 110ms 回退路径 */
};

/* ---- 呼吸（无限循环取 1 圈窗口模拟 8 圈检查周期稳定性） ---- */
console.log('呼吸 12 帧整像素渐变+屏息节奏：');
{
    const cfg = { frames: Array(12), durations: DUR.breathe, count: 12, frameMs: 250, loops: -1 };
    ok(playValid(cfg), 'play 校验：durations 有值即使 frameMs=0 也接受');
    const circ = DUR.breathe.reduce((a, b) => a + b, 0);
    ok(circ === 3000, `周期 = ${circ}ms（3s，对齐整图版）`);
    ok(DUR.breathe.length === 12, '节奏表长度 = 帧数');
    ok(DUR.breathe.slice(0, 6).every(m => m === 220) && DUR.breathe.slice(6).every(m => m === 280),
        '吸气 220ms x6 = 1.32s，呼气 280ms x6 = 1.68s');
}

console.log('节奏回退：');
{
    const slotNull = { durations: null, frameMs: 100, count: 6 };
    ok(slotFrameMs(slotNull, 3) === 100, 'durations=NULL 回退统一 frame_ms');
    const slotZero = { durations: [0, 80], frameMs: 120, count: 2 };
    ok(slotFrameMs(slotZero, 0) === 120 && slotFrameMs(slotZero, 1) === 80,
        '表项 0 回退统一时长，非 0 项生效');
    ok(!playValid({ frames: [1], count: 1, frameMs: 0, durations: null, loops: 1 }),
        'frameMs=0 且无 durations 拒绝');
}

console.log('动作总时长（真机节奏预算）：');
{
    const dance = simulate({ frames: Array(12), durations: DUR.dance, count: 12, frameMs: 70, loops: 3 });
    ok(dance.total === 2520, `跳舞 3 圈 = ${dance.total}ms（2.52s，12 帧 K80/M60）`);
    ok(dance.frames.length === 36, `跳舞显示 ${dance.frames.length} 帧次`);
    const happy = simulate({ frames: Array(2), durations: DUR.happy, count: 2, frameMs: 150, loops: 2 });
    ok(happy.total === 600, `开心 2 轮 = ${happy.total}ms`);
    const cheer = simulate({ frames: Array(3), durations: DUR.cheer, count: 3, frameMs: 145, loops: 3 });
    ok(cheer.total === 1290, `欢呼 3 轮 = ${cheer.total}ms`);
    const spin = simulate({ frames: Array(8), durations: null, count: 8, frameMs: 110, loops: 2 });
    ok(spin.total === 1760, `转圈 2 圈 = ${spin.total}ms（统一时长回退路径）`);
}

console.log('素材与帧表一致性：');
{
    const gen = fs.readFileSync(path.join(__dirname, '..', 'src', 'ui', 'assets', 'ui_pose_img_data.c'), 'utf8');
    /* breathe/happy 帧 1 = 主图 dsc 复用（BASE_FIRST），无独立数据是预期；
     * dance/cheer 帧 1 有独立数据（循环动作不以静坐开场）。
     * 12-15 双杀定稿：breathe 帧 9-12 = dy=0 停留帧（主图字节复制 ->
     * 主图 dsc 复用）；dance 12 帧全部独立——6 AI 关键帧 + 6 AI 真中间帧
     * （blend 补间已废：50% 叠加 = 真机重影，中间帧改由双参考图生图生成）。 */
    const INDEPENDENT = {
        breathe: [2, 3, 4, 5, 6, 7, 8], /* 1 与 9-12 主图复用 */
        happy:   [2],
        dance:   [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        cheer:   [1, 2, 3],
        spin:    [1, 2, 3, 4, 5, 6, 7, 8],
    };
    for (const [action, ids] of Object.entries(INDEPENDENT)) {
        for (const i of ids) {
            ok(gen.includes(`ui_pose_default_${action}_${i}`),
                `default/${action} 帧 ${i} 数据存在`);
        }
    }
    /* 主图复用帧不得有独立数据（词边界 (?![0-9]) 防前缀误伤） */
    for (const [action, i] of [['breathe', 1], ['breathe', 9], ['breathe', 12], ['happy', 1]]) {
        ok(!new RegExp(`ui_pose_default_${action}_${i}(?![0-9])`).test(gen),
            `default/${action} 帧 ${i} 主图复用无独立数据`);
    }
    /* AI 中间帧 2/4/6/8/10/12 必须存在（不得回退到无中间帧的 6 帧硬切） */
    for (const i of [2, 4, 6, 8, 10, 12]) {
        ok(new RegExp(`ui_pose_default_dance_${i}(?![0-9])`).test(gen),
            `default/dance AI 中间帧 ${i} 存在`);
    }
    /* count_table 与帧数一致 */
    ok(gen.includes('12U, /* default/breathe */'), 'breathe count = 12');
    ok(gen.includes('12U, /* default/dance */'), 'dance count = 12');
    /* 帧 1 = 主图 dsc 复用（breathe/happy），不产生重复数据 */
    ok(gen.includes('{ &ui_skin_img_full[0] /* 主图复用 */, &ui_pose_default_breathe_2'),
        'breathe 帧 1 引用主图 dsc');
    ok(gen.includes('{ &ui_pose_default_dance_1'), 'dance 帧 1 独立数据（循环动作）');
}

console.log(`\n结果: ${pass} 过 / ${fail} 挂`);
process.exit(fail ? 1 : 0);
