#include "pcm_playback.h"

#include <rtthread.h>
#include <audio_server.h>

/* SF32LB52 HCPU, SDK ce200146, LOCAL_MUSIC without 3A. The speaker reads
 * full 50 ms DMA blocks only. Pad the last block without changing the asset. */
#define DMA_BYTES 1600U
#define WRITE_BYTES 320U

int pcm_playback_run(const uint8_t *pcm, uint32_t size,
                     const volatile uint8_t *stop, pcm_playback_result_t *out)
{
    static const uint8_t silence[WRITE_BYTES] = {0};
    audio_parameter_t pa = {0};
    if (!out) return -1;
    *out = (pcm_playback_result_t){0, 0, 0, -1};
    if (!pcm || !size || size % 2 || size > 320000U) return -1;
    uint32_t pad = (DMA_BYTES - size % DMA_BYTES) % DMA_BYTES;
    rt_tick_t start = rt_tick_get();
    rt_tick_t limit = rt_tick_from_millisecond(2000U + size / 32U);
    pa.write_bits_per_sample = 16;
    pa.write_channnel_num = 1;
    pa.write_samplerate = 16000;
    pa.write_cache_size = 8192;
    audio_client_t client = audio_open2(AUDIO_TYPE_LOCAL_MUSIC, AUDIO_TX,
                                        &pa, RT_NULL, RT_NULL, AUDIO_DEVICE_SPEAKER);
    if (!client) return -1;

    while ((!stop || !*stop) && (rt_tick_t)(rt_tick_get() - start) < limit)
    {
        int padding = out->bytes == size;
        uint32_t left = padding ? pad - out->padding : size - out->bytes;
        if (!left)
        {
            uint32_t cached;
            if (audio_ioctl(client, AUDIO_IOCTL_BYTES_IN_CACHE, &cached) != 0) break;
            if (!cached)
            {
                /* Ring empty means the last samples have reached DMA. */
                for (int i = 0; i < 12 && (!stop || !*stop); ++i)
                    rt_thread_mdelay(10);
                out->drained = !stop || !*stop;
                break;
            }
            rt_thread_mdelay(20);
            continue;
        }
        const uint8_t *data = padding ? silence : pcm + out->bytes;
        uint32_t chunk = left > WRITE_BYTES ? WRITE_BYTES : left;
        int n = audio_write(client, (uint8_t *)data, chunk);
        if (n < 0 || (uint32_t)n > chunk) break;
        if (!n) rt_thread_mdelay(5);
        if (padding) out->padding += n;
        else out->bytes += n;
    }
    out->close_rc = audio_close(client);
    return out->drained && out->close_rc == 0 ? 0 : -1;
}
