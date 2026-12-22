#ifndef STUB_AUDIOTYPES_H
#define STUB_AUDIOTYPES_H

/* 仅供主机测试使用，目标板枚举由 SDK audio_server.h 提供。 */

enum
{
    AUDIO_TYPE_LOCAL_MUSIC = 0,
    AUDIO_TYPE_BT_MUSIC,
};

enum
{
    AUDIO_TX = 0,
    AUDIO_RX,
};

#endif
