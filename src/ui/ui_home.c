#include "ui_internal.h"

#include "ui_audio.h"
#include "ui_talk.h"

#include <stdio.h>
#include <string.h>

#define BUBBLE_SHOW_MS 3200U /* 气泡停留时长（覆盖文本阅读，语音异步收尾） */

static lv_obj_t *s_name;
static lv_obj_t *s_level;
static lv_obj_t *s_exp_text;
static lv_obj_t *s_exp_bar;
static lv_obj_t *s_today_chip;
static lv_obj_t *s_steps_chip;
static lv_obj_t *s_checkin_chip;
static lv_obj_t *s_pet_avatar;
static lv_obj_t *s_bubble;            /* 宠物台词气泡（hero 顶部浮层） */
static lv_timer_t *s_bubble_timer;

/* ---------------- 台词气泡 ---------------- */

static void bubble_opa_exec_cb(void *var, int32_t v)
{
    lv_obj_set_style_opa((lv_obj_t *)var, (lv_opa_t)v, 0);
}

static void bubble_hide_timer_cb(lv_timer_t *timer)
{
    lv_anim_t a;

    /* LVGL deletes this one-shot timer after the callback returns. */
    if (timer == s_bubble_timer)
        s_bubble_timer = NULL;
    if (s_bubble == NULL)
    {
        return;
    }
    /* 淡出 200ms 后隐藏（模式同 ui_anim_fade_in 的 opa 动画） */
    lv_anim_init(&a);
    lv_anim_set_var(&a, s_bubble);
    lv_anim_set_values(&a, LV_OPA_COVER, LV_OPA_0);
    lv_anim_set_time(&a, 200);
    lv_anim_set_exec_cb(&a, bubble_opa_exec_cb);
    lv_anim_start(&a);
}

static void bubble_show(const char *text)
{
    if (s_bubble == NULL)
    {
        return;
    }
    lv_anim_del(s_bubble, NULL); /* 打断进行中的淡出 */
    lv_obj_set_style_opa(s_bubble, LV_OPA_COVER, 0);
    lv_obj_clear_flag(s_bubble, LV_OBJ_FLAG_HIDDEN);
    lv_label_set_text(lv_obj_get_child(s_bubble, 0), text);
    if (s_bubble_timer == NULL)
    {
        s_bubble_timer = lv_timer_create(bubble_hide_timer_cb,
                                         BUBBLE_SHOW_MS, NULL);
        if (s_bubble_timer != NULL)
            lv_timer_set_repeat_count(s_bubble_timer, 1);
    }
    else
    {
        lv_timer_reset(s_bubble_timer);
    }
}

/* ---------------- 点击场景：动作 + 粒子 + 文字 + 语音联动 ---------------- */

/* 触发一句预设组合（ui_talk 取句 -> 气泡 + 语音；动作/粒子由各场景回调自定）。 */
static void pet_talk(ui_talk_scene_t scene)
{
    const ui_talk_line_t *line = ui_talk_next(scene);

    if (line == NULL)
    {
        return;
    }
    bubble_show(line->text);
    ui_audio_play(line->voice); /* 异步播放，文字/动作立即生效 */
}

static void task_cb(lv_event_t *e)
{
    (void)e;
    ui_note_event("HOME->任务");
    ui_nav_defer(velapet_ui_show_task);
}

static void chat_cb(lv_event_t *e)
{
    (void)e;
    ui_note_event("HOME->AI");
    ui_nav_defer(velapet_ui_show_chat);
}

static void image_cb(lv_event_t *e)
{
    (void)e;
    ui_note_event("HOME->形象");
    ui_nav_defer(velapet_ui_show_pet_image);
}

static void skin_cb(lv_event_t *e)
{
    (void)e;
    ui_note_event("HOME->皮肤");
    ui_nav_defer(velapet_ui_show_skin);
}

/* 宠物子树点击事件冒泡到舞台，统一由 tap 判别器处理（规格 A1/A2）。 */
static void enable_event_bubble(lv_obj_t *obj)
{
    int32_t i;

    lv_obj_add_flag(obj, LV_OBJ_FLAG_EVENT_BUBBLE);
    for (i = 0; i < lv_obj_get_child_cnt(obj); i++)
    {
        enable_event_bubble(lv_obj_get_child(obj, i));
    }
}

