#ifndef VP_CHAT_JSON_H
#define VP_CHAT_JSON_H

#include "vp_net_chat.h"

#define VP_CHAT_JSON_BYTES 4096U

int vp_chat_json_encode(char *out, size_t size, const char *device_id,
                        const char *conversation_id, const ui_ai_request_t *request,
                        const velapet_snapshot_t *snapshot);
/* The input buffer contains size bytes of JSON followed by a NUL. */
int vp_chat_json_decode(const char *json, size_t size, ui_ai_result_t *result);

int vp_chat_json_decode_ble(const char *json, size_t size, uint32_t request_id,
                           ui_ai_result_t *result);

#endif
