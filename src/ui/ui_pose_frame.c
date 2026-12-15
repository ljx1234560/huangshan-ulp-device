#include "ui_pose_frame.h"

#include "ui_skin_image.h"

#include <stddef.h>

#if VELAPET_UI_POSE_FRAMES
#include "ui_pose_img_data.h"
#endif

int ui_pose_frames_ready(void)
{
#if VELAPET_UI_POSE_FRAMES
    return 1;
#else
    return 0;
#endif
}

/* 每帧停留时长表（ms）：缓入缓出节奏（11-29 割裂感修复）。
 * 落点帧停长、过渡帧快——均匀硬切让每处帧间突变同等刺眼，
 * 节奏化后动画有"弹性"。呼吸曲线：吸气快（0→3px 三步共 0.66s）、
 * 顶部屏息（0.66s）、呼气慢（3→0px 三步共 0.84s）、底部休息
 * （1.34s），3s 周期对齐整图版；12 帧整像素位移序列（12-15 重影
 * 修复：0.5px 亚像素=上下两行 50% 混合，卡通描边重影，已废）。
 * 表长度必须 >= 各动作帧数（count_table），多余项不会被读取。 */
static const uint16_t g_dur_default_breathe[] = {220, 220, 220, 220, 220, 220, 280, 280, 280, 280, 280, 280};
static const uint16_t g_dur_default_happy[] = {180, 120};
/* 跳舞 12 帧 = 6 AI 关键帧 + 6 AI 真中间帧（12-15 双杀定稿：
 * blend 补间 = 两姿态各 50% 叠加 = 双重曝光重影，已废；真中间帧由
 * 相邻两关键帧双参考图生图逐张生成，姿态为"半程"真实图画，零叠加。
 * K 80ms 关键姿态停留 / M 60ms 过渡带过，840ms/圈 x 3 圈 ~= 2.52s。 */
static const uint16_t g_dur_default_dance[] = {80, 60, 80, 60, 80, 60, 80, 60, 80, 60, 80, 60};
static const uint16_t g_dur_default_cheer[] = {200, 90, 140};

static const uint16_t *const g_durations[UI_SKIN_COUNT][UI_POSE_ACTION_COUNT] = {
    { /* default */
        g_dur_default_breathe, g_dur_default_happy,
        g_dur_default_dance,   g_dur_default_cheer,
    },
    { NULL, NULL, NULL, NULL }, /* sport_blue：无帧素材，统一时长回退 */
    { NULL, NULL, NULL, NULL }, /* flame_red */
    { NULL, NULL, NULL, NULL }, /* star_purple */
    { NULL, NULL, NULL, NULL }, /* rainbow */
};

const uint16_t *ui_pose_durations(uint8_t skin_index, ui_pose_action_t action)
{
#if VELAPET_UI_POSE_FRAMES
    if (skin_index >= UI_SKIN_COUNT || (unsigned)action >= UI_POSE_ACTION_COUNT)
    {
        return NULL;
    }
    return g_durations[skin_index][action];
#else
    (void)skin_index;
    (void)action;
    return NULL;
#endif
}

const lv_img_dsc_t *const *ui_pose_frames(uint8_t skin_index,
                                          ui_pose_action_t action,
                                          uint8_t *count)
{
#if VELAPET_UI_POSE_FRAMES
    uint8_t n;

    if (skin_index >= UI_SKIN_COUNT || (unsigned)action >= UI_POSE_ACTION_COUNT)
    {
        return NULL;
    }
    n = ui_pose_count_table[skin_index][action];
    if (count != NULL)
    {
        *count = n;
    }
    if (n == 0U)
    {
        return NULL;
    }
    return ui_pose_frame_table[skin_index][action];
#else
    (void)skin_index;
    (void)action;
    if (count != NULL)
    {
        *count = 0U;
    }
    return NULL;
#endif
}
