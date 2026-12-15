#include <stdint.h>

#include <rtthread.h>
#include <audio_server.h>

/* 1.5 s at 16 kHz, 1 kHz, with a 50 ms linear fade at either end. */
#define SAMPLE_RATE 16000
#define SAMPLE_COUNT 24000
#define CHUNK_SAMPLES 160
#define FADE_SAMPLES 800
#define PEAK_AMPLITUDE 20000

static const int16_t sine_1k[16] = {
    0, 7654, 14142, 18478, 20000, 18478, 14142, 7654,
    0, -7654, -14142, -18478, -20000, -18478, -14142, -7654
};

static void speaker_test(void)
{
    audio_parameter_t param = {0};
    int16_t pcm[CHUNK_SAMPLES];
    audio_client_t client;
    int offset;
    int failed = 0;
    rt_tick_t deadline = rt_tick_get() + 3 * RT_TICK_PER_SECOND;

    param.write_bits_per_sample = 16;
    param.write_channnel_num = 1;
    param.write_samplerate = SAMPLE_RATE;
    /* RT-Thread's ring buffer size is signed 16-bit. */
    param.write_cache_size = 16384;

    client = audio_open2(AUDIO_TYPE_LOCAL_MUSIC, AUDIO_TX, &param,
                         RT_NULL, RT_NULL, AUDIO_DEVICE_SPEAKER);
    if (client == RT_NULL)
    {
        rt_kprintf("[speaker-test] result=FAIL stage=open\n");
        return;
    }

    for (offset = 0; offset < SAMPLE_COUNT && !failed; offset += CHUNK_SAMPLES)
    {
        int i;
        int written = 0;
        for (i = 0; i < CHUNK_SAMPLES; ++i)
        {
            int sample = offset + i;
            int envelope = FADE_SAMPLES;
            if (sample < envelope)
                envelope = sample;
            if (SAMPLE_COUNT - 1 - sample < envelope)
                envelope = SAMPLE_COUNT - 1 - sample;
            pcm[i] = (int16_t)(sine_1k[sample % 16] * envelope / FADE_SAMPLES);
        }

        while (written < sizeof(pcm))
        {
            int n = audio_write(client, (uint8_t *)pcm + written,
                                sizeof(pcm) - written);
            if (n < 0 || rt_tick_get() >= deadline)
            {
                failed = 1;
                break;
            }
            if (n == 0)
            {
                rt_thread_mdelay(5);
                continue;
            }
            written += n;
        }
    }

    /* Keep the stream queued ahead of playback and allow its tail to drain. */
    rt_thread_mdelay(650);
    audio_close(client);
    rt_kprintf("[speaker-test] result=%s duration_ms=1500 peak=%d manual=listen\n",
               failed ? "FAIL" : "MANUAL_CONFIRM", PEAK_AMPLITUDE);
}
MSH_CMD_EXPORT(speaker_test, play a bounded quiet speaker tone);
