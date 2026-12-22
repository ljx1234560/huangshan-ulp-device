#ifndef VELAPET_UI_ANIM_H
#define VELAPET_UI_ANIM_H

#include "lvgl.h"

/*
 * 前端动效模块（规格见 docs/animation-design.md）。
 * 双路径：当前皮肤配置了姿态帧组（VELAPET_UI_POSE_FRAMES=1 且帧数据在库）时，
 * 动作走 ui_frame_seq 帧轮播 —— 部位在动（耳朵/尾巴/四肢逐帧变化），整图不位移；
 * 无帧组时回退整图样式变换动画（呼吸 translate 微漂移等）。动画只使用样式变换
 * （zoom/angle/translate/opa），不改动布局；动作动画结束后自动重启待机呼吸；
 * transform 样式需要 LVGL v8.2+，低版本编译时自动降级为位移 + 淡入
 *（呼吸退化为透明度呼吸）。
 */

/* A4 待机呼吸：zoom 256->264 循环（低版本为透明度呼吸）。 */
void ui_anim_breathe(lv_obj_t *obj);

/* A1 单击开心跳两下（约 600ms），结束自动重启呼吸。 */
void ui_anim_happy(lv_obj_t *obj);

/* A2 双击跳舞：摇摆 +-15 度 + 弹跳，约 2 秒，结束自动重启呼吸。 */
void ui_anim_dance(lv_obj_t *obj);

/* A5 弹跳欢呼两连跳（约 600ms），可用于任意卡片。 */
void ui_anim_cheer(lv_obj_t *obj);

/* 转圈出场（8 帧 x 110ms x 2 圈 ~= 1.76s），结束自动重启呼吸。 */
void ui_anim_spin(lv_obj_t *obj);

/* 换肤成功后请求一次转圈出场：ui_skin.c 调用，置内部标志。 */
void ui_anim_request_spin(void);

/* 舞台创建统一入口：有待出场请求则转圈一圈再入呼吸，否则直接呼吸。
 * ui_home.c 舞台创建处替代直接的 ui_anim_breathe。 */
void ui_anim_enter_stage(lv_obj_t *obj);

/* A8/A9 淡入（220ms）；from_x 非 0 时叠加自右向左的横滑进入。 */
void ui_anim_fade_in(lv_obj_t *obj, lv_coord_t from_x);

/* 清空对象上的全部动画并复位样式（切页/销毁时调用）。 */
void ui_anim_stop(lv_obj_t *obj);

/* 单击/双击/长按判别绑定：单击走 250ms 时间窗（规格第 3 节），长按为
 * LVGL 原生 LONG_PRESSED（与 CLICKED 互斥，持续按住只触发一次）。
 * single_cb / double_cb / long_cb 均允许为 NULL；obj 销毁时自动清理。
 * 若 obj 的子对象需要参与命中，请先对子树加 LV_OBJ_FLAG_EVENT_BUBBLE。 */
void ui_anim_bind_tap(lv_obj_t *obj,
                      void (*single_cb)(lv_obj_t *obj),
                      void (*double_cb)(lv_obj_t *obj),
                      void (*long_cb)(lv_obj_t *obj));

#endif
