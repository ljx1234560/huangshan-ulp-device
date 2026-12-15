#ifndef VELAPET_UI_POSE_FRAME_H
#define VELAPET_UI_POSE_FRAME_H

/*
 * 姿态帧组查询层：把管线生成的动作帧组暴露给动效模块。
 *
 * 帧组规格（docs/animation-design.md 4.1/第 4 节）：
 *   呼吸 12 帧整像素渐变+屏息节奏 / 开心跳 2 帧 / 欢呼 3 帧 / 跳舞 12 帧，
 *   每帧 220x176 RGB565（LV_IMG_CF_TRUE_COLOR，小端），与皮肤主图
 *   gen-skin-rgb565.py 同格式同解码器——真机直接 blit，不经 TJpgDec
 *   软解码，规避 RAW JPG 路径的 EPIC 断言风险（硬件 2026-11-29 复核结论）。
 *   呼吸 12 帧 = 程序化整像素位移 0→3→0px（1px 步进+顶/底停留，
 *   make-breathe-frame.js），零混合零重影（12-15 重影修复：0.5px 亚像素
 *   =上下两行 50% 混合，卡通描边重影，已废）。
 *   跳舞 12 帧 = 6 AI 关键帧 + 6 AI 真中间帧（12-15 双杀定稿：blend 补间
 *   =两姿态各 50% 叠加=双重曝光重影，已废；真中间帧由相邻两关键帧
 *   双参考图生图逐张生成，姿态为半程真实图画，零叠加零重影）。
 *
 * 数据由 scripts/gen-pose-rgb565.py 从 assets/poses/<skin_id>/ 生成到
 * src/ui/assets/ui_pose_img_data.c/.h；VELAPET_UI_POSE_FRAMES=1 时编译进固件
 * （依赖 VELAPET_UI_SKIN_IMAGES=1：帧 1 直接引用主图 dsc）。
 *
 * 帧播放器 ui_frame_seq_play/stop/active 接受舞台容器或 lv_img 对象：
 * 传入容器时自动解析其直接子对象中第一个 lv_img（只查一层，不递归；
 * ui_home.c 点击回调传 stage 的场景）。
 */

#include "lvgl.h"

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* 动作枚举：顺序即帧表第二维下标，勿插入只可追加 */
typedef enum
{
    UI_POSE_BREATHE = 0, /* 呼吸（无限循环） */
    UI_POSE_HAPPY,       /* 单击开心跳 */
    UI_POSE_DANCE,       /* 双击跳舞 */
    UI_POSE_CHEER,       /* 签到/达标欢呼 */
    UI_POSE_SPIN,        /* 转圈出场（换肤后舞台创建时一次） */
    UI_POSE_ACTION_COUNT
} ui_pose_action_t;

/* 帧表最大帧数 = 呼吸 12 帧（含主图复用的停留帧） */
#define UI_POSE_MAX_FRAMES 12U

/* 取某皮肤某动作的帧指针数组；*count 回写帧数。
 * 开关未开 / 素材越界 / 该组合无帧组时返回 NULL（调用方回退整图动画）。 */
const lv_img_dsc_t *const *ui_pose_frames(uint8_t skin_index,
                                          ui_pose_action_t action,
                                          uint8_t *count);

/* 取某皮肤某动作的每帧停留时长表（count 个 ms 值）；NULL = 用统一时长。
 * 缓入缓出节奏（落点停长、过渡快），消除均匀硬切的割裂感（11-29 真机反馈）。
 * 返回表长度 >= ui_pose_frames 的 *count；仅 default 皮肤有节奏表，
 * 其余皮肤返回 NULL 走统一时长回退。 */
const uint16_t *ui_pose_durations(uint8_t skin_index, ui_pose_action_t action);

/* 1 = 姿态帧数据已编译进固件；0 = 无帧模式 */
int ui_pose_frames_ready(void);

#ifdef __cplusplus
}
#endif

#endif /* VELAPET_UI_POSE_FRAME_H */
