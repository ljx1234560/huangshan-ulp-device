/* Opt-in, one-shot speaker test. Compile only with the verified greeting data. */
#include <rtthread.h>
#include "pcm_playback.h"
#include "ui_audio.h"

static const uint8_t pcm[] = {
#include "greeting.inc"
};

static void greeting_test(void)
{
    pcm_playback_result_t result;
    if (ui_audio_busy() || sizeof(pcm) != 56412U)
    {
        rt_kprintf("[greeting] result=FAIL stage=preflight\n");
        return;
    }
    int rc = pcm_playback_run(pcm, sizeof(pcm), RT_NULL, &result);
    rt_kprintf("[greeting] result=%s bytes=%u padding=%u drained=%d close=%d\n",
               rc == 0 ? "MANUAL_CONFIRM" : "FAIL", result.bytes,
               result.padding, result.drained, result.close_rc);
}
MSH_CMD_EXPORT(greeting_test, play one verified Fufu greeting);
