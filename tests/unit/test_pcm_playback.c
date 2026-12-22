#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <audio_server.h>
#include <rtthread.h>
#include "pcm_playback.h"

/* Simulate a short write, ring backpressure and full DMA reads only. */
static uint8_t source[56412], received[57600];
static uint32_t now, used, writes, closes;
static int stalled, close_error;
static volatile uint8_t stop;

rt_tick_t rt_tick_get(void) { return now; }
rt_tick_t rt_tick_from_millisecond(int32_t ms) { return ms; }
rt_err_t rt_thread_mdelay(rt_int32_t ms) { now += ms; return 0; }
audio_client_t audio_open2(int type, int dir, audio_parameter_t *pa,
                           audio_server_callback_t cb, void *arg, int dev)
{
    assert(type == AUDIO_TYPE_LOCAL_MUSIC && dir == AUDIO_TX);
    assert(!cb && !arg && dev == AUDIO_DEVICE_SPEAKER);
    assert(pa->write_samplerate == 16000 && pa->write_channnel_num == 1 &&
           pa->write_bits_per_sample == 16);
    used = writes = closes = 0;
    return received;
}

int audio_write(void *client, const uint8_t *p, uint32_t n)
{
    assert(client == received);
    if (stalled || ++writes % 3 == 0) return 0;
    if (n > 126) n = 126;
    assert(used + n <= sizeof(received));
    memcpy(received + used, p, n);
    used += n;
    return (int)n;
}

int audio_ioctl(audio_client_t client, int cmd, void *p)
{
    assert(client == received && cmd == AUDIO_IOCTL_BYTES_IN_CACHE);
    *(uint32_t *)p = used % 1600U;
    return 0;
}

int audio_close(void *client)
{
    assert(client == received);
    closes++;
    return close_error;
}

int main(void)
{
    pcm_playback_result_t r;
    memset(source, 0x55, sizeof(source));
    assert(!pcm_playback_run(source, sizeof(source), NULL, &r));
    assert(r.bytes == sizeof(source) && r.padding == 1188 && r.drained);
    assert(closes == 1 && used == sizeof(received));
    assert(!memcmp(source, received, sizeof(source)));
    for (size_t i = sizeof(source); i < used; ++i) assert(received[i] == 0);
    assert(!pcm_playback_run(source, 1600, &stop, &r));
    assert(!r.padding && used == 1600 && closes == 1);
    assert(pcm_playback_run(source, 3, NULL, &r) != 0);
    stalled = 1;
    uint32_t start = now;
    assert(pcm_playback_run(source, 32, NULL, &r) != 0);
    assert(!r.drained && closes == 1 && now - start < 2100);
    stalled = 0;
    stop = 1;
    assert(pcm_playback_run(source, 32, &stop, &r) != 0);
    assert(!used && closes == 1);
    close_error = -1;
    assert(pcm_playback_run(source, 32, NULL, &r) != 0);
    assert(r.drained && r.close_rc == -1 && closes == 1);
    puts("PCM_PLAYBACK PASS");
    return 0;
}
