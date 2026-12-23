#include "ui_particles.h"

#include "ui_internal.h"

#include <stdint.h>

/* 粒子颜色：爱心粉红、星星金黄（浅色主题下均清晰） */
#define COLOR_HEART  0xF26D9C
#define COLOR_STAR   0xF5B940
#define COLOR_STAR2  0xF7D06B

/* UTF-8 字节：♥ / ★ / ☆（源文件编码无关，转义最稳） */
#define TXT_HEART "\xE2\x99\xA5"
#define TXT_STAR  "\xE2\x98\x85"
#define TXT_STAR2 "\xE2\x98\x86"

static void y_exec_cb(void *var, int32_t v)
{
    lv_obj_set_y((lv_obj_t *)var, (lv_coord_t)v);
}

static void x_exec_cb(void *var, int32_t v)
{
    lv_obj_set_x((lv_obj_t *)var, (lv_coord_t)v);
}

static void opa_exec_cb(void *var, int32_t v)
{
    lv_obj_set_style_opa((lv_obj_t *)var, (lv_opa_t)v, 0);
}

/* 删除权归属规则：粒子同时挂"位移 anim"与"淡出 anim"，淡出 anim 的
 * (delay+duration) 严格短于位移 anim 的 duration——位移 ready 触发时
 * 淡出必已结束（lv_anim_get 返 NULL），单点删除、无 ready 竞态。
 * 对象销毁先于动画结束时，LVGL 对象树连带清理，无悬挂。 */
static void particle_done_cb(lv_anim_t *a)
{
    lv_obj_t *label = (lv_obj_t *)a->var;

    if (lv_anim_get(label, opa_exec_cb) == NULL)
    {
        lv_obj_del_async(label);
    }
}

static lv_obj_t *particle_create(lv_obj_t *parent, const char *txt, uint32_t color,
                                 lv_coord_t x, lv_coord_t y)
{
    lv_obj_t *label = lv_label_create(parent);

    lv_label_set_text(label, txt);
    lv_obj_set_style_text_color(label, lv_color_hex(color), 0);
    lv_obj_set_style_text_font(label, ui_font_particle_12(), 0);
    lv_obj_set_pos(label, x, y);
    lv_obj_clear_flag(label, LV_OBJ_FLAG_CLICKABLE);
    return label;
}

void ui_particles_burst(lv_obj_t *parent, lv_coord_t x, lv_coord_t y)
{
    int i;

    if (parent == NULL)
    {
        return;
    }
    for (i = 0; i < 3; i++)
    {
        lv_obj_t *label = particle_create(parent, TXT_HEART, COLOR_HEART,
                                          x + (lv_coord_t)(i - 1) * 12 + lv_rand(-4, 4),
                                          y - 8 + lv_rand(-6, 6));
        lv_anim_t a;
        uint32_t dur = 480U + (uint32_t)i * 40U;

        /* 上飘（最长 anim，持有删除权） */
        lv_anim_init(&a);
        lv_anim_set_var(&a, label);
        lv_anim_set_values(&a, lv_obj_get_y(label), lv_obj_get_y(label) - 36 - (lv_coord_t)i * 6);
        lv_anim_set_time(&a, dur);
        lv_anim_set_exec_cb(&a, y_exec_cb);
        lv_anim_set_ready_cb(&a, particle_done_cb);
        lv_anim_start(&a);

        /* 淡出（总时长 460 < dur，先结束） */
        lv_anim_init(&a);
        lv_anim_set_var(&a, label);
        lv_anim_set_values(&a, LV_OPA_COVER, LV_OPA_0);
        lv_anim_set_time(&a, 460U);
        lv_anim_set_exec_cb(&a, opa_exec_cb);
        lv_anim_start(&a);
    }
}

void ui_particles_rain(lv_obj_t *parent)
{
    lv_coord_t w;
    lv_coord_t h;
    lv_coord_t col_step;
    int i;

    if (parent == NULL)
    {
        return;
    }
    w = lv_obj_get_width(parent);
    h = lv_obj_get_height(parent);
    if (w <= 0 || h <= 0)
    {
        return;
    }
    col_step = w / 10;
    for (i = 0; i < 10; i++)
    {
        lv_obj_t *label = particle_create(parent,
                                          (i % 3 == 2) ? TXT_STAR2 : TXT_STAR,
                                          (i % 2 == 0) ? COLOR_STAR : COLOR_STAR2,
                                          col_step * i + col_step / 2 + lv_rand(-6, 6),
                                          -14);
        lv_anim_t a;
        uint32_t dur = 700U + (uint32_t)lv_rand(0, 400);
        lv_coord_t y_end = h - 10 - lv_rand(0, 30);

        /* 下落（最长 anim，持有删除权） */
        lv_anim_init(&a);
        lv_anim_set_var(&a, label);
        lv_anim_set_values(&a, -14, y_end);
        lv_anim_set_time(&a, dur);
        lv_anim_set_exec_cb(&a, y_exec_cb);
        lv_anim_set_ready_cb(&a, particle_done_cb);
        lv_anim_start(&a);

        /* 横向轻微摇摆（同时结束，不参与删除）。
         * 起点必须取粒子初始 x——写死 0 会把所有星星拉到左边缘（真机 bug） */
        lv_anim_init(&a);
        lv_anim_set_var(&a, label);
        lv_anim_set_values(&a, lv_obj_get_x(label),
                           lv_obj_get_x(label) + lv_rand(-8, 8));
        lv_anim_set_time(&a, dur);
        lv_anim_set_exec_cb(&a, x_exec_cb);
        lv_anim_start(&a);

        /* 落点前淡出：delay+duration = dur-50 < dur，先结束 */
        lv_anim_init(&a);
        lv_anim_set_var(&a, label);
        lv_anim_set_values(&a, LV_OPA_COVER, LV_OPA_0);
        lv_anim_set_time(&a, 250U);
        lv_anim_set_delay(&a, dur - 300U);
        lv_anim_set_exec_cb(&a, opa_exec_cb);
        lv_anim_start(&a);
    }
}
