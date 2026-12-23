#ifndef VELAPET_PCM_PLAYBACK_H
#define VELAPET_PCM_PLAYBACK_H

#include <stdint.h>

/* Blocking, worker/shell context only. PCM stays owned by the caller.
 * 16 kHz S16LE mono, up to 10s. Optional stop flag lives until return.
 * Only original samples count towards bytes. Zero status requires drain and close. */
typedef struct
{
    uint32_t bytes;
    uint32_t padding;
    int drained;
    int close_rc;
} pcm_playback_result_t;

int pcm_playback_run(const uint8_t *pcm, uint32_t size,
                     const volatile uint8_t *stop, pcm_playback_result_t *out);

#endif