static void pet_single_cb(lv_obj_t *obj)
{
    lv_area_t ac;
    lv_area_t ap;
    lv_coord_t cx;
    lv_coord_t cy;

    ui_note_event("PET_TAP1");
    ui_anim_happy(obj);
    /* 点击爱心：从宠物头顶冒出（坐标换算到父容器系） */
    lv_obj_get_coords(obj, &ac);
    lv_obj_get_coords(lv_obj_get_parent(obj), &ap);
    cx = (ac.x1 + ac.x2) / 2 - ap.x1;
    cy = ac.y1 - ap.y1 + 8;
    ui_particles_burst(lv_obj_get_parent(obj), cx, cy);
    pet_talk(UI_TALK_SCENE_TAP);
}

static void pet_double_cb(lv_obj_t *obj)
{
    ui_note_event("PET_TAP2");
    ui_anim_dance(obj);
    pet_talk(UI_TALK_SCENE_DANCE);
}

/* 长按：欢呼 + 星星雨 + 鼓励台词（第三点击场景）。 */
static void pet_long_cb(lv_obj_t *obj)
{
    ui_note_event("PET_LONG");
    ui_anim_cheer(obj);
    ui_particles_rain(lv_obj_get_parent(obj));
    pet_talk(UI_TALK_SCENE_CHEER);
}

static const char *skin_display_name(const char *skin)
{
    return ui_skin_display_name(skin);
}

