#include <stdint.h>
#include <string.h>

#include <rtthread.h>
#include <audio_server.h>

#define MIC_WINDOW_SECONDS 120
#define MIC_BASELINE_SECONDS 2

enum mic_state
{
    MIC_IDLE,
    MIC_STARTING,
    MIC_READY,
    MIC_DONE,
    MIC_FAILED
};

static volatile enum mic_state s_state = MIC_IDLE;
static volatile int s_stop;
static volatile uint32_t s_frames;
static volatile uint32_t s_samples;
static volatile uint32_t s_latest_level;
static volatile uint32_t s_baseline_max;
static volatile uint32_t s_voice_max;
static volatile uint32_t s_peak;
static rt_tick_t s_ready_tick;

static int mic_callback(audio_server_callback_cmt_t cmd, void *userdata,
                        uint32_t reserved)
{
    const audio_server_coming_data_t *incoming;
    const int16_t *pcm;
    uint32_t count;
    uint32_t i;
    uint32_t sum = 0;
    uint32_t peak = 0;
    uint32_t level;

    (void)userdata;
    if (cmd != as_callback_cmd_data_coming || s_state != MIC_READY)
        return 0;

    incoming = (const audio_server_coming_data_t *)reserved;
    if (incoming == RT_NULL || incoming->data == RT_NULL)
        return 0;
    count = incoming->data_len / sizeof(int16_t);
    if (count == 0)
        return 0;

    pcm = (const int16_t *)incoming->data;
    for (i = 0; i < count; ++i)
    {
        int32_t sample = pcm[i];
        uint32_t magnitude = (uint32_t)(sample < 0 ? -sample : sample);
        sum += magnitude;
        if (magnitude > peak)
            peak = magnitude;
    }
    level = sum / count;
    s_latest_level = level;
    if (peak > s_peak)
        s_peak = peak;
    if (rt_tick_get() - s_ready_tick < MIC_BASELINE_SECONDS * RT_TICK_PER_SECOND)
    {
        if (level > s_baseline_max)
            s_baseline_max = level;
    }
    else if (level > s_voice_max)
    {
        s_voice_max = level;
    }
    s_frames++;
    s_samples += count;
    return 0;
}

static void mic_worker(void *argument)
{
    audio_parameter_t param;
    audio_client_t client;

    (void)argument;
    memset(&param, 0, sizeof(param));
    param.write_bits_per_sample = 16;
    param.write_channnel_num = 1;
    param.write_samplerate = 16000;
    param.write_cache_size = 2048;
    param.read_bits_per_sample = 16;
    param.read_channnel_num = 1;
    param.read_samplerate = 16000;
    param.read_cache_size = 2048;

    client = audio_open(AUDIO_TYPE_LOCAL_RECORD, AUDIO_RX, &param,
                        mic_callback, RT_NULL);
    if (client == RT_NULL)
    {
        s_state = MIC_FAILED;
        rt_kprintf("[mic-test] result=FAIL stage=open\n");
        return;
    }

    s_ready_tick = rt_tick_get();
    s_state = MIC_READY;
    rt_kprintf("[mic-test] state=READY window_s=%d input=voice\n",
               MIC_WINDOW_SECONDS);
    while (!s_stop && rt_tick_get() - s_ready_tick < MIC_WINDOW_SECONDS * RT_TICK_PER_SECOND)
        rt_thread_mdelay(100);

    s_state = MIC_DONE;
    audio_close(client);
    rt_kprintf("[mic-test] result=%s frames=%u samples=%u baseline=%u voice=%u peak=%u\n",
               s_frames ? "MANUAL_CONFIRM" : "FAIL", s_frames, s_samples,
               s_baseline_max, s_voice_max, s_peak);
}

static void mic_test(int argc, char **argv)
{
    rt_thread_t worker;

    if (argc == 2 && strcmp(argv[1], "status") == 0)
    {
        rt_kprintf("[mic-test] state=%d frames=%u samples=%u latest=%u baseline=%u voice=%u peak=%u\n",
                   s_state, s_frames, s_samples, s_latest_level,
                   s_baseline_max, s_voice_max, s_peak);
        return;
    }
    if (argc == 2 && strcmp(argv[1], "stop") == 0)
    {
        if (s_state == MIC_READY)
            s_stop = 1;
        rt_kprintf("[mic-test] stop=%s\n", s_state == MIC_READY ? "REQUESTED" : "IDLE");
        return;
    }
    if (argc != 2 || strcmp(argv[1], "start") != 0)
    {
        rt_kprintf("[mic-test] usage: mic_test start|status|stop\n");
        return;
    }
    if (s_state == MIC_STARTING || s_state == MIC_READY)
    {
        rt_kprintf("[mic-test] result=FAIL reason=busy\n");
        return;
    }

    s_stop = 0;
    s_frames = 0;
    s_samples = 0;
    s_latest_level = 0;
    s_baseline_max = 0;
    s_voice_max = 0;
    s_peak = 0;
    s_state = MIC_STARTING;
    worker = rt_thread_create("vp_mic", mic_worker, RT_NULL, 4096, 20, 10);
    if (worker == RT_NULL)
    {
        s_state = MIC_FAILED;
        rt_kprintf("[mic-test] result=FAIL stage=thread\n");
        return;
    }
    rt_thread_startup(worker);
    rt_kprintf("[mic-test] state=STARTING\n");
}
MSH_CMD_EXPORT(mic_test, bounded microphone level test);
