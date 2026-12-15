#include <rtthread.h>

#if defined(VELAPET_AI_BLE_CHAT) && !defined(VELAPET_UI_AI_MOCK)
#include "vp_ble_chat_gatt.h"
#include "vp_chat_json.h"
#include "velapet_sync_protocol.h"
#include "bf0_ble_gap.h"
#include "bf0_sibles.h"
#include "bf0_sibles_internal.h"
#include <stdio.h>
#include <string.h>

#define MAX_FRAME 182U
#define MAX_RESULT 1024U
#define CCCD_NOTIFY 1U
#define UUID_LE(first) {0x61,0x6c,0x65,0x6f,0x2f,0x7a,0xc8,0xa4,0x8d,0x4c,0xd7,0x64,first,0x00,0x82,0x7a}
#define UUID16(value) {(uint8_t)((value) & 0xffU), (uint8_t)((value) >> 8)}
#define VALUE_PERM (BLE_GATT_VALUE_PERM_UUID_128 | BLE_GATT_VALUE_PERM_RI_ENABLE)
#define CCCD {UUID16(ATT_DESC_CLIENT_CHAR_CFG), BLE_GATT_PERM_READ_ENABLE | BLE_GATT_PERM_WRITE_REQ_ENABLE, BLE_GATT_VALUE_PERM_RI_ENABLE, 2}

enum { SERVICE, CONTROL_CHAR, CONTROL, DATA_CHAR, DATA, DATA_CCCD,
       INFO_CHAR, INFO, STATUS_CHAR, STATUS, STATUS_CCCD, ATTR_COUNT };

static uint8_t service_uuid[16] = UUID_LE(1);
static struct attm_desc_128 attributes[ATTR_COUNT] = {
    {UUID16(ATT_DECL_PRIMARY_SERVICE), BLE_GATT_PERM_READ_ENABLE, 0, 0},
    {UUID16(ATT_DECL_CHARACTERISTIC), BLE_GATT_PERM_READ_ENABLE, 0, 0},
    {UUID_LE(2), BLE_GATT_PERM_WRITE_REQ_ENABLE | BLE_GATT_PERM_WRITE_COMMAND_ENABLE, VALUE_PERM, MAX_FRAME},
    {UUID16(ATT_DECL_CHARACTERISTIC), BLE_GATT_PERM_READ_ENABLE, 0, 0},
    {UUID_LE(3), BLE_GATT_PERM_NOTIFY_ENABLE, VALUE_PERM, MAX_FRAME}, CCCD,
    {UUID16(ATT_DECL_CHARACTERISTIC), BLE_GATT_PERM_READ_ENABLE, 0, 0},
    {UUID_LE(4), BLE_GATT_PERM_READ_ENABLE, VALUE_PERM, 112},
    {UUID16(ATT_DECL_CHARACTERISTIC), BLE_GATT_PERM_READ_ENABLE, 0, 0},
    {UUID_LE(5), BLE_GATT_PERM_READ_ENABLE | BLE_GATT_PERM_NOTIFY_ENABLE, VALUE_PERM, 20}, CCCD,
};

typedef struct {
    uint32_t epoch;
    uint16_t length;
    uint8_t bytes[MAX_FRAME];
} packet_t;

typedef struct {
    uint32_t epoch;
    uint16_t frame_size;
    uint8_t conn;
    uint8_t connected;
    uint8_t data_subscribed;
    uint8_t status_subscribed;
    uint8_t handshaken;
} link_t;

static sibles_hdl handle;
static rt_mq_t discovery_queue, reply_queue;
static link_t link;
static uint8_t cccd_on[] = {1,0}, cccd_off[] = {0,0};
static uint8_t info[112];
static uint8_t status_value[] = "{\"state\":\"idle\"}";
static uint16_t sequence;
static char request_json[VP_CHAT_JSON_BYTES];
static char conversation_id[UI_AI_ID_LEN];
static uint32_t conversation_epoch;
static uint8_t collected[MAX_RESULT];
static char complete[MAX_RESULT + 1U];
static struct { uint16_t offset, length; } fragments[255];

