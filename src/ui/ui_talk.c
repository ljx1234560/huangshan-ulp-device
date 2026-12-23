#include "ui_talk.h"

#include <stdlib.h>

/*
 * 预设台词表。文本必须与 scripts/gen-voice.py 的 LINES 逐字一致
 * （语音按台词合成，文字语音不同文即翻车）；test-talk-audio.js 校验。
 * voice 字段 = ui_voice_data.h 的 UI_VOICE_* 下标。
 */

static const ui_talk_line_t s_tap[] = {
    {UI_POSE_HAPPY, 2U, "嘿嘿，被你挠到痒痒肉啦！", UI_VOICE_TOUCH_1},
    {UI_POSE_HAPPY, 2U, "哇，是你呀！今天也要元气满满哦！", UI_VOICE_TOUCH_2},
    {UI_POSE_HAPPY, 2U, "再摸摸我嘛，我的电量充到满格啦！", UI_VOICE_TOUCH_3},
};

static const ui_talk_line_t s_dance[] = {
    {UI_POSE_DANCE, 1U, "音乐走起，看我跳舞！", UI_VOICE_DANCE_1},
    {UI_POSE_DANCE, 1U, "充上电了，我们一起摇摆！", UI_VOICE_DANCE_2},
};

static const ui_talk_line_t s_cheer[] = {
    {UI_POSE_CHEER, 2U, "加油加油，你是最棒的！", UI_VOICE_CHEER_1},
    {UI_POSE_CHEER, 2U, "别灰心呀，我永远陪着你！", UI_VOICE_CHEER_2},
    {UI_POSE_CHEER, 2U, "胜利就在前方，冲呀！", UI_VOICE_CHEER_3},
};

/* 对话页离线降级回复：文本与语音严格同文（gen-voice.py chat_* 台词）。 */
static const ui_talk_line_t s_chat_greeting[] = {
    {UI_POSE_HAPPY, 2U, "我在呢～现在联系不上云端，先陪我散散步吧",
     UI_VOICE_CHAT_GREETING},
};
static const ui_talk_line_t s_chat_cheer[] = {
    {UI_POSE_CHEER, 2U, "你今天已经很努力啦！等联网了再让我好好夸夸你",
     UI_VOICE_CHAT_CHEER},
};
static const ui_talk_line_t s_chat_task[] = {
    {UI_POSE_HAPPY, 2U, "去任务页看看还差多少，完成后记得回来领奖励",
     UI_VOICE_CHAT_TASK},
};
static const ui_talk_line_t s_chat_level[] = {
    {UI_POSE_CHEER, 2U, "快升级啦！联网后我可以帮你规划升级路线",
     UI_VOICE_CHAT_LEVEL},
};
static const ui_talk_line_t s_chat_custom[] = {
    {UI_POSE_HAPPY, 2U, "现在联系不上云端，等网络好了再来找我聊天吧",
     UI_VOICE_CHAT_CUSTOM},
};

typedef struct
{
    const ui_talk_line_t *lines;
    uint8_t count;
} talk_group_t;

static const talk_group_t s_groups[UI_TALK_SCENE_COUNT] = {
    {s_tap, (uint8_t)(sizeof(s_tap) / sizeof(s_tap[0]))},
    {s_dance, (uint8_t)(sizeof(s_dance) / sizeof(s_dance[0]))},
    {s_cheer, (uint8_t)(sizeof(s_cheer) / sizeof(s_cheer[0]))},
    {s_chat_greeting, 1U},
    {s_chat_cheer, 1U},
    {s_chat_task, 1U},
    {s_chat_level, 1U},
    {s_chat_custom, 1U},
};

/* 组内轮转游标：首次随机起点，之后顺序前进——n 次点击覆盖全组不重复。 */
static uint8_t s_cursor[UI_TALK_SCENE_COUNT];
static uint8_t s_started[UI_TALK_SCENE_COUNT];

const ui_talk_line_t *ui_talk_next(ui_talk_scene_t scene)
{
    const talk_group_t *group;
    uint8_t index;

    if (scene < 0 || scene >= UI_TALK_SCENE_COUNT)
    {
        return NULL;
    }
    group = &s_groups[scene];
    if (group->count == 0U)
    {
        return NULL;
    }

    if (s_started[scene] == 0U)
    {
        /* 首次取句随机起点（真机 srand 由系统初始化；恒定种子也不影响
         * 正确性，只是每次上电展示顺序一致——现场演示反而更可控）。 */
        s_cursor[scene] = (uint8_t)(rand() % group->count);
        s_started[scene] = 1U;
    }
    index = s_cursor[scene];
    s_cursor[scene] = (uint8_t)((index + 1U) % group->count);
    return &group->lines[index];
}
