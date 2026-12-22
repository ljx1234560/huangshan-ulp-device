/* 自动生成：scripts/gen-voice.py，勿手改。
 * 预设语音资产：16kHz mono s16 小端 PCM，SiFli audio_server 客户端
 * 直喂 codec（ui_audio.c）；台词见脚本 LINES，真机无解码/文件系统依赖。
 */
#ifndef VELAPET_UI_VOICE_DATA_H
#define VELAPET_UI_VOICE_DATA_H

#include <stdint.h>

typedef struct
{
    const uint8_t *pcm; /* s16 小端样本字节流 */
    uint32_t bytes;     /* 字节数（样本数 = bytes / 2） */
} ui_voice_clip_t;

#define UI_VOICE_COUNT 13U

/* 下标与 ui_voice_id_t（src/ui/ui_talk.h）一致 */
#define UI_VOICE_TOUCH_1 0U
#define UI_VOICE_TOUCH_2 1U
#define UI_VOICE_TOUCH_3 2U
#define UI_VOICE_DANCE_1 3U
#define UI_VOICE_DANCE_2 4U
#define UI_VOICE_CHEER_1 5U
#define UI_VOICE_CHEER_2 6U
#define UI_VOICE_CHEER_3 7U
#define UI_VOICE_CHAT_GREETING 8U
#define UI_VOICE_CHAT_CHEER 9U
#define UI_VOICE_CHAT_TASK 10U
#define UI_VOICE_CHAT_LEVEL 11U
#define UI_VOICE_CHAT_CUSTOM 12U

/* 语音片段表：下标即 UI_VOICE_* */
extern const ui_voice_clip_t ui_voice_table[UI_VOICE_COUNT];

#endif
