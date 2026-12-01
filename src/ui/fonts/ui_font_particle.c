/*******************************************************************************
 * Size: 12 px
 * Bpp: 4
 * Opts: --no-compress --no-prefilter --bpp 4 --size 12 --font C:/Windows/Fonts/seguisym.ttf --symbols ♥★☆ --format lvgl --lv-font-name ui_font_particle -o D:/小学期/huangshan-ulp-device/scripts/../src/ui/fonts/ui_font_particle.c
 ******************************************************************************/

#ifdef LV_LVGL_H_INCLUDE_SIMPLE
#include "lvgl.h"
#else
#include "lvgl/lvgl.h"
#endif

#ifndef UI_FONT_PARTICLE
#define UI_FONT_PARTICLE 1
#endif

#if UI_FONT_PARTICLE

/*-----------------
 *    BITMAPS
 *----------------*/

/*Store the image of the glyphs*/
static LV_ATTRIBUTE_LARGE_CONST const uint8_t glyph_bitmap[] = {
    /* U+2605 "★" */
    0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x54,
    0x0, 0x0, 0x0, 0x0, 0xaa, 0x0, 0x0, 0x3,
    0x33, 0xff, 0x33, 0x30, 0x7, 0xff, 0xff, 0xff,
    0x70, 0x0, 0x4f, 0xff, 0xf4, 0x0, 0x0, 0xf,
    0xff, 0xf0, 0x0, 0x0, 0x5f, 0x77, 0xf5, 0x0,
    0x0, 0x62, 0x0, 0x26, 0x0,

    /* U+2606 "☆" */
    0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x33,
    0x0, 0x0, 0x0, 0x0, 0x88, 0x0, 0x0, 0x0,
    0x0, 0x99, 0x0, 0x0, 0xb, 0xd9, 0x33, 0x9d,
    0xb0, 0x0, 0x77, 0x0, 0x77, 0x0, 0x0, 0x9,
    0x11, 0x90, 0x0, 0x0, 0x3b, 0x99, 0xb3, 0x0,
    0x0, 0x75, 0x0, 0x57, 0x0, 0x0, 0x0, 0x0,
    0x0, 0x0,

    /* U+2665 "♥" */
    0x5, 0xa5, 0x29, 0x91, 0x2f, 0xff, 0xef, 0xf9,
    0x5f, 0xff, 0xff, 0xfb, 0x1f, 0xff, 0xff, 0xf8,
    0x9, 0xff, 0xff, 0xe1, 0x0, 0xbf, 0xfe, 0x30,
    0x0, 0x9, 0xe2, 0x0, 0x0, 0x0, 0x10, 0x0
};


/*---------------------
 *  GLYPH DESCRIPTION
 *--------------------*/

static const lv_font_fmt_txt_glyph_dsc_t glyph_dsc[] = {
    {.bitmap_index = 0, .adv_w = 0, .box_w = 0, .box_h = 0, .ofs_x = 0, .ofs_y = 0} /* id = 0 reserved */,
    {.bitmap_index = 0, .adv_w = 160, .box_w = 10, .box_h = 9, .ofs_x = 0, .ofs_y = 0},
    {.bitmap_index = 45, .adv_w = 160, .box_w = 10, .box_h = 10, .ofs_x = 0, .ofs_y = -1},
    {.bitmap_index = 95, .adv_w = 131, .box_w = 8, .box_h = 8, .ofs_x = 0, .ofs_y = 0}
};

/*---------------------
 *  CHARACTER MAPPING
 *--------------------*/

static const uint16_t unicode_list_0[] = {
    0x0, 0x1, 0x60
};

/*Collect the unicode lists and glyph_id offsets*/
static const lv_font_fmt_txt_cmap_t cmaps[] =
{
    {
        .range_start = 9733, .range_length = 97, .glyph_id_start = 1,
        .unicode_list = unicode_list_0, .glyph_id_ofs_list = NULL, .list_length = 3, .type = LV_FONT_FMT_TXT_CMAP_SPARSE_TINY
    }
};



/*--------------------
 *  ALL CUSTOM DATA
 *--------------------*/

#if LVGL_VERSION_MAJOR == 8
/*Store all the custom data of the font*/
static  lv_font_fmt_txt_glyph_cache_t cache;
#endif

#if LVGL_VERSION_MAJOR >= 8
static const lv_font_fmt_txt_dsc_t font_dsc = {
#else
static lv_font_fmt_txt_dsc_t font_dsc = {
#endif
    .glyph_bitmap = glyph_bitmap,
    .glyph_dsc = glyph_dsc,
    .cmaps = cmaps,
    .kern_dsc = NULL,
    .kern_scale = 0,
    .cmap_num = 1,
    .bpp = 4,
    .kern_classes = 0,
    .bitmap_format = 0,
#if LVGL_VERSION_MAJOR == 8
    .cache = &cache
#endif
};



/*-----------------
 *  PUBLIC FONT
 *----------------*/

/*Initialize a public general font descriptor*/
#if LVGL_VERSION_MAJOR >= 8
const lv_font_t ui_font_particle = {
#else
lv_font_t ui_font_particle = {
#endif
    .get_glyph_dsc = lv_font_get_glyph_dsc_fmt_txt,    /*Function pointer to get glyph's data*/
    .get_glyph_bitmap = lv_font_get_bitmap_fmt_txt,    /*Function pointer to get glyph's bitmap*/
    .line_height = 10,          /*The maximum line height required by the font*/
    .base_line = 1,             /*Baseline measured from the bottom of the line*/
#if !(LVGL_VERSION_MAJOR == 6 && LVGL_VERSION_MINOR == 0)
    .subpx = LV_FONT_SUBPX_NONE,
#endif
#if LV_VERSION_CHECK(7, 4, 0) || LVGL_VERSION_MAJOR >= 8
    .underline_position = -1,
    .underline_thickness = 1,
#endif
    .dsc = &font_dsc,          /*The custom font data. Will be accessed by `get_glyph_bitmap/dsc` */
#if LV_VERSION_CHECK(8, 2, 0) || LVGL_VERSION_MAJOR >= 9
    .fallback = NULL,
#endif
    .user_data = NULL,
};



#endif /*#if UI_FONT_PARTICLE*/

