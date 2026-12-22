#include <assert.h>
#include <cJSON.h>
#include <stdio.h>
#include <string.h>
#include "rtthread.h"
#include "bf0_ble_gap.h"
#include "bf0_sibles.h"
#include "vp_ble_chat_gatt.h"
#include "vp_chat_json.h"
#include "velapet_sync_protocol.h"

typedef struct { unsigned head, tail, count, capacity; size_t width; uint8_t rows[12][200]; } queue_t;
static queue_t queues[2];
static unsigned queue_count;
static rt_tick_t now;
static sibles_set_cbk set;
static uint16_t session, reply_sequence;
static unsigned reply_index, request_count, nack_count;
static int live_reply, missing_seen, disconnect_next;
static char transmitted[600];
static const char reply[]="{\"request_id\":77,\"source\":\"local_fallback\",\"error_code\":0,\"reply\":\"probe\"}";
static unsigned reply_parts(void) { return (unsigned)(sizeof(reply) / 2U); }

rt_tick_t rt_tick_get(void) { return now; }
rt_tick_t rt_tick_from_millisecond(unsigned int ms) { return ms; }
void rt_thread_mdelay(int ms) { now += (rt_tick_t)ms; }
void rt_enter_critical(void) {}
void rt_exit_critical(void) {}
int rt_kprintf(const char *format, ...) { (void)format; return 0; }

rt_mq_t rt_mq_create(const char *name, size_t width, size_t depth, int flags)
{
    (void)name; (void)flags;
    assert(queue_count < 2 && depth <= 12 && width <= 200);
    queue_t *q = &queues[queue_count++];
    q->width = width;
    q->capacity = (unsigned)depth;
    return q;
}

int rt_mq_delete(rt_mq_t handle) { (void)handle; return 0; }

int rt_mq_send(rt_mq_t handle, const void *value, size_t size)
{
    queue_t *q = handle;
    assert(q->width == size);
    if (q->count == q->capacity)
        return -1;
    memcpy(q->rows[q->tail], value, size);
    q->tail = (q->tail + 1) % q->capacity;
    ++q->count;
    return 0;
}

static void peer_write(uint8_t type, uint16_t ses, uint16_t seq, unsigned idx, unsigned count,
                       const char *data, size_t size)
{
    vp_frame_header_t h = {1, type, ses, seq, (uint8_t)idx, (uint8_t)count, (uint16_t)size, 0};
    uint8_t wire[20];
    size_t bytes;
    assert(vp_frame_encode(&h, (const uint8_t *)data, wire, sizeof(wire), &bytes) == 0);
    sibles_set_cbk_t input = {.idx=2, .len=(uint16_t)bytes, .value=wire};
    assert(set(0, &input) == 0);
}

static void send_reply_fragment(unsigned i)
{
    size_t n = sizeof(reply) - 1U - 2U*i;
    peer_write(VP_MSG_CHAT_RESULT, session, reply_sequence, i, reply_parts(), reply + 2U*i, n > 2U ? 2U : n);
}

int rt_mq_recv(rt_mq_t handle, void *out, size_t size, rt_tick_t timeout)
{
    queue_t *q = handle;
    assert(q->width == size);
    if (q == &queues[1] && timeout && !q->count && live_reply && reply_index < reply_parts())
    {
        unsigned i = reply_parts() - 1U - reply_index++;
        if (i != 1U) /* Force the device to request and reassemble a missing fragment. */
            send_reply_fragment(i);
    }
    if (!q->count) { now += timeout; return -1; }
    memcpy(out, q->rows[q->head], size);
    q->head = (q->head + 1) % q->capacity;
    --q->count;
    return 0;
}

sibles_hdl sibles_register_svc_128(sibles_register_svc_128_t *value)
{
    assert(value->count == 11 && value->uuid[12] == 1);
    return &queues[0];
}

void sibles_register_cbk(sibles_hdl h, sibles_get_cbk getter, sibles_set_cbk setter)
{
    assert(h && getter && setter);
    set = setter;
}

