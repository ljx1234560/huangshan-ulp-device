#ifndef VELAPET_UI_TALK_H
#define VELAPET_UI_TALK_H

/*
 * 预设台词组合引擎（现场展示版，暂不接 AI）：
 * 每个触发场景绑定一组"动作 + 文本 + 语音"三件套，点击时同步触发，
 * 保证文字、语音和宠物动作配合自然（演示验收口径）。
 *
 * - 语音资产：assets/voices 经 scripts/gen-voice.py 生成（真实 TTS），
 *   编进固件为 16kHz mono s16 PCM C 数组（ui_voice_data.h）。
 * - 文本与语音同源：chat_* 五条的文本与 ui_chat.c 离线降级回复共用
 *   本表（offline_lines 已删除），由 scripts/test-talk-audio.js 校验
 *   本表文本与 gen-voice.py LINES 逐字一致，防漂移。
 * - 组内轮转：每组多句时按"随机起点 + 顺序轮转"取句，n 次点击内
 *   覆盖全组且不连续重复，展示时不冷场。
 */

#include "ui_pose_frame.h"
#include "ui_voice_data.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum
{
    UI_TALK_SCENE_TAP = 0,        /* 主页单击：夸夸互动 */
    UI_TALK_SCENE_DANCE,          /* 主页双击：跳舞 */
    UI_TALK_SCENE_CHEER,          /* 主页长按：鼓励欢呼 */
    UI_TALK_SCENE_CHAT_GREETING,  /* 对话页离线回复：打招呼 */
    UI_TALK_SCENE_CHAT_CHEER,     /* 对话页离线回复：加油 */
    UI_TALK_SCENE_CHAT_TASK,      /* 对话页离线回复：任务 */
    UI_TALK_SCENE_CHAT_LEVEL,     /* 对话页离线回复：等级 */
    UI_TALK_SCENE_CHAT_CUSTOM,    /* 对话页离线回复：自由文本 */
    UI_TALK_SCENE_COUNT
} ui_talk_scene_t;

/* 一句预设台词：配套动作（对话页迷你宠物播放用；主页走 ui_anim_* 封装）、
 * 动作轮数、气泡文本、语音资产下标（UI_VOICE_*）。 */
typedef struct
{
    ui_pose_action_t action;
    uint8_t loops;
    const char *text;
    uint8_t voice;
} ui_talk_line_t;

/* 取该场景的下一句（组内随机起点 + 顺序轮转，避免连续重复）。
 * scene 非法时返回 NULL。 */
const ui_talk_line_t *ui_talk_next(ui_talk_scene_t scene);

#ifdef __cplusplus
}
#endif

#endif
