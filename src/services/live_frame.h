#ifndef VP_LIVE_FRAME_H
#define VP_LIVE_FRAME_H

#include "watch_telemetry.h"
#include "velapet_motion.h"
#include "velapet_service.h"

/* Wire v1. Keep in sync with the golden vector in the web and C tests. */
static inline void live_put_le(uint8_t *p, uint32_t value, unsigned bytes)
{
    for (unsigned i = 0; i < bytes; ++i)
    {
        p[i] = (uint8_t)value;
        value >>= 8;
    }
}

static inline void live_encode(uint8_t out[VP_LIVE_BYTES], uint8_t sequence,
                               const velapet_snapshot_t *pet, int steps_valid,
                               velapet_activity_t activity, uint16_t mv)
{
    const int growth = pet && pet->level && pet->exp_to_next;
    const int steps = steps_valid && pet && pet->total_steps <= UINT32_MAX;
    out[0] = 1;
    out[1] = (uint8_t)((activity << 4) | (growth ? 4 : 0) | (mv ? 2 : 0) | steps);
    out[2] = sequence;
    out[3] = 0xff; /* No fuel gauge. VBAT alone cannot establish battery presence. */
    live_put_le(out + 4, steps ? (uint32_t)pet->total_steps : 0, 4);
    live_put_le(out + 8, mv, 2);
    live_put_le(out + 10, growth ? pet->level : 0, 2);
    live_put_le(out + 12, growth ? pet->exp : 0, 4);
    live_put_le(out + 16, growth ? pet->exp_to_next : 0, 4);
}

#endif
