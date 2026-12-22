#ifndef VELAPET_VOICE_INPUT_H
#define VELAPET_VOICE_INPUT_H

#include <stddef.h>
#include <stdint.h>

#define VP_VOICE_TEXT_BYTES 241U

/* Called from the chat UI; microphone capture runs off the UI thread. */
int vp_voice_start(void);
void vp_voice_set_host_ready(int ready);
int vp_voice_host_ready(void);
/* BLE callback copies verified UTF-8 text; UI consumes it on its own thread. */
int vp_voice_push_text(const uint8_t *data, size_t size);
int vp_voice_take_text(char *out, size_t capacity);
int vp_voice_push_error(uint8_t code);
int vp_voice_take_error(void);
void vp_voice_cancel(void);

#endif
