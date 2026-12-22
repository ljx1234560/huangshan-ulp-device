#ifndef STUB_AUDIOSERVER_H
#define STUB_AUDIOSERVER_H

/*
 * SiFli audio_server 客户端 API 桩：签名对照 SDK 官方范例
 * middleware/audio/audio_local_music/audio_test_api.c。
 * 真机字段/枚举以 SDK audio_server.h 为准；本地桩只做 -fsyntax-only。
 */

#include <stdint.h>
#include "audio_types.h"

typedef void *audio_client_t;
#define AUDIO_DEVICE_SPEAKER 0
#define AUDIO_IOCTL_BYTES_IN_CACHE 3

typedef enum
{
    as_callback_cmd_cache_half_empty = 0,
    as_callback_cmd_cache_empty,
    as_callback_cmd_stopped,
} audio_server_callback_cmt_t;

typedef int (*audio_server_callback_t)(audio_server_callback_cmt_t cmd,
                                       void *callback_userdata,
                                       uint32_t reserved);

typedef struct
{
    uint8_t write_bits_per_sample;
    uint8_t write_channnel_num; /* SDK 原拼写（三个 n），勿"修正" */
    uint32_t write_samplerate;
    uint32_t write_cache_size;
    uint8_t read_bits_per_sample;
    uint8_t read_channnel_num;
    uint32_t read_samplerate;
    uint32_t read_cache_size;
} audio_parameter_t;

void *audio_open(int type, int dir, const audio_parameter_t *config,
                 audio_server_callback_t cb, void *userdata);
int audio_write(void *client, const uint8_t *data, uint32_t len);
audio_client_t audio_open2(int type, int dir, audio_parameter_t *config,
                           audio_server_callback_t cb, void *userdata, int device);
int audio_ioctl(audio_client_t client, int cmd, void *parameter);
int audio_close(void *client);
int audio_server_set_public_volume(uint8_t volume);

#endif
