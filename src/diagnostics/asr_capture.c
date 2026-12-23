#include <stdint.h>
#include <string.h>

#include <rtthread.h>
#include <audio_server.h>
#include "asr_capture.h"

#define ASR_RATE 16000U
#define ASR_MAX_SECONDS 8U
#define ASR_WAIT_SECONDS 5U
#define ASR_BYTES (ASR_RATE * ASR_MAX_SECONDS * 2U)
#define ASR_RING_BYTES 32768U
#define ASR_ARM_SECONDS 120U
#define ASR_HEX_CHUNK 64U
#define ASR_VAD_BLOCK_SAMPLES 320U /* 20 ms */
#define ASR_VAD_BLOCK_BYTES (ASR_VAD_BLOCK_SAMPLES * 2U)
#define ASR_VAD_THRESHOLD 90U
#define ASR_VAD_START_BLOCKS 5U
#define ASR_VAD_END_SILENCE_BYTES (ASR_RATE * 12U / 10U * 2U)

enum asr_capture_state
{
    ASR_IDLE,
    ASR_STARTING,
    ASR_ARMED,
    ASR_CAPTURING,
    ASR_DUMPING,
    ASR_DONE,
    ASR_FAILED
};

static volatile enum asr_capture_state s_state = ASR_IDLE;
static volatile uint8_t s_go;
static volatile uint8_t s_abort;
static volatile uint8_t s_recording;
static volatile uint32_t s_length;
static volatile uint32_t s_read;
static volatile uint8_t s_overflow;
static uint8_t *s_pcm;

static int asr_audio_callback(audio_server_callback_cmt_t cmd,
                              void *userdata, uint32_t reserved)
{
    const audio_server_coming_data_t *incoming;
    uint32_t available;
    uint32_t count;

    (void)userdata;
    if (cmd != as_callback_cmd_data_coming || !s_recording || s_pcm == RT_NULL)
        return 0;
    incoming = (const audio_server_coming_data_t *)reserved;
    if (incoming == RT_NULL || incoming->data == RT_NULL)
        return 0;
    available = ASR_RING_BYTES - (s_length - s_read);
    if (available > ASR_BYTES - s_length) available = ASR_BYTES - s_length;
    count = incoming->data_len < available ? incoming->data_len : available;
    if (count > 0)
    {
        uint32_t position = s_length % ASR_RING_BYTES;
        uint32_t first = ASR_RING_BYTES - position;
        if (first > count) first = count;
        memcpy(s_pcm + position, incoming->data, first);
        if (count > first)
            memcpy(s_pcm, (const uint8_t *)incoming->data + first, count - first);
        s_length += count;
    }
    if (count < incoming->data_len && s_length < ASR_BYTES) s_overflow = 1U;
    return 0;
}

static uint32_t asr_emit(const uint8_t *data, uint32_t length,
                         uint32_t offset, uint32_t hash)
{
    static const char digits[] = "0123456789abcdef";
    uint32_t i;
    for (i = 0; i < length; i += ASR_HEX_CHUNK)
    {
        char hex[ASR_HEX_CHUNK * 2U + 1U];
        uint32_t j;
        uint32_t count = length - i;
        if (count > ASR_HEX_CHUNK) count = ASR_HEX_CHUNK;
        for (j = 0; j < count; ++j)
        {
            uint8_t byte = data[i + j];
            hash = (hash ^ byte) * 16777619U;
            hex[2U * j] = digits[byte >> 4U];
            hex[2U * j + 1U] = digits[byte & 15U];
        }
        hex[2U * count] = '\0';
        rt_kprintf("[asr-data] %u %s\n", offset + i, hex);
    }
    return hash;
}

