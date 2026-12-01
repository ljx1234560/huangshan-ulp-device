#include <rtthread.h>

#if defined(VELAPET_AI_HTTP) && !defined(VELAPET_UI_AI_MOCK)
#include "vp_chat_json.h"
#include <vp_chat_http_local.h>
#include <mbedtls/ctr_drbg.h>
#include <mbedtls/entropy.h>
#include <mbedtls/ssl.h>
#include <mbedtls/x509_crt.h>
#ifdef VP_CHAT_HTTP_HOST_TEST
#include <mbedtls/net_sockets.h>
#else
#include <mbedtls/net_sockets.h>
#include <netdev.h>
/* The locked SDK exports this RT-Thread port function, rather than the upstream wrapper. */
extern int net_set_nonblock(int fd);
#endif
#include <stdio.h>
#include <string.h>
#include <time.h>

#define MAX_HEADERS 2048U

/* All buffers and the remembered conversation belong to the one AI worker. */
static char request_json[VP_CHAT_JSON_BYTES];
static char response[MAX_HEADERS + VP_CHAT_JSON_BYTES];
static char conversation_id[UI_AI_ID_LEN];

static int configured(void)
{
    /* Values are supplied by the ignored local build header, not by BLE or UI.
       Reject CR/LF and other delimiters before constructing HTTP headers. */
    const char *host = VP_CHAT_HTTP_HOST;
    const char *port = VP_CHAT_HTTP_PORT;
    const char *token = VP_CHAT_HTTP_TOKEN;
    if (!host[0] || strlen(host) > 127U || !port[0] || strlen(port) > 5U ||
        !token[0] || strlen(token) > 128U || !VP_CHAT_HTTP_DEVICE_ID[0] ||
        strlen(VP_CHAT_HTTP_DEVICE_ID) > 64U || !VP_CHAT_HTTP_CA_PEM[0])
        return 0;
    while (*host)
    {
        char ch = *host++;
        if (!(ch == '.' || ch == '-' || (ch >= 'a' && ch <= 'z') ||
              (ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9')))
            return 0;
    }
    while (*port)
    {
        if (*port < '0' || *port > '9')
            return 0;
        ++port;
    }
    while (*token)
    {
        unsigned char ch = (unsigned char)*token++;
        if (ch < 33U || ch > 126U)
            return 0;
    }
    return 1;
}

static int ready(void)
{
#ifdef VP_CHAT_HTTP_HOST_TEST
    return configured();
#else
    struct netdev *device = netdev_default;
    return device && netdev_is_up(device) && netdev_is_link_up(device) && configured();
#endif
}

static int compare_x509_time(const mbedtls_x509_time *a, const mbedtls_x509_time *b)
{
    const int av[] = {a->year, a->mon, a->day, a->hour, a->min, a->sec};
    const int bv[] = {b->year, b->mon, b->day, b->hour, b->min, b->sec};
    for (unsigned i = 0; i < sizeof(av) / sizeof(av[0]); ++i)
    {
        if (av[i] != bv[i])
            return av[i] < bv[i] ? -1 : 1;
    }
    return 0;
}

static int verify_date(void *context, mbedtls_x509_crt *cert, int depth, uint32_t *flags)
{
    const mbedtls_x509_time *now = context;
    (void)depth;
    if (compare_x509_time(now, &cert->valid_from) < 0)
        *flags |= MBEDTLS_X509_BADCERT_FUTURE;
    if (compare_x509_time(now, &cert->valid_to) > 0)
        *flags |= MBEDTLS_X509_BADCERT_EXPIRED;
    return 0;
}

static int within_budget(rt_tick_t started, rt_tick_t budget)
{
    return (rt_tick_t)(rt_tick_get() - started) < budget;
}

static int should_retry(int ret)
{
    return ret == MBEDTLS_ERR_SSL_WANT_READ || ret == MBEDTLS_ERR_SSL_WANT_WRITE;
}

static int write_all(mbedtls_ssl_context *tls, const char *data, size_t length,
                     rt_tick_t started, rt_tick_t budget)
{
    while (length && within_budget(started, budget))
    {
        int n = mbedtls_ssl_write(tls, (const unsigned char *)data, length);
        if (should_retry(n))
        {
            rt_thread_mdelay(10);
            continue;
        }
        if (n <= 0)
            return VP_NET_CHAT_REPLY_OFFLINE;
        data += n;
        length -= (size_t)n;
    }
    return length ? VP_NET_CHAT_REPLY_TIMEOUT : 0;
}

static int header_is(const char *line, const char *key)
{
    while (*key)
    {
        char ch = *line++;
        if (ch >= 'A' && ch <= 'Z')
            ch = (char)(ch - 'A' + 'a');
        if (ch != *key++)
            return 0;
    }
    return *line == ':';
}

static int decode_http_headers(const char *headers, const char *end, size_t *body_size)
{
    if ((strncmp(headers, "HTTP/1.1 ", 9) != 0 && strncmp(headers, "HTTP/1.0 ", 9) != 0) ||
        headers[9] < '1' || headers[9] > '5' || headers[10] < '0' || headers[10] > '9' ||
        headers[11] < '0' || headers[11] > '9' || headers[12] != ' ')
        return VP_NET_CHAT_REPLY_INVALID;
    int status = (headers[9] - '0') * 100 + (headers[10] - '0') * 10 + headers[11] - '0';
    if (status == 502 || status == 503)
        return VP_NET_CHAT_REPLY_OFFLINE;
    if (status == 504)
        return VP_NET_CHAT_REPLY_TIMEOUT;
    if (status != 200)
        return status;

    int have_length = 0;
    *body_size = 0;
    const char *line = strstr(headers, "\r\n");
    while (line && line < end)
    {
        line += 2;
        if (line >= end)
            break;
        const char *next = strstr(line, "\r\n");
        if (!next || next > end)
            return VP_NET_CHAT_REPLY_INVALID;
        if (header_is(line, "transfer-encoding") || header_is(line, "content-encoding"))
            return VP_NET_CHAT_REPLY_INVALID;
        if (header_is(line, "content-length"))
        {
            if (have_length)
                return VP_NET_CHAT_REPLY_INVALID;
            have_length = 1;
            const char *p = line + sizeof("content-length");
            while (p < next && (*p == ' ' || *p == '\t'))
                ++p;
            if (p == next)
                return VP_NET_CHAT_REPLY_INVALID;
            while (p < next)
            {
                if (*p < '0' || *p > '9')
                    return VP_NET_CHAT_REPLY_INVALID;
                *body_size = *body_size * 10U + (size_t)(*p++ - '0');
                if (*body_size >= VP_CHAT_JSON_BYTES)
                    return VP_NET_CHAT_REPLY_INVALID;
            }
        }
        line = next;
    }
    return have_length && *body_size != 0U ? 0 : VP_NET_CHAT_REPLY_INVALID;
}

static int read_reply(mbedtls_ssl_context *tls, rt_tick_t started, rt_tick_t budget,
                      ui_ai_result_t *result)
{
    size_t used = 0, offset = 0, expected = 0;
    while (within_budget(started, budget))
    {
        size_t capacity = offset ? offset + expected : MAX_HEADERS;
        int n = mbedtls_ssl_read(tls, (unsigned char *)response + used, capacity - used);
        if (should_retry(n))
        {
            rt_thread_mdelay(10);
            continue;
        }
        if (n <= 0)
            return VP_NET_CHAT_REPLY_OFFLINE;
        used += (size_t)n;
        response[used] = '\0';
        if (!offset)
        {
            const char *end = strstr(response, "\r\n\r\n");
            if (!end)
            {
                if (used == MAX_HEADERS)
                    return VP_NET_CHAT_REPLY_INVALID;
                continue;
            }
            if (end - response < 13)
                return VP_NET_CHAT_REPLY_INVALID;
            int status = decode_http_headers(response, end, &expected);
            if (status)
                return status;
            offset = (size_t)(end + 4 - response);
        }
        if (used >= offset + expected)
        {
            if (used != offset + expected)
                return VP_NET_CHAT_REPLY_INVALID;
            return vp_chat_json_decode(response + offset, expected, result);
        }
    }
    return VP_NET_CHAT_REPLY_TIMEOUT;
}

static int exchange(const ui_ai_request_t *request, const velapet_snapshot_t *snapshot,
                    ui_ai_result_t *result, uint32_t timeout_ms)
{
    if (!ready())
        return VP_NET_CHAT_REPLY_OFFLINE;
    time_t timestamp = time(NULL);
    const struct tm *utc = gmtime(&timestamp);
    if (!utc || utc->tm_year < 125)
        return VP_NET_CHAT_REPLY_OFFLINE; /* The RTC must be set for certificate checks. */
    mbedtls_x509_time now = {utc->tm_year + 1900, utc->tm_mon + 1, utc->tm_mday,
                            utc->tm_hour, utc->tm_min, utc->tm_sec};

    int status = vp_chat_json_encode(request_json, sizeof(request_json), VP_CHAT_HTTP_DEVICE_ID,
                                     conversation_id, request, snapshot);
    if (status)
        return status;
    char header[512];
    const size_t request_size = strlen(request_json);
    int header_len = snprintf(header, sizeof(header),
                              "POST /api/v1/chat HTTP/1.1\r\nHost: %s:%s\r\n"
                              "X-VelaPet-Token: %s\r\nContent-Type: application/json\r\n"
                              "Accept: application/json\r\nAccept-Encoding: identity\r\n"
                              "Connection: close\r\nContent-Length: %u\r\n\r\n",
                              VP_CHAT_HTTP_HOST, VP_CHAT_HTTP_PORT, VP_CHAT_HTTP_TOKEN,
                              (unsigned)request_size);
    if (header_len <= 0 || (size_t)header_len >= sizeof(header))
        return VP_NET_CHAT_REPLY_INVALID;

    rt_tick_t started = rt_tick_get();
    rt_tick_t budget = rt_tick_from_millisecond((rt_int32_t)timeout_ms);
    static mbedtls_net_context network;
    static mbedtls_ssl_context tls;
    static mbedtls_ssl_config config;
    static mbedtls_x509_crt ca;
    static mbedtls_entropy_context entropy;
    static mbedtls_ctr_drbg_context random;
    mbedtls_net_init(&network);
    mbedtls_ssl_init(&tls);
    mbedtls_ssl_config_init(&config);
    mbedtls_x509_crt_init(&ca);
    mbedtls_entropy_init(&entropy);
    mbedtls_ctr_drbg_init(&random);

    status = VP_NET_CHAT_REPLY_INVALID;
    if (mbedtls_x509_crt_parse(&ca, (const unsigned char *)VP_CHAT_HTTP_CA_PEM,
                               strlen(VP_CHAT_HTTP_CA_PEM) + 1U) != 0 ||
        mbedtls_ctr_drbg_seed(&random, mbedtls_entropy_func, &entropy,
                             (const unsigned char *)"velapet-ai", 10) != 0 ||
        mbedtls_ssl_config_defaults(&config, MBEDTLS_SSL_IS_CLIENT, MBEDTLS_SSL_TRANSPORT_STREAM,
                                    MBEDTLS_SSL_PRESET_DEFAULT) != 0)
        goto cleanup;
    mbedtls_ssl_conf_authmode(&config, MBEDTLS_SSL_VERIFY_REQUIRED);
    mbedtls_ssl_conf_ca_chain(&config, &ca, NULL);
    mbedtls_ssl_conf_verify(&config, verify_date, &now);
    mbedtls_ssl_conf_rng(&config, mbedtls_ctr_drbg_random, &random);
    if (mbedtls_ssl_setup(&tls, &config) != 0 ||
        mbedtls_ssl_set_hostname(&tls, VP_CHAT_HTTP_HOST) != 0)
        goto cleanup;

    status = VP_NET_CHAT_REPLY_OFFLINE;
    if (mbedtls_net_connect(&network, VP_CHAT_HTTP_HOST, VP_CHAT_HTTP_PORT, MBEDTLS_NET_PROTO_TCP) != 0)
    {
        /* The SDK port closes failed descriptors without resetting fd. */
        mbedtls_net_init(&network);
        goto cleanup;
    }
#ifdef VP_CHAT_HTTP_HOST_TEST
    if (mbedtls_net_set_nonblock(&network) != 0)
#else
    if (net_set_nonblock(network.fd) != 0)
#endif
        goto cleanup;
    mbedtls_ssl_set_bio(&tls, &network, mbedtls_net_send, mbedtls_net_recv, NULL);

    int ret;
    do
    {
        if (!within_budget(started, budget))
        {
            status = VP_NET_CHAT_REPLY_TIMEOUT;
            goto cleanup;
        }
        ret = mbedtls_ssl_handshake(&tls);
        if (should_retry(ret))
            rt_thread_mdelay(10);
    } while (should_retry(ret));
    if (ret != 0 || mbedtls_ssl_get_verify_result(&tls) != 0)
    {
        status = VP_NET_CHAT_REPLY_INVALID;
        goto cleanup;
    }
    status = write_all(&tls, header, (size_t)header_len, started, budget);
    if (!status)
        status = write_all(&tls, request_json, request_size, started, budget);
    if (!status)
        status = read_reply(&tls, started, budget, result);
    if (!status)
        memcpy(conversation_id, result->conversation_id, sizeof(conversation_id));

cleanup:
    mbedtls_ssl_free(&tls);
    mbedtls_ssl_config_free(&config);
    mbedtls_net_free(&network);
    mbedtls_x509_crt_free(&ca);
    mbedtls_ctr_drbg_free(&random);
    mbedtls_entropy_free(&entropy);
    return status;
}

const vp_net_chat_adapter_t *vp_net_chat_platform(void)
{
    static const vp_net_chat_adapter_t adapter = {ready, exchange};
    return &adapter;
}
#endif