void ui_home_create(void)
{
    const VelaPetTheme *theme = ui_get_current_theme();

    g_ui_root = ui_create_page();
    ui_create_title(g_ui_root, "VelaPet", 0);

    /* 宠物舞台：优先整帧 JPG 场景图（VELAPET_UI_SKIN_IMAGES=1），否则几何替身 */
    lv_obj_t *hero = lv_obj_create(g_ui_root);
    lv_obj_remove_style_all(hero);
    lv_obj_set_size(hero, LV_PCT(100), 186);
    lv_obj_t *stage = lv_obj_create(hero);
    lv_obj_remove_style_all(stage);
    lv_obj_set_size(stage, 220, 176);
    lv_obj_clear_flag(stage, LV_OBJ_FLAG_SCROLLABLE);
    {
        const velapet_snapshot_t *snap = velapet_service_snapshot();
        int skin_index = (snap != NULL)
                             ? ui_skin_image_index_of(snap->current_skin) : -1;
        const lv_img_dsc_t *full =
            (skin_index >= 0) ? ui_skin_image_full((uint8_t)skin_index) : NULL;

        if (full != NULL)
        {
            s_pet_avatar = lv_img_create(stage);
            lv_img_set_src(s_pet_avatar, full);
        }
        else
        {
            s_pet_avatar = ui_create_pet_avatar(stage, 220, 176);
        }
    }
    lv_obj_center(s_pet_avatar);
    lv_obj_center(stage);
    /* A1/A2/A3：单击开心、双击跳舞、长按欢呼；A4：待机呼吸。 */
    enable_event_bubble(stage);
    ui_anim_bind_tap(stage, pet_single_cb, pet_double_cb, pet_long_cb);
    ui_anim_enter_stage(s_pet_avatar);

    /* 台词气泡：hero 顶部浮层（不参与布局、不挡舞台点击）。 */
    s_bubble = lv_obj_create(hero);
    lv_obj_remove_style_all(s_bubble);
    lv_obj_set_size(s_bubble, LV_PCT(88), LV_SIZE_CONTENT);
    lv_obj_align(s_bubble, LV_ALIGN_TOP_MID, 0, 2);
    lv_obj_set_style_bg_color(s_bubble, theme->card_color, 0);
    lv_obj_set_style_bg_opa(s_bubble, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(s_bubble, 12, 0);
    lv_obj_set_style_pad_all(s_bubble, 6, 0);
    lv_obj_set_style_border_color(s_bubble, theme->accent_color, 0);
    lv_obj_set_style_border_width(s_bubble, 1, 0);
    lv_obj_set_style_shadow_width(s_bubble, 12, 0);
    lv_obj_set_style_shadow_opa(s_bubble, LV_OPA_30, 0);
    lv_obj_clear_flag(s_bubble, LV_OBJ_FLAG_CLICKABLE | LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_add_flag(s_bubble, LV_OBJ_FLAG_HIDDEN);
    {
        lv_obj_t *bl = lv_label_create(s_bubble);
        lv_label_set_text(bl, "");
        lv_obj_set_style_text_font(bl, ui_font_body(), 0);
        lv_obj_set_style_text_color(bl, theme->text_color, 0);
        lv_obj_set_width(bl, LV_PCT(100));
        lv_label_set_long_mode(bl, LV_LABEL_LONG_WRAP);
        lv_obj_set_style_text_align(bl, LV_TEXT_ALIGN_CENTER, 0);
    }

    lv_obj_t *info = lv_obj_create(g_ui_root);
    lv_obj_remove_style_all(info);
    lv_obj_set_size(info, LV_PCT(100), 76);
    lv_obj_set_flex_flow(info, LV_FLEX_FLOW_COLUMN);
    lv_obj_set_flex_align(info, LV_FLEX_ALIGN_CENTER,
                          LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);

    s_name = lv_label_create(info);
    ui_style_label(s_name, theme->text_color);
    lv_obj_set_style_text_font(s_name, ui_font_title(), 0);

    s_level = lv_label_create(info);
    ui_style_label(s_level, theme->text_color);

    s_exp_text = lv_label_create(info);
    ui_style_label(s_exp_text, theme->text_color);

    s_exp_bar = ui_create_exp_bar(info, 0);

    lv_obj_t *stats = lv_obj_create(g_ui_root);
    lv_obj_remove_style_all(stats);
    lv_obj_set_size(stats, LV_PCT(98), 56);
    lv_obj_set_flex_flow(stats, LV_FLEX_FLOW_ROW);
    lv_obj_set_flex_align(stats, LV_FLEX_ALIGN_SPACE_EVENLY,
                          LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    s_today_chip = ui_create_chip(stats, "今日", "0%");
    s_steps_chip = ui_create_chip(stats, "步数", "0");
    s_checkin_chip = ui_create_chip(stats, "连签", "0 天");

    lv_obj_t *grid = lv_obj_create(g_ui_root);
    lv_obj_remove_style_all(grid);
    lv_obj_set_size(grid, LV_PCT(98), 46);
    lv_obj_set_flex_flow(grid, LV_FLEX_FLOW_ROW);
    lv_obj_set_flex_align(grid, LV_FLEX_ALIGN_SPACE_EVENLY,
                          LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    ui_create_button(grid, "任务", task_cb, NULL);
    ui_create_button(grid, "AI", chat_cb, NULL);
    ui_create_button(grid, "形象", image_cb, NULL);
    ui_create_button(grid, "皮肤", skin_cb, NULL);

    ui_home_refresh();
}

void ui_home_refresh(void)
{
    const velapet_snapshot_t *snap = velapet_service_snapshot();
    char buf[96];

    if (s_name == NULL || s_level == NULL || s_exp_text == NULL ||
        s_exp_bar == NULL)
    {
        return;
    }

    if (snap == NULL)
    {
        lv_label_set_text(s_name, "VelaPet");
        lv_label_set_text(s_level, "等级 1");
        lv_label_set_text(s_exp_text, "经验 0 / 100");
        lv_bar_set_value(s_exp_bar, 0, LV_ANIM_OFF);
        return;
    }

    lv_label_set_text(s_name, (snap->name[0] != '\0') ? snap->name : "VelaPet");

    snprintf(buf, sizeof(buf), "等级 %u · %s",
             (unsigned)snap->level, skin_display_name(snap->current_skin));
    lv_label_set_text(s_level, buf);

    snprintf(buf, sizeof(buf), "经验 %lu / %lu",
             (unsigned long)snap->exp, (unsigned long)snap->exp_to_next);
    lv_label_set_text(s_exp_text, buf);
    lv_bar_set_value(s_exp_bar, snap->exp_percent, LV_ANIM_ON);

    snprintf(buf, sizeof(buf), "今日\n%u%%",
             (unsigned)snap->daily_percent);
    lv_label_set_text(lv_obj_get_child(s_today_chip, 0), buf);

    snprintf(buf, sizeof(buf), "步数\n%llu",
             (unsigned long long)snap->total_steps);
    lv_label_set_text(lv_obj_get_child(s_steps_chip, 0), buf);

    snprintf(buf, sizeof(buf), "连签\n%lu 天",
             (unsigned long)snap->consecutive_days);
    lv_label_set_text(lv_obj_get_child(s_checkin_chip, 0), buf);
}

void ui_home_on_destroy(void)
{
    ui_anim_stop(s_pet_avatar);
    if (s_bubble_timer != NULL)
    {
        lv_timer_del(s_bubble_timer);
        s_bubble_timer = NULL;
    }
    s_name = NULL;
    s_level = NULL;
    s_exp_text = NULL;
    s_exp_bar = NULL;
    s_today_chip = NULL;
    s_steps_chip = NULL;
    s_checkin_chip = NULL;
    s_pet_avatar = NULL;
    s_bubble = NULL;
}