static link_t snapshot_link(void)
{
    rt_enter_critical();
    link_t copy = link;
    rt_exit_critical();
    return copy;
}

static int ready(void)
{
    link_t current = snapshot_link();
    return current.connected && current.data_subscribed && current.status_subscribed && current.handshaken;
}

static uint16_t session_id(uint32_t epoch)
{
    return (uint16_t)(epoch % 65535U) + 1U;
}

static int same_link(const link_t *current)
{
    link_t actual = snapshot_link();
    return actual.connected && actual.epoch == current->epoch && actual.data_subscribed;
}

static uint8_t *get_value(uint8_t conn, uint8_t idx, uint16_t *len)
{
    link_t current = snapshot_link();
    *len = 0;
    if (!current.connected || current.conn != conn)
        return RT_NULL;
    if (idx == DATA_CCCD || idx == STATUS_CCCD)
    {
        *len = 2;
        return (idx == DATA_CCCD ? current.data_subscribed : current.status_subscribed) ? cccd_on : cccd_off;
    }
    if (idx == INFO)
    {
        *len = (uint16_t)strlen((const char *)info);
        return info;
    }
    if (idx == STATUS)
    {
        *len = sizeof(status_value) - 1U;
        return status_value;
    }
    return RT_NULL;
}

static uint8_t set_value(uint8_t conn, sibles_set_cbk_t *value)
{
    link_t current = snapshot_link();
    if (!current.connected || current.conn != conn || !value || value->offset != 0 || !value->value)
        return 0x0d; /* Invalid Attribute Value Length. */
    if (value->idx == DATA_CCCD || value->idx == STATUS_CCCD)
    {
        if (value->len != 2U || value->value[1] != 0 || value->value[0] > CCCD_NOTIFY)
            return 0x0d;
        rt_enter_critical();
        if (link.epoch == current.epoch && link.connected)
        {
            if (value->idx == DATA_CCCD)
                link.data_subscribed = value->value[0];
            else
                link.status_subscribed = value->value[0];
            if (!link.data_subscribed || !link.status_subscribed)
                link.handshaken = 0;
        }
        rt_exit_critical();
        return 0;
    }
    if (value->idx != CONTROL || value->len < VP_SYNC_MIN_FRAME_SIZE ||
        value->len > current.frame_size)
        return 0x0d;

    packet_t packet = {.epoch=current.epoch, .length=value->len};
    memcpy(packet.bytes, value->value, value->len);
    uint8_t type = packet.bytes[3]; /* Decode/CRC is deferred to the consumer. */
    rt_mq_t queue = (type == VP_MSG_CHAT_RESULT || type == VP_MSG_NACK) ? reply_queue : discovery_queue;
    return rt_mq_send(queue, &packet, sizeof(packet)) == RT_EOK ? 0 : 0x11;
}

