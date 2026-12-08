#include "vp_chat_json.h"

#ifndef VP_CHAT_JSON_HOST_TEST
#include <rtthread.h>
#endif

#if defined(VELAPET_AI_HTTP) || defined(VELAPET_AI_BLE_CHAT) || defined(VP_CHAT_JSON_HOST_TEST)
#include <cJSON.h>
#include <string.h>

static const char *const prompt_types[UI_AI_KIND_COUNT] = {
    "greeting", "cheer", "task", "level", "custom"
};

static double bounded(double value, double maximum)
{
    return value <= maximum ? value : maximum;
}

static int add_tasks(cJSON *context, const velapet_snapshot_t *snapshot)
{
    if (snapshot->task_count > VELAPET_TASK_COUNT || snapshot->task_count > 4)
        return 0;
    cJSON *tasks = cJSON_AddArrayToObject(context, "tasks");
    if (!tasks)
        return 0;
    for (unsigned i = 0; i < snapshot->task_count; ++i)
    {
        const velapet_task_view_t *task = &snapshot->tasks[i];
        cJSON *entry = cJSON_CreateObject();
        if (!entry || !cJSON_AddItemToArray(tasks, entry))
        {
            cJSON_Delete(entry);
            return 0;
        }
        if (!cJSON_AddNumberToObject(entry, "type", task->type) ||
            !cJSON_AddNumberToObject(entry, "status", task->status) ||
            !cJSON_AddNumberToObject(entry, "target", bounded(task->target, 10000000)) ||
            !cJSON_AddNumberToObject(entry, "progress", bounded(task->progress, 10000000)))
            return 0;
    }
    return 1;
}

int vp_chat_json_encode(char *out, size_t size, const char *device_id,
                        const char *conversation_id, const ui_ai_request_t *request,
                        const velapet_snapshot_t *snapshot)
{
    if (!out || !size || size > VP_CHAT_JSON_BYTES || !device_id || !request ||
        !snapshot || (unsigned)request->kind >= UI_AI_KIND_COUNT ||
        request->max_chars < 16U || request->max_chars > 80U ||
        !memchr(request->text, 0, sizeof(request->text)))
        return VP_NET_CHAT_REPLY_INVALID;

    memset(out, 0, size);
    cJSON *root = cJSON_CreateObject();
    if (!root)
        return VP_NET_CHAT_REPLY_INVALID;
    cJSON *context = cJSON_AddObjectToObject(root, "context");
    int ok = context &&
        cJSON_AddStringToObject(root, "device_id", device_id) &&
        cJSON_AddStringToObject(root, "prompt_type", prompt_types[request->kind]) &&
        cJSON_AddStringToObject(root, "message", request->kind == UI_AI_KIND_CUSTOM ? request->text : "") &&
        cJSON_AddNumberToObject(root, "max_chars", request->max_chars) &&
        (!conversation_id || !conversation_id[0] ||
         cJSON_AddStringToObject(root, "conversation_id", conversation_id)) &&
        cJSON_AddStringToObject(context, "pet_name", snapshot->name[0] ? snapshot->name : "伏伏") &&
        cJSON_AddStringToObject(context, "title", snapshot->title) &&
        cJSON_AddStringToObject(context, "current_skin", snapshot->current_skin[0] ? snapshot->current_skin : "default") &&
        cJSON_AddNumberToObject(context, "level", snapshot->level ? snapshot->level : 1) &&
        cJSON_AddNumberToObject(context, "exp", bounded(snapshot->exp, 2000000000)) &&
        cJSON_AddNumberToObject(context, "exp_to_next",
                                bounded(snapshot->exp_to_next ? snapshot->exp_to_next : 1, 10000000)) &&
        cJSON_AddNumberToObject(context, "total_steps", bounded((double)snapshot->total_steps, 9000000000000000000.0)) &&
        cJSON_AddNumberToObject(context, "consecutive_days", bounded(snapshot->consecutive_days, 1000000)) &&
        add_tasks(context, snapshot) &&
        cJSON_PrintPreallocated(root, out, (int)size, cJSON_False);
    cJSON_Delete(root);
    return ok ? 0 : VP_NET_CHAT_REPLY_INVALID;
}

static int copy_text(const cJSON *object, const char *key, char *out, size_t capacity, int required)
{
    const cJSON *item = cJSON_GetObjectItemCaseSensitive(object, key);
    if ((!item || cJSON_IsNull(item)) && !required)
        return 1;
    const char *text = cJSON_GetStringValue(item);
    if (!text)
        return 0;
    size_t length = strlen(text);
    if (length >= capacity || (required && length == 0))
        return 0;
    memcpy(out, text, length + 1U);
    return 1;
}

static int decode_reply(const char *json, size_t size, uint32_t request_id, ui_ai_result_t *result)
{
    if (!json || !size || size >= VP_CHAT_JSON_BYTES || !result ||
        json[size] || memchr(json, 0, size))
        return VP_NET_CHAT_REPLY_INVALID;
    cJSON *root = cJSON_ParseWithLengthOpts(json, size + 1U, NULL, cJSON_True);
    const char *source = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(root, "source"));
    int status = VP_NET_CHAT_REPLY_INVALID;
    memset(result, 0, sizeof(*result));
    const cJSON *id = cJSON_GetObjectItemCaseSensitive(root, "request_id");
    if (request_id && (!cJSON_IsNumber(id) || id->valuedouble != (double)request_id))
        goto cleanup;
    if (request_id && source && strcmp(source, "error") == 0)
    {
        const cJSON *error = cJSON_GetObjectItemCaseSensitive(root, "error_code");
        if (cJSON_IsNumber(error) && error->valuedouble == error->valueint &&
            (error->valueint == VP_NET_CHAT_REPLY_OFFLINE || error->valueint == VP_NET_CHAT_REPLY_TIMEOUT ||
             (error->valueint >= 400 && error->valueint <= 599)))
            status = error->valueint;
        goto cleanup;
    }
    if (source &&
        copy_text(root, "reply", result->reply, sizeof(result->reply), 1) &&
        copy_text(root, "intent", result->intent, sizeof(result->intent), 0) &&
        copy_text(root, "emotion", result->emotion, sizeof(result->emotion), 0) &&
        copy_text(root, "conversation_id", result->conversation_id, sizeof(result->conversation_id), 0) &&
        copy_text(root, "persona_id", result->persona_id, sizeof(result->persona_id), 0))
    {
        if ((!request_id && (strcmp(source, "deepseek") == 0 || strcmp(source, "mimo") == 0)) ||
            (request_id && strcmp(source, "cloud") == 0))
        {
            result->source = UI_AI_SOURCE_CLOUD;
            status = 0;
        }
        else if (strcmp(source, "local_fallback") == 0)
        {
            result->source = UI_AI_SOURCE_LOCAL_FALLBACK;
            status = 0;
        }
    }
cleanup:
    cJSON_Delete(root);
    return status;
}

int vp_chat_json_decode(const char *json, size_t size, ui_ai_result_t *result)
{
    return decode_reply(json, size, 0, result);
}

int vp_chat_json_decode_ble(const char *json, size_t size, uint32_t request_id,
                           ui_ai_result_t *result)
{
    if (!request_id)
        return VP_NET_CHAT_REPLY_INVALID;
    return decode_reply(json, size, request_id, result);
}
#endif
