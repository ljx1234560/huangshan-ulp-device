#ifndef VP_WATCH_TELEMETRY_H
#define VP_WATCH_TELEMETRY_H

#include <stdint.h>

#define VP_LIVE_BYTES 20U

/* Start once after UI initialization. Only the application thread may pump. */
void vp_live_start(void);
int vp_live_pump(void); /* 1 if the UI should refresh the step count */
/* Caller owns the copy. No sensor access, GUI calls or waiting in GATT. */
void vp_live_read(uint8_t out[VP_LIVE_BYTES]);

#endif
