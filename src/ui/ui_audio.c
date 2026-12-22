#include "ui_audio.h"

#include "audio_server.h"
#include "audio_types.h"
#include "ui_voice_data.h"

#include <rtthread.h>

/*
 * 播放数据流（官方 audio_test_api.c 模式）：
 *   audio_open(AUDIO_TX) -> 预填一帧 -> server cache 回调（half/empty）
 *   -> audio_write 续喂 -> 播完置完成标志 -> audio_close。
 * 播放线程只负责 open/prefill/收尾，数据搬运由 server 回调驱动，
 * UI 线程全程零阻塞。
 */

#define VOICE_SAMPLE_RATE 16000U
#define VOICE_FEED_BYTES 2048U /* 单次喂入字节数 = server cache 尺寸 */

/* 播放状态（播放线程 + server 回调线程共享；均为单写者或原子粒度） */
static const uint8_t *s_pcm;   /* 当前片段字节流 */
static uint32_t s_total;       /* 总字节数 */
static uint32_t s_pos;         /* 已喂入位置 */
static volatile uint8_t s_done;   /* 1 = 全部喂完且等待播尽 */
static volatile uint8_t s_stop_req; /* 1 = 请求打断 */
static void *s_client;         /* audio_server 客户端句柄（不透明） */

static rt_thread_t s_thread;
static rt_mq_t s_mq;
static volatile uint8_t s_busy;

/* ---- server 回调：在 audio server 线程上下文执行 ---- */

static void feed_chunk(void)
{
    uint32_t remain;
    uint32_t chunk;

    if (s_client == NULL || s_pcm == NULL)
    {
        return;
    }
    remain = s_total - s_pos;
    if (remain == 0U)
    {
        s_done = 1U; /* 已全部喂入；server 播完缓存即自然结束 */
        return;
    }
    chunk = (remain > VOICE_FEED_BYTES) ? VOICE_FEED_BYTES : remain;
    if (audio_write(s_client, (uint8_t *)(s_pcm + s_pos), chunk) < 0)
    {
        s_done = 1U;
        return;
    }
    s_pos += chunk;
}

static int voice_cache_cb(audio_server_callback_cmt_t cmd,
                          void *callback_userdata, uint32_t reserved)
{
    (void)callback_userdata;
    (void)reserved;

    if (s_stop_req)
    {
        s_done = 1U; /* 打断：不再续喂，线程侧立即 close */
        return 0;
    }
    if (cmd == as_callback_cmd_cache_half_empty ||
        cmd == as_callback_cmd_cache_empty)
    {
        feed_chunk();
    }
    return 0;
}

/* ---- 播放线程 ---- */

static void play_clip(uint8_t voice_id)
{
    const ui_voice_clip_t *clip = &ui_voice_table[voice_id];
    audio_parameter_t pa = {0};

    if (clip->pcm == NULL || clip->bytes == 0U)
    {
        return;
    }

    pa.write_bits_per_sample = 16;
    pa.write_channnel_num = 1;
    pa.write_samplerate = VOICE_SAMPLE_RATE;
    pa.write_cache_size = VOICE_FEED_BYTES;
    pa.read_bits_per_sample = 16;
    pa.read_channnel_num = 1;
    pa.read_samplerate = VOICE_SAMPLE_RATE;
    pa.read_cache_size = 4;

    s_pcm = clip->pcm;
    s_total = clip->bytes;
    s_pos = 0U;
    s_done = 0U;
    s_stop_req = 0U;
    s_busy = 1U;

    s_client = audio_open(AUDIO_TYPE_LOCAL_MUSIC, AUDIO_TX, &pa,
                          voice_cache_cb, NULL);
    if (s_client == NULL)
    {
        rt_kprintf("[voice] audio_open FAIL clip=%u\n",
                   (unsigned)voice_id);
        s_busy = 0U;
        return;
    }

    feed_chunk(); /* 预填首块 */
    while (!s_done && !s_stop_req)
    {
        rt_thread_mdelay(20);
    }

    audio_close(s_client);
    s_client = NULL;
    s_busy = 0U;
}

static void voice_thread_entry(void *param)
{
    uint8_t id;

    (void)param;
    for (;;)
    {
        if (rt_mq_recv(s_mq, &id, sizeof(id), RT_WAITING_FOREVER) != RT_EOK)
        {
            continue;
        }
        /* drain：只保留最新请求（连点时旧片段跳过，最新胜出） */
        while (rt_mq_recv(s_mq, &id, sizeof(id), 0) == RT_EOK)
        {
        }
        if (id < UI_VOICE_COUNT)
        {
            play_clip(id);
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
    s_mq = rt_mq_create("vpet_voice", sizeof(uint8_t), 4, RT_IPC_FLAG_FIFO);
    if (s_mq == NULL)
    {
        rt_kprintf("[voice] mq create FAIL\n");
        return;
    }
    s_thread = rt_thread_create("vpet_voice", voice_thread_entry, NULL,
                                4096, 22, 10);
    if (s_thread == NULL)
    {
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
    if (rt_mq_send(s_mq, &voice_id, sizeof(voice_id)) != RT_EOK)
    {
        return 0;
    }
    s_stop_req = s_busy; /* 有在播则请求打断；线程 drain 后最新请求胜出 */
    return 1;
}

void ui_audio_stop(void)
{
    s_stop_req = 1U;
}

int ui_audio_busy(void)
{
    return (int)s_busy;
}