static void asr_capture_worker(void *argument)
{
    audio_parameter_t param = {0};
    audio_client_t client;
    rt_tick_t armed_at;
    uint32_t hash;
    uint32_t processed;
    uint32_t last_voice;
    uint32_t voiced_run;
    uint8_t voice_seen;
    uint8_t block[ASR_VAD_BLOCK_BYTES];
    rt_tick_t capture_started;

    (void)argument;
    s_pcm = rt_malloc(ASR_RING_BYTES);
    if (s_pcm == RT_NULL)
    {
        s_state = ASR_FAILED;
        rt_kprintf("[asr] result=FAIL stage=memory bytes=%u\n", ASR_RING_BYTES);
        return;
    }

    param.write_bits_per_sample = 16;
    param.write_channnel_num = 1;
    param.write_samplerate = ASR_RATE;
    param.write_cache_size = 2048;
    param.read_bits_per_sample = 16;
    param.read_channnel_num = 1;
    param.read_samplerate = ASR_RATE;
    param.read_cache_size = 2048;
    client = audio_open(AUDIO_TYPE_LOCAL_RECORD, AUDIO_RX, &param,
                        asr_audio_callback, RT_NULL);
    if (client == RT_NULL)
    {
        rt_free(s_pcm);
        s_pcm = RT_NULL;
        s_state = ASR_FAILED;
        rt_kprintf("[asr] result=FAIL stage=open\n");
        return;
    }

    s_state = ASR_ARMED;
    armed_at = rt_tick_get();
    rt_kprintf("[asr] state=READY max_seconds=%u rate=%u\n", ASR_MAX_SECONDS, ASR_RATE);
    while (!s_go && !s_abort &&
           rt_tick_get() - armed_at < ASR_ARM_SECONDS * RT_TICK_PER_SECOND)
        rt_thread_mdelay(50);

    if (!s_go || s_abort)
    {
        audio_close(client);
        rt_free(s_pcm);
        s_pcm = RT_NULL;
        s_state = ASR_DONE;
        rt_kprintf("[asr] result=CANCELLED\n");
        return;
    }

    s_length = 0;
    s_read = 0;
    s_overflow = 0;
    s_state = ASR_CAPTURING;
    s_recording = 1;
    capture_started = rt_tick_get();
    processed = 0U;
    last_voice = 0U;
    voiced_run = 0U;
    voice_seen = 0U;
    rt_kprintf("[asr] state=CAPTURING max_seconds=%u silence_ms=1200\n",
               ASR_MAX_SECONDS);
    rt_kprintf("[asr] state=STREAMING rate=%u\n", ASR_RATE);
    hash = 2166136261U;
    while (!s_abort && !s_overflow && processed < ASR_BYTES &&
           rt_tick_get() - capture_started <
               ASR_MAX_SECONDS * RT_TICK_PER_SECOND)
    {
        while (s_length - s_read >= ASR_VAD_BLOCK_BYTES)
        {
            uint32_t sum = 0U;
            uint32_t i;
            uint32_t position = s_read % ASR_RING_BYTES;
            uint32_t first = ASR_RING_BYTES - position;
            const int16_t *samples = (const int16_t *)block;
            if (first > ASR_VAD_BLOCK_BYTES) first = ASR_VAD_BLOCK_BYTES;
            memcpy(block, s_pcm + position, first);
            if (first < ASR_VAD_BLOCK_BYTES)
                memcpy(block + first, s_pcm, ASR_VAD_BLOCK_BYTES - first);
            for (i = 0U; i < ASR_VAD_BLOCK_SAMPLES; ++i)
            {
                int32_t sample = samples[i];
                sum += (uint32_t)(sample < 0 ? -sample : sample);
            }
            if (processed >= ASR_RATE / 10U * 2U &&
                sum / ASR_VAD_BLOCK_SAMPLES > ASR_VAD_THRESHOLD)
            {
                voiced_run++;
                last_voice = processed + ASR_VAD_BLOCK_BYTES;
                if (voiced_run >= ASR_VAD_START_BLOCKS)
                    voice_seen = 1U;
            }
            else
            {
                voiced_run = 0U;
            }
            hash = asr_emit(block, ASR_VAD_BLOCK_BYTES, processed, hash);
            processed += ASR_VAD_BLOCK_BYTES;
            s_read = processed;
            if ((voice_seen && processed - last_voice >=
                 ASR_VAD_END_SILENCE_BYTES) || processed >= ASR_BYTES)
                break;
        }
        if (voice_seen && processed - last_voice >= ASR_VAD_END_SILENCE_BYTES)
            break;
        if (!voice_seen && rt_tick_get() - capture_started >=
                ASR_WAIT_SECONDS * RT_TICK_PER_SECOND)
            break;
        rt_thread_mdelay(5);
    }
    s_recording = 0;
    audio_close(client);

    if (s_abort)
    {
        s_state = ASR_DONE;
        rt_kprintf("[asr] result=CANCELLED\n");
        rt_free(s_pcm);
        s_pcm = RT_NULL;
        return;
    }
    if (s_overflow)
    {
        s_state = ASR_FAILED;
        rt_kprintf("[asr] result=FAIL stage=stream_overflow bytes=%u\n", processed);
        rt_free(s_pcm);
        s_pcm = RT_NULL;
        return;
    }
    if (!voice_seen)
    {
        s_state = ASR_DONE;
        rt_kprintf("[asr] result=NO_SPEECH bytes=%u\n", processed);
        rt_free(s_pcm);
        s_pcm = RT_NULL;
        return;
    }

    if (processed < ASR_RATE * 2U)
    {
        s_state = ASR_FAILED;
        rt_kprintf("[asr] result=FAIL stage=samples bytes=%u\n", processed);
        rt_free(s_pcm);
        s_pcm = RT_NULL;
        return;
    }

    s_state = ASR_DUMPING;
    rt_kprintf("[asr] result=PASS bytes=%u fnv=%08x\n", processed, hash);
    rt_free(s_pcm);
    s_pcm = RT_NULL;
    s_state = ASR_DONE;
}