int sibles_write_value(uint8_t connection, sibles_value_t *value)
{
    vp_frame_header_t h;
    const uint8_t *payload;
    assert(connection == 0 && value->idx == 4);
    assert(vp_frame_decode(value->value, value->len, &h, &payload) == 0);
    if (h.message_type == VP_MSG_PROTOCOL_INFO)
        session = h.session_id;
    else if (h.message_type == VP_MSG_CHAT_REQUEST)
    {
        memcpy(transmitted + 2U*h.fragment_index, payload, h.payload_length);
        if (h.fragment_index + 1U == h.fragment_count)
        {
            ++request_count;
            transmitted[2U*h.fragment_index + h.payload_length] = '\0';
            cJSON *message = cJSON_Parse(transmitted);
            const cJSON *body = cJSON_GetObjectItemCaseSensitive(message, "body");
            const cJSON *context = cJSON_GetObjectItemCaseSensitive(body, "context");
            const char *skin = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(context, "current_skin"));
            assert(skin && strcmp(skin, "star_purple") == 0);
            cJSON_Delete(message);
            if (disconnect_next)
            {
                ble_gap_disconnected_ind_t event = {0};
                vp_ble_chat_gatt_event(BLE_GAP_DISCONNECTED_IND, &event);
            }
            else
            {
                reply_sequence = h.sequence;
                reply_index = 0;
                live_reply = 1;
            }
        }
    }
    else if (h.message_type == VP_MSG_NACK)
    {
        if (h.fragment_index == 1U && payload[0] == 1U)
        {
            ++nack_count;
            missing_seen = 1;
            send_reply_fragment(1);
        }
    }
    return value->len;
}

static void connect(void)
{
    ble_gap_connect_ind_t connected = {0};
    vp_ble_chat_gatt_event(BLE_GAP_CONNECTED_IND, &connected);
    uint8_t data[] = {1,0};
    sibles_set_cbk_t cccd = {.idx=5, .len=2, .value=data};
    assert(set(0, &cccd) == 0);
    cccd.idx = 10;
    assert(set(0, &cccd) == 0);
    peer_write(VP_MSG_GET_PROTOCOL, 0, 1, 0, 1, "", 0);
    vp_ble_chat_gatt_poll();
    peer_write(VP_MSG_GET_DEVICE_INFO, session, 2, 0, 1, "", 0);
    vp_ble_chat_gatt_poll();
}

int main(void)
{
    assert(vp_ble_chat_gatt_register() == 0);
    const vp_net_chat_adapter_t *adapter = vp_net_chat_platform();
    assert(!adapter->ready());
    connect();
    const uint16_t old_session = session;
    assert(adapter->ready());
    ui_ai_request_t req = {.request_id=77, .kind=UI_AI_KIND_GREETING, .max_chars=50};
    velapet_snapshot_t ctx = {.current_skin="star_purple"};
    ui_ai_result_t result;
    assert(adapter->exchange(&req, &ctx, &result, 5000) == 0);
    assert(strcmp(result.reply, "probe") == 0 && result.source == UI_AI_SOURCE_LOCAL_FALLBACK);
    assert(nack_count == 1 && missing_seen);

    disconnect_next = 1;
    assert(adapter->exchange(&req, &ctx, &result, 5000) == VP_NET_CHAT_REPLY_OFFLINE);
    assert(!adapter->ready());
    connect();
    assert(adapter->ready() && session != old_session && request_count == 2);
    const char wrong[] = "{\"request_id\":78,\"source\":\"cloud\",\"reply\":\"old\"}";
    assert(vp_chat_json_decode_ble(wrong, sizeof(wrong)-1U, 77, &result) == VP_NET_CHAT_REPLY_INVALID);
    puts("AI_BLE_HOST PASS default_mtu=23 nack=PASS reconnect=PASS request_id=PASS");
    return 0;
}
