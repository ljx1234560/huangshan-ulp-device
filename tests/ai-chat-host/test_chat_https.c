#include <assert.h>
#include <cJSON.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>
#include <rtthread.h>
#include "vp_chat_json.h"

rt_tick_t rt_tick_get(void) { return GetTickCount(); }
rt_tick_t rt_tick_from_millisecond(rt_int32_t ms) { return (rt_tick_t)ms; }
void rt_thread_mdelay(int delay) { Sleep((DWORD)delay); }

int main(int argc, char **argv)
{
    assert(argc == 2);
    ui_ai_request_t request = {.request_id=123U, .kind=UI_AI_KIND_CUSTOM, .max_chars=50U};
    velapet_snapshot_t context = {.level=6U, .exp_to_next=200U};
    ui_ai_result_t result;
    strcpy(request.text, "今天想慢一点");
    strcpy(context.current_skin, "star_purple");
    strcpy(context.name, "伏伏");

    char json[VP_CHAT_JSON_BYTES];
    assert(vp_chat_json_encode(json, sizeof(json), "watch-fixture", "", &request, &context) == 0);
    cJSON *encoded = cJSON_Parse(json);
    if (!encoded)
        fprintf(stderr, "Invalid fixture JSON: %s\n", json);
    assert(encoded);
    const cJSON *payload_context = cJSON_GetObjectItemCaseSensitive(encoded, "context");
    const char *skin = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(payload_context, "current_skin"));
    assert(skin && strcmp(skin, "star_purple") == 0);
    assert(!cJSON_GetObjectItemCaseSensitive(payload_context, "today_steps"));
    cJSON_Delete(encoded);
    assert(vp_chat_json_encode(json, 4, "watch-fixture", "", &request, &context) == VP_NET_CHAT_REPLY_INVALID);
    const char cloud[] = "{\"source\":\"deepseek\",\"reply\":\"你好\",\"conversation_id\":\"c1\"}";
    assert(vp_chat_json_decode(cloud, sizeof(cloud)-1, &result) == 0);
    assert(result.source == UI_AI_SOURCE_CLOUD && strcmp(result.conversation_id, "c1") == 0);
    const char invalid[] = "{\"source\":\"other\",\"reply\":\"test\"}";
    assert(vp_chat_json_decode(invalid, sizeof(invalid)-1, &result) == VP_NET_CHAT_REPLY_INVALID);

    const vp_net_chat_adapter_t *adapter = vp_net_chat_platform();
    assert(adapter && adapter->ready());
    int status = adapter->exchange(&request, &context, &result, 4000U);
    assert(status == atoi(argv[1]));
    if (!status)
    {
        assert(result.source == UI_AI_SOURCE_LOCAL_FALLBACK);
        assert(result.reply[0] != '\0');
        assert(result.conversation_id[0] != '\0');
        assert(adapter->exchange(&request, &context, &result, 4000U) == 0);
    }
    puts("AI_HTTPS_HOST PASS");
    return 0;
}
