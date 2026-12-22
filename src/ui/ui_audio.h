#ifndef VELAPET_UI_AUDIO_H
#define VELAPET_UI_AUDIO_H

/*
 * 语音播放封装：SiFli Audio Server 客户端（audio_open/audio_write/audio_close），
 * 与 SDK 官方 audio_test_api.c 同路径——PCM 流直喂 codec，无文件系统、
 * 无解码器依赖（资产为 16kHz mono s16 C 数组，ui_voice_data.h）。
 *
 * 线程模型：独立播放线程消费播放请求（消息队列 1~2 深度，取最新请求），
 * UI 线程只做投递，零阻塞；点击可打断当前播放（最新请求胜出）。
 *
 * 真机依赖（menuconfig，组员1 验证清单）：
 *   - AUDIO 使能 + AUDIO_USING_MANAGER（audio server）；
 *   - audio_server.h / audio_types.h 的枚举/回调名以 SDK 官方
 *     middleware/audio/audio_local_music/audio_test_api.c 为准；
 *   - 若 audio_server_set_public_volume 未编入，可注释（音量走默认）。
 */

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* 启动播放线程（幂等；velapet_ui_init 调用一次）。 */
void ui_audio_init(void);

/* 异步播放 ui_voice_table[voice_id]；新请求打断当前播放。
 * 返回 1=已受理，0=线程未就绪/下标非法。 */
int ui_audio_play(uint8_t voice_id);

/* 停止当前播放（异步，无当前播放时为无害空操作）。 */
void ui_audio_stop(void);

/* 1 = 正在播放 */
int ui_audio_busy(void);

#ifdef __cplusplus
}
#endif

#endif