int velapet_asr_capture_busy(void)
{
    const enum asr_capture_state state = s_state;
    return state >= ASR_STARTING && state <= ASR_DUMPING;
}

int velapet_asr_capture_start(void)
{
    rt_thread_t worker;
    if (s_state == ASR_STARTING || s_state == ASR_ARMED ||
        s_state == ASR_CAPTURING || s_state == ASR_DUMPING)
        return -RT_EBUSY;
    s_go = 1;
    s_abort = 0;
    s_recording = 0;
    s_length = 0;
    s_state = ASR_STARTING;
    worker = rt_thread_create("vp_asr", asr_capture_worker, RT_NULL,
                              4096, 20, 10);
    if (worker == RT_NULL)
    {
        s_state = ASR_FAILED;
        return -RT_ENOMEM;
    }
    rt_thread_startup(worker);
    return RT_EOK;
}

static void asr_capture(int argc, char **argv)
{
    rt_thread_t worker;
    if (argc == 2 && strcmp(argv[1], "status") == 0)
    {
        rt_kprintf("[asr] state=%u bytes=%u\n", s_state, s_length);
        return;
    }
    if (argc == 2 && strcmp(argv[1], "go") == 0)
    {
        if (s_state != ASR_ARMED)
            rt_kprintf("[asr] result=FAIL reason=not_ready\n");
        else
        {
            s_go = 1;
            rt_kprintf("[asr] go=ACCEPTED\n");
        }
        return;
    }
    if (argc == 2 && strcmp(argv[1], "stop") == 0)
    {
        s_abort = 1;
        rt_kprintf("[asr] stop=REQUESTED\n");
        return;
    }
    if (argc != 2 || strcmp(argv[1], "arm") != 0)
    {
        rt_kprintf("[asr] usage: asr_capture arm|go|status|stop\n");
        return;
    }
    if (s_state == ASR_STARTING || s_state == ASR_ARMED ||
        s_state == ASR_CAPTURING || s_state == ASR_DUMPING)
    {
        rt_kprintf("[asr] result=FAIL reason=busy\n");
        return;
    }
    s_go = 0;
    s_abort = 0;
    s_recording = 0;
    s_length = 0;
    s_state = ASR_STARTING;
    worker = rt_thread_create("vp_asr", asr_capture_worker, RT_NULL,
                              4096, 20, 10);
    if (worker == RT_NULL)
    {
        s_state = ASR_FAILED;
        rt_kprintf("[asr] result=FAIL stage=thread\n");
        return;
    }
    rt_thread_startup(worker);
    rt_kprintf("[asr] state=STARTING\n");
}
MSH_CMD_EXPORT(asr_capture, capture bounded PCM for local ASR);
