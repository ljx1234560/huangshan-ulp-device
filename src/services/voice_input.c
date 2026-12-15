#include "voice_input.h"

#include <string.h>
#include <rtthread.h>

#include "../diagnostics/asr_capture.h"

static char s_text[VP_VOICE_TEXT_BYTES];
static int s_ready;
static int s_awaiting;
static int s_host_ready;
static int s_error;
static rt_tick_t s_started;

static int valid_utf8(const uint8_t *data, size_t size)
{
    size_t i = 0U;
    while (i < size)
    {
        uint8_t first = data[i];
        size_t width;
        uint32_t codepoint;
        size_t j;
        if (first == 0U) return 0;
        if (first < 0x80U) { i++; continue; }
        if (first >= 0xC2U && first <= 0xDFU) { width = 2U; codepoint = first & 0x1FU; }
        else if (first >= 0xE0U && first <= 0xEFU) { width = 3U; codepoint = first & 0x0FU; }
        else if (first >= 0xF0U && first <= 0xF4U) { width = 4U; codepoint = first & 0x07U; }
        else return 0;
        if (i + width > size) return 0;
        for (j = 1U; j < width; ++j)
        {
            if ((data[i + j] & 0xC0U) != 0x80U) return 0;
            codepoint = (codepoint << 6U) | (data[i + j] & 0x3FU);
        }
        if ((width == 3U && codepoint < 0x800U) ||
            (width == 4U && codepoint < 0x10000U) ||
            (codepoint >= 0xD800U && codepoint <= 0xDFFFU) ||
            codepoint > 0x10FFFFU) return 0;
        i += width;
    }
    return 1;
}

int vp_voice_start(void)
{
    int status;
    if (!vp_voice_host_ready()) return -RT_ERROR;
    status = velapet_asr_capture_start();
    if (status == RT_EOK)
    {
        rt_enter_critical();
        s_awaiting = 1;
        s_error = 0;
        s_started = rt_tick_get();
        rt_exit_critical();
    }
    return status;
}

void vp_voice_set_host_ready(int ready)
{
    rt_enter_critical();
    s_host_ready = ready ? 1 : 0;
    if (!ready) s_awaiting = 0;
    rt_exit_critical();
}

int vp_voice_host_ready(void)
{
    int ready;
    rt_enter_critical();
    ready = s_host_ready;
    rt_exit_critical();
    return ready;
}

int vp_voice_push_text(const uint8_t *data, size_t size)
{
    if (data == RT_NULL || size == 0U || size >= sizeof(s_text))
        return 0;
    if (!valid_utf8(data, size)) return 0;
    rt_enter_critical();
    if (!s_awaiting ||
        rt_tick_get() - s_started > rt_tick_from_millisecond(120000U))
    {
        s_awaiting = 0;
        rt_exit_critical();
        return 0;
    }
    memcpy(s_text, data, size);
    s_text[size] = '\0';
    s_ready = 1;
    s_awaiting = 0;
    s_host_ready = 0;
    rt_exit_critical();
    return 1;
}

int vp_voice_take_text(char *out, size_t capacity)
{
    int result = 0;
    if (out == RT_NULL || capacity < sizeof(s_text)) return 0;
    rt_enter_critical();
    if (s_ready)
    {
        memcpy(out, s_text, sizeof(s_text));
        s_ready = 0;
        result = 1;
    }
    rt_exit_critical();
    return result;
}

int vp_voice_push_error(uint8_t code)
{
    if (code != 1U && code != 2U) return 0;
    rt_enter_critical();
    if (!s_awaiting)
    {
        rt_exit_critical();
        return 0;
    }
    s_error = code;
    s_awaiting = 0;
    s_host_ready = 0;
    rt_exit_critical();
    return 1;
}

int vp_voice_take_error(void)
{
    int error;
    rt_enter_critical();
    error = s_error;
    s_error = 0;
    rt_exit_critical();
    return error;
}

void vp_voice_cancel(void)
{
    rt_enter_critical();
    s_awaiting = 0;
    s_ready = 0;
    s_error = 0;
    rt_exit_critical();
}