int vp_ble_chat_gatt_register(void)
{
    for (const char *p = VELAPET_AI_BLE_SERIAL; *p; ++p)
    {
        if (!((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||
              (*p >= '0' && *p <= '9') || *p == '-' || *p == '_' || *p == '.'))
            return -1;
    }
    int n = snprintf((char *)info, sizeof(info),
                     "{\"serialNumber\":\"%s\",\"protocolVersion\":1}", VELAPET_AI_BLE_SERIAL);
    if (!VELAPET_AI_BLE_SERIAL[0] || strlen(VELAPET_AI_BLE_SERIAL) > 64U ||
        n <= 0 || (size_t)n >= sizeof(info))
        return -1;

    discovery_queue = rt_mq_create("vpgatt", sizeof(packet_t), 2, RT_IPC_FLAG_FIFO);
    reply_queue = rt_mq_create("vpbrx", sizeof(packet_t), 12, RT_IPC_FLAG_FIFO);
    if (discovery_queue && reply_queue)
    {
        BLE_GATT_SERVICE_INIT_128(service, attributes, ATTR_COUNT,
                                  BLE_GATT_SERVICE_PERM_NOAUTH | BLE_GATT_SERVICE_PERM_UUID_128,
                                  service_uuid);
        handle = sibles_register_svc_128(&service);
        if (handle)
        {
            sibles_register_cbk(handle, get_value, set_value);
            rt_kprintf("[ai-ble] chat service registered\n");
            return 0;
        }
    }
    if (discovery_queue)
        rt_mq_delete(discovery_queue);
    if (reply_queue)
        rt_mq_delete(reply_queue);
    discovery_queue = reply_queue = RT_NULL;
    return -1;
}

void vp_ble_chat_gatt_event(uint16_t event_id, const void *data)
{
    if (!data || !handle)
        return;
    rt_enter_critical();
    if (event_id == BLE_GAP_CONNECTED_IND && !link.connected)
    {
        uint32_t epoch = link.epoch + 1U;
        link = (link_t){.epoch=epoch, .frame_size=20,
                        .conn=((const ble_gap_connect_ind_t *)data)->conn_idx, .connected=1};
    }
    else if (event_id == BLE_GAP_DISCONNECTED_IND &&
             ((const ble_gap_disconnected_ind_t *)data)->conn_idx == link.conn)
    {
        link.connected = link.handshaken = link.data_subscribed = link.status_subscribed = 0;
    }
    else if (event_id == SIBLES_MTU_EXCHANGE_IND)
    {
        const sibles_mtu_exchange_ind_t *mtu = data;
        if (mtu->conn_idx == link.conn && mtu->mtu >= 23U && link.connected)
            link.frame_size = mtu->mtu - 3U < MAX_FRAME ? mtu->mtu - 3U : MAX_FRAME;
    }
    rt_exit_critical();
}

static int send_fragment(const link_t *current, uint8_t type, uint16_t seq,
                         const uint8_t *body, size_t size, unsigned index,
                         rt_tick_t started, rt_tick_t budget)
{
    size_t capacity = current->frame_size - VP_SYNC_MIN_FRAME_SIZE;
    size_t count = size ? (size + capacity - 1U) / capacity : 1U;
    if (count > 255U || index >= count)
        return VP_NET_CHAT_REPLY_INVALID;
    size_t offset = index * capacity;
    size_t payload_len = size - offset < capacity ? size - offset : capacity;
    vp_frame_header_t header = {
        .version=VP_SYNC_VERSION, .message_type=type, .session_id=session_id(current->epoch),
        .sequence=seq, .fragment_index=(uint8_t)index, .fragment_count=(uint8_t)count,
        .payload_length=(uint16_t)payload_len, .cursor=0,
    };
    uint8_t frame[MAX_FRAME];
    size_t written;
    if (vp_frame_encode(&header, body + offset, frame, sizeof(frame), &written) != 0)
        return VP_NET_CHAT_REPLY_INVALID;
    sibles_value_t value = {.hdl=handle, .idx=DATA, .len=(uint16_t)written, .value=frame};
    while ((rt_tick_t)(rt_tick_get() - started) < budget)
    {
        if (!same_link(current))
            return VP_NET_CHAT_REPLY_OFFLINE;
        int result = sibles_write_value(current->conn, &value);
        if (result == value.len)
            return 0;
        if (result < 0)
            return VP_NET_CHAT_REPLY_OFFLINE;
        rt_thread_mdelay(5);
    }
    return VP_NET_CHAT_REPLY_TIMEOUT;
}

static int send_message(const link_t *current, uint8_t type, uint16_t seq,
                        const uint8_t *body, size_t size, rt_tick_t started, rt_tick_t budget)
{
    size_t capacity = current->frame_size - VP_SYNC_MIN_FRAME_SIZE;
    size_t count = size ? (size + capacity - 1U) / capacity : 1U;
    if (count > 255U)
        return VP_NET_CHAT_REPLY_INVALID;
    for (unsigned i = 0; i < count; ++i)
    {
        int status = send_fragment(current, type, seq, body, size, i, started, budget);
        if (status)
            return status;
    }
    return 0;
}

void vp_ble_chat_gatt_poll(void)
{
    packet_t packet;
    if (!discovery_queue || rt_mq_recv(discovery_queue, &packet, sizeof(packet), 0) != RT_EOK)
        return;
    link_t current = snapshot_link();
    vp_frame_header_t header;
    const uint8_t *payload;
    if (packet.epoch != current.epoch || !current.data_subscribed || !current.status_subscribed ||
        vp_frame_decode(packet.bytes, packet.length, &header, &payload) != 0 ||
        header.fragment_count != 1 || header.cursor != 0 ||
        (header.session_id != session_id(current.epoch) &&
         (header.message_type != VP_MSG_GET_PROTOCOL || header.session_id != 0)))
        return;

    /* Limit advertisements and responses to the chat capability. */
    const uint8_t *body;
    uint8_t type;
    if (header.message_type == VP_MSG_GET_PROTOCOL && !header.payload_length)
    {
        static const uint8_t protocol[] = "{\"version\":1,\"capabilities\":[\"ai_chat_v1\"],\"maxFrameSize\":182}";
        body = protocol;
        type = VP_MSG_PROTOCOL_INFO;
    }
    else if (header.message_type == VP_MSG_GET_DEVICE_INFO && !header.payload_length)
    {
        body = info;
        type = VP_MSG_DEVICE_INFO;
    }
    else
    {
        static const uint8_t error[] = "{\"message\":\"Only BLE chat is supported on this service\"}";
        body = error;
        type = VP_MSG_ERROR;
    }
    int status = send_message(&current, type, header.sequence, body, strlen((const char *)body),
                              rt_tick_get(), rt_tick_from_millisecond(2000));
    if (!status && type == VP_MSG_DEVICE_INFO)
    {
        rt_enter_critical();
        if (link.connected && link.epoch == current.epoch && link.data_subscribed && link.status_subscribed)
            link.handshaken = 1;
        rt_exit_critical();
    }
}

static int exchange(const ui_ai_request_t *request, const velapet_snapshot_t *context,
                    ui_ai_result_t *result, uint32_t timeout_ms)
{
    link_t current = snapshot_link();
    if (!current.connected || !current.handshaken || !current.data_subscribed || !current.status_subscribed)
        return VP_NET_CHAT_REPLY_OFFLINE;
    if (conversation_epoch != current.epoch)
    {
        conversation_id[0] = '\0';
        conversation_epoch = current.epoch;
    }
    int prefix = snprintf(request_json, sizeof(request_json), "{\"request_id\":%lu,\"body\":",
                          (unsigned long)request->request_id);
    if (prefix <= 0 || (size_t)prefix >= sizeof(request_json) - 2U ||
        vp_chat_json_encode(request_json + prefix, sizeof(request_json) - (size_t)prefix - 1U,
                            VELAPET_AI_BLE_SERIAL, conversation_id, request, context) != 0)
        return VP_NET_CHAT_REPLY_INVALID;
    size_t size = strlen(request_json);
    request_json[size++] = '}';
    request_json[size] = '\0';
    if (++sequence == 0)
        sequence = 1;

    packet_t packet;
    /* Drain the bounded mailbox before starting the next logical request. */
    for (unsigned i = 0; i < 12U && rt_mq_recv(reply_queue, &packet, sizeof(packet), 0) == RT_EOK; ++i)
        ;
    rt_tick_t started = rt_tick_get(), budget = rt_tick_from_millisecond(timeout_ms);
    int status = send_message(&current, VP_MSG_CHAT_REQUEST, sequence,
                              (const uint8_t *)request_json, size, started, budget);
    if (status)
        return status;

    size_t used = 0;
    unsigned count = 0, received = 0, nack_rounds = 0, tx_retries = 0;
    uint16_t nack_sequence = 0;
    uint8_t peer_nack[4];
    unsigned nack_parts = 0;
    rt_tick_t last_data = rt_tick_get();
    memset(fragments, 0, sizeof(fragments));
    while ((rt_tick_t)(rt_tick_get() - started) < budget)
    {
        if (!same_link(&current))
            return VP_NET_CHAT_REPLY_OFFLINE;
        if (rt_mq_recv(reply_queue, &packet, sizeof(packet), rt_tick_from_millisecond(40)) != RT_EOK)
        {
            if (count && (rt_tick_t)(rt_tick_get() - last_data) >= rt_tick_from_millisecond(800))
            {
                if (nack_rounds++ >= 3)
                    return VP_NET_CHAT_REPLY_TIMEOUT;
                for (unsigned i = 0; i < count; ++i)
                {
                    if (fragments[i].length)
                        continue;
                    const uint8_t nack[] = {(uint8_t)sequence, (uint8_t)(sequence >> 8), (uint8_t)i, 4};
                    status = send_message(&current, VP_MSG_NACK, sequence, nack, sizeof(nack), started, budget);
                    if (status)
                        return status;
                }
                last_data = rt_tick_get();
            }
            continue;
        }
        vp_frame_header_t header;
        const uint8_t *payload;
        if (packet.epoch != current.epoch ||
            vp_frame_decode(packet.bytes, packet.length, &header, &payload) != 0 ||
            header.session_id != session_id(current.epoch) || header.cursor != 0)
            continue;
        if (header.message_type == VP_MSG_NACK)
        {
            if (header.fragment_count == 1 && header.payload_length == 4U)
                memcpy(peer_nack, payload, sizeof(peer_nack));
            else if (header.fragment_count == 2 && header.payload_length == 2U)
            {
                if (header.sequence != nack_sequence)
                {
                    nack_sequence = header.sequence;
                    nack_parts = 0;
                }
                memcpy(peer_nack + 2U * header.fragment_index, payload, 2U);
                nack_parts |= 1U << header.fragment_index;
                if (nack_parts != 3U)
                    continue;
                nack_parts = 0;
            }
            else
                continue;
            if ((uint16_t)(peer_nack[0] | (peer_nack[1] << 8)) != sequence)
                continue;
            if (tx_retries++ >= 8U)
                return VP_NET_CHAT_REPLY_TIMEOUT;
            status = send_fragment(&current, VP_MSG_CHAT_REQUEST, sequence, (const uint8_t *)request_json,
                                   size, peer_nack[2], started, budget);
            if (status)
                return status;
            continue;
        }
        if (header.message_type != VP_MSG_CHAT_RESULT || header.sequence != sequence || !header.payload_length)
            continue;
        if (!count)
            count = header.fragment_count;
        if (header.fragment_count != count)
            return VP_NET_CHAT_REPLY_INVALID;
        unsigned index = header.fragment_index;
        if (fragments[index].length)
        {
            if (fragments[index].length != header.payload_length ||
                memcmp(collected + fragments[index].offset, payload, header.payload_length) != 0)
                return VP_NET_CHAT_REPLY_INVALID;
            continue;
        }
        if (used + header.payload_length > sizeof(collected))
            return VP_NET_CHAT_REPLY_INVALID;
        fragments[index].offset = (uint16_t)used;
        fragments[index].length = header.payload_length;
        memcpy(collected + used, payload, header.payload_length);
        used += header.payload_length;
        last_data = rt_tick_get();
        if (++received == count)
        {
            size_t pos = 0;
            for (unsigned i = 0; i < count; ++i)
            {
                memcpy(complete + pos, collected + fragments[i].offset, fragments[i].length);
                pos += fragments[i].length;
            }
            complete[pos] = '\0';
            status = vp_chat_json_decode_ble(complete, pos, request->request_id, result);
            if (!status)
                memcpy(conversation_id, result->conversation_id, sizeof(conversation_id));
            return status;
        }
    }
    return VP_NET_CHAT_REPLY_TIMEOUT;
}

const vp_net_chat_adapter_t *vp_net_chat_platform(void)
{
    static const vp_net_chat_adapter_t adapter = {ready, exchange};
    return &adapter;
}
#endif
