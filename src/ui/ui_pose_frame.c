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
 * 节奏化后动画有"弹性"。呼吸曲线：吸气快（0→3px 六步共 1.32s）、
 * 呼气慢（3→0px 六步共 1.68s），3s 周期对齐整图版；12 帧 0.5px
 * 步进亚像素渐变，相邻最大差 0.5px 无台阶（11-29 二阶段升级）。
 * 表长度必须 >= 各动作帧数（count_table），多余项不会被读取。 */
static const uint16_t g_dur_default_breathe[] = {220, 220, 220, 220, 220, 220, 280, 280, 280, 280, 280, 280};
static const uint16_t g_dur_default_happy[] = {180, 120};
/* 跳舞 12 帧 = 6 关键帧 + 6 补间帧（make-dance-tweens.js 环形闭合）：
 * K 80ms 关键姿态停留 / T 40ms 快速带过（半透明叠加=运动模糊），
 * 720ms/圈 x 3 圈 ~= 2.16s。 */
static const uint16_t g_dur_default_dance[] = {80, 40, 80, 40, 80, 40, 80, 40, 80, 40, 80, 40};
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
