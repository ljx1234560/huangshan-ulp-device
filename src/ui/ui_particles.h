#ifndef VELAPET_UI_PARTICLES_H
#define VELAPET_UI_PARTICLES_H

/*
 * 粒子特效：点击爱心与庆祝星星雨（12-01 炫酷升级）。
 *
 * 实现：lv_label 渲染符号字体 ♥★☆（ui_font_particle，仅 3 字形约 4KB），
 * 纯样式动画（translate/opa），零图片素材、不走图片解码路径——
 * 与姿态帧 RGB565 路线互补，无 EPIC 断言风险。
 *
 * 生命周期：粒子是模块自建的短命 lv_label，动画结束在 ready 回调里
 * lv_obj_del_async 清理（LVGL 官方回调内删除安全 API）；父容器先于
 * 粒子销毁时，LVGL 对象树连带删除，无悬挂引用。
 */

#include "lvgl.h"

#ifdef __cplusplus
extern "C" {
#endif

/* 点击爱心：在 parent 的 (x, y) 处冒 3 个 ♥，上飘并淡出，约 600ms。 */
void ui_particles_burst(lv_obj_t *parent, lv_coord_t x, lv_coord_t y);

/* 庆祝星星雨：parent 顶部 10 个 ★/☆ 随机位置落下，约 1.0~1.4s。 */
void ui_particles_rain(lv_obj_t *parent);

#ifdef __cplusplus
}
#endif

#endif /* VELAPET_UI_PARTICLES_H */
