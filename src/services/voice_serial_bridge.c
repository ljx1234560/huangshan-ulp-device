#include <rtthread.h>
#ifdef VELAPET_SERIAL_RELAY
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include <finsh.h>

#include "ui_ai_bridge.h"
#include "voice_input.h"

/* Development transport for the existing CH340 shell when BLE is unavailable. */
static uint8_t s_text[VP_VOICE_TEXT_BYTES];
static uint16_t s_text_bytes;
static uint32_t s_sequence;
static ui_ai_request_t s_request;
static ui_ai_result_t s_result;
static int s_request_active;
static uint16_t s_reply_bytes;

static int number(const char *text, uint32_t *out)
{
    char *end;
    unsigned long value;
    if (text == RT_NULL || text[0] == '\0') return 0;
    value = strtoul(text, &end, 10);
    if (*end != '\0' || value > UINT32_MAX) return 0;
    *out = (uint32_t)value;
    return 1;
}

static int hex_data(const char *text, uint8_t *out, size_t capacity)
{
    static const char digits[] = "0123456789abcdef";
    size_t length;
    size_t i;
    if (text == RT_NULL) return -1;
    length = strlen(text);
    if ((length & 1U) || length == 0U || length > capacity * 2U) return -1;
    for (i = 0; i < length / 2U; ++i)
    {
        const char *hi = strchr(digits, text[i * 2U]);
        const char *lo = strchr(digits, text[i * 2U + 1U]);
        if (hi == RT_NULL || lo == RT_NULL) return -1;
        out[i] = (uint8_t)(((hi - digits) << 4U) | (lo - digits));
    }
    return (int)(length / 2U);
}

static void print_hex(const uint8_t *data, size_t length)
{
    static const char digits[] = "0123456789abcdef";
    char output[33];
    size_t i;
    for (i = 0; i < length; ++i)
    {
        output[2U * i] = digits[data[i] >> 4U];
        output[2U * i + 1U] = digits[data[i] & 15U];
    }
    output[length * 2U] = '\0';
    rt_kprintf("%s", output);
}

static void voice_bridge(int argc, char **argv)
{
    uint32_t value;
    uint8_t bytes[16];
    int length;
    if (argc == 2 && strcmp(argv[1], "ready") == 0)
    {
        s_text_bytes = 0U;
        s_request_active = 0;
        s_reply_bytes = 0U;
        vp_voice_set_host_ready(1);
        ui_ai_bridge_set_ready(1);
        rt_kprintf("[voice-serial] ready=PASS\n");
        return;
    }
    if (argc == 2 && strcmp(argv[1], "off") == 0)
    {
        vp_voice_set_host_ready(0);
        ui_ai_bridge_set_ready(0);
        rt_kprintf("[voice-serial] off=PASS\n");
        return;
    }
    if (argc == 4 && strcmp(argv[1], "part") == 0 &&
        number(argv[2], &value) && (length = hex_data(argv[3], bytes, sizeof(bytes))) > 0)
    {
        if (s_text_bytes == 0U) s_sequence = value;
        if (value != s_sequence ||
            (size_t)s_text_bytes + (size_t)length >= sizeof(s_text))
        {
            s_text_bytes = 0U;
            rt_kprintf("[voice-serial] part=FAIL\n");
            return;
        }
        memcpy(s_text + s_text_bytes, bytes, (size_t)length);
        s_text_bytes += (uint16_t)length;
        rt_kprintf("[voice-serial] part=PASS\n");
        return;
    }
    if (argc == 4 && strcmp(argv[1], "text_done") == 0 &&
        number(argv[2], &value))
    {
        uint32_t expected;
        int accepted = number(argv[3], &expected) && value == s_sequence &&
            expected == s_text_bytes && vp_voice_push_text(s_text, s_text_bytes);
        s_text_bytes = 0U;
        rt_kprintf("[voice-serial] text=%s\n", accepted ? "PASS" : "FAIL");
        return;
    }
    if (argc == 3 && strcmp(argv[1], "error") == 0 && number(argv[2], &value))
    {
        rt_kprintf("[voice-serial] error=%s\n",
                   vp_voice_push_error((uint8_t)value) ? "PASS" : "FAIL");
        return;
    }
    if (argc == 2 && strcmp(argv[1], "poll") == 0)
    {
        size_t size;
        size_t offset;
        if (!s_request_active)
            s_request_active = ui_ai_bridge_take_request(&s_request);
        if (!s_request_active)
        {
            rt_kprintf("[voice-serial] request=NONE\n");
            return;
        }
        size = strlen(s_request.text);
        rt_kprintf("[voice-serial] request=PASS id=%u kind=%u bytes=%u\n",
                   s_request.request_id, s_request.kind, (unsigned)size);
        for (offset = 0U; offset < size; offset += 16U)
        {
            size_t count = size - offset;
            if (count > 16U) count = 16U;
            rt_kprintf("[voice-serial] data=%u ", (unsigned)offset);
            print_hex((const uint8_t *)s_request.text + offset, count);
            rt_kprintf("\n");
        }
        rt_kprintf("[voice-serial] request=END\n");
        return;
    }
    if (argc == 4 && strcmp(argv[1], "reply") == 0 &&
        number(argv[2], &value) && (length = hex_data(argv[3], bytes, sizeof(bytes))) > 0)
    {
        if (!s_request_active || value != s_request.request_id ||
            (size_t)s_reply_bytes + (size_t)length >= UI_AI_REPLY_BYTES)
        {
            rt_kprintf("[voice-serial] reply=FAIL\n");
            return;
        }
        memcpy(s_result.reply + s_reply_bytes, bytes, (size_t)length);
        s_reply_bytes += (uint16_t)length;
        rt_kprintf("[voice-serial] reply=PASS\n");
        return;
    }
    if (argc == 4 && strcmp(argv[1], "done") == 0 &&
        number(argv[2], &value))
    {
        uint32_t source;
        int accepted = s_request_active && value == s_request.request_id &&
            s_reply_bytes > 0U && number(argv[3], &source) && source <= 1U;
        if (accepted)
        {
            s_result.request_id = s_request.request_id;
            s_result.source = source ? UI_AI_SOURCE_LOCAL_FALLBACK : UI_AI_SOURCE_CLOUD;
            s_result.reply[s_reply_bytes] = '\0';
            accepted = ui_ai_bridge_push_result(&s_result);
        }
        s_request_active = 0;
        s_reply_bytes = 0U;
        memset(&s_result, 0, sizeof(s_result));
        rt_kprintf("[voice-serial] done=%s\n", accepted ? "PASS" : "FAIL");
        return;
    }
    if (argc == 3 && strcmp(argv[1], "fail") == 0 && number(argv[2], &value))
    {
        int accepted = s_request_active && value == s_request.request_id;
        if (accepted)
        {
            memset(&s_result, 0, sizeof(s_result));
            s_result.request_id = value;
            s_result.source = UI_AI_SOURCE_ERROR;
            accepted = ui_ai_bridge_push_result(&s_result);
        }
        s_request_active = 0;
        s_reply_bytes = 0U;
        rt_kprintf("[voice-serial] fail=%s\n", accepted ? "PASS" : "FAIL");
        return;
    }
    rt_kprintf("[voice-serial] usage: ready|part|text_done|error|poll|reply|done|fail|off\n");
}
MSH_CMD_EXPORT(voice_bridge, serial voice and AI development bridge);

#endif
