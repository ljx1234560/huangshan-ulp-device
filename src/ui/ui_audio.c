#include "ui_audio.h"

#include "audio_server.h"
#include "ui_voice_data.h"
#include "pcm_playback.h"

#include <rtthread.h>

/* The worker owns the speaker. A new request replaces the pending clip. */
#define NO_CLIP 0xffU

static rt_thread_t s_thread;
static rt_mq_t s_mq;
static volatile uint8_t s_busy;
static volatile uint8_t s_stop_req;
static uint8_t s_pending = NO_CLIP;
static uint8_t s_wake_queued;

static void play_clip(uint8_t voice_id)
{
    const ui_voice_clip_t *clip = &ui_voice_table[voice_id];
    pcm_playback_result_t result;
    int rc = pcm_playback_run(clip->pcm, clip->bytes, &s_stop_req, &result);
    rt_kprintf("[voice] clip=%u bytes=%u result=%s\n", voice_id, result.bytes,
               rc == 0 ? "MANUAL_CONFIRM" : (s_stop_req ? "INTERRUPTED" : "FAIL"));
}

static void voice_thread_entry(void *param)
{
    uint8_t wake;
    (void)param;
    for (;;)
    {
        if (rt_mq_recv(s_mq, &wake, sizeof(wake), RT_WAITING_FOREVER) != RT_EOK)
            continue;
        rt_enter_critical();
        s_wake_queued = 0;
        uint8_t id = s_pending;
        s_pending = NO_CLIP;
        s_stop_req = 0;
        s_busy = id < UI_VOICE_COUNT;
        rt_exit_critical();
        if (s_busy)
        {
            play_clip(id);
            s_busy = 0;
        }
    }
}

/* ---- 对外接口（UI 线程调用） ---- */

void ui_audio_init(void)
{
    if (s_thread != NULL)
    {
        return;
    }
    s_mq = rt_mq_create("vpet_voice", sizeof(uint8_t), 1, RT_IPC_FLAG_FIFO);
    if (s_mq == NULL)
    {
        rt_kprintf("[voice] mq create FAIL\n");
        return;
    }
    s_thread = rt_thread_create("vpet_voice", voice_thread_entry, NULL,
                                4096, 22, 10);
    if (s_thread == NULL)
    {
        rt_mq_delete(s_mq);
        s_mq = NULL;
        rt_kprintf("[voice] thread create FAIL\n");
        return;
    }
    rt_thread_startup(s_thread);
    /* 现场展示音量：0-15 取中上档（audio_server_set_public_volume）。 */
    audio_server_set_public_volume(11U);
    rt_kprintf("[voice] init=PASS clips=%u\n", (unsigned)UI_VOICE_COUNT);
}

int ui_audio_play(uint8_t voice_id)
{
    if (s_mq == NULL || s_thread == NULL || voice_id >= UI_VOICE_COUNT)
    {
        return 0;
    }
    rt_enter_critical();
    /* Keep at most one wake-up queued, even during rapid taps. */
    if (!s_wake_queued && rt_mq_send(s_mq, &voice_id, sizeof(voice_id)) != RT_EOK)
    {
        rt_exit_critical();
        return 0;
    }
    s_wake_queued = 1;
    s_pending = voice_id;
    s_stop_req = 1U;
    rt_exit_critical();
    return 1;
}

void ui_audio_stop(void)
{
    rt_enter_critical();
    s_pending = NO_CLIP;
    s_stop_req = 1U;
    rt_exit_critical();
}

int ui_audio_busy(void)
{
    return (int)s_busy;
}
