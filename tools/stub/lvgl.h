#ifndef STUB_LVGL_H
#define STUB_LVGL_H

/*
 * 最小 LVGL v8 语法检查桩：仅供 gcc -fsyntax-only 对无 LVGL 依赖逻辑的
 * UI 模块（ui_talk 等）做编译检查，不含任何实现语义。
 * 真实字段以 SDK/vendor/lvgl 为准——禁止基于本桩推断 LVGL 字段/API
 * （2026-12 stub 语义失真教训：本地桩写出 y0/不存在的 API，漏检真机错误）。
 */

#include <stdint.h>

typedef uint8_t lv_opa_t;
typedef int16_t lv_coord_t;

typedef struct
{
    const void *data;
} lv_img_dsc_t;

#endif
