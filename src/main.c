#include <stdint.h>

#include <rtthread.h>
#include <littlevgl2rtt.h>
#include <lvgl.h>
#include <lv_ex_data.h>

#include "ble_service.h"
#include "velapet_ai_chat.h"
#include "velapet_ui.h"
#include "watch_telemetry.h"

int main(void)
{
    rt_err_t result = littlevgl2rtt_init("lcd");

    if (result != RT_EOK)
    {
        rt_kprintf("[ui-test] init=FAIL code=%d\n", result);
        return result;
    }

    lv_ex_data_pool_init();
    if (velapet_ui_init() != 0)
    {
        rt_kprintf("[ui-test] ui-init=FAIL\n");
        return -1;
    }
    rt_kprintf("[ui-test] init=PASS resolution=390x450\n");

    vp_live_start();
    result = velapet_ble_init();
    if (result != RT_EOK)
    {
        rt_kprintf("[ble-test] init=FAIL code=%d\n", result);
    }

    if (velapet_ai_chat_init(vp_net_chat_platform()) != 0)
    {
        rt_kprintf("[ai-chat] worker=FAIL\n");
    }

    while (1)
    {
        uint32_t delay_ms = lv_task_handler();
        if (vp_live_pump())
        {
            velapet_ui_refresh_all();
        }

        if (delay_ms < 1U)
        {
            delay_ms = 1U;
        }
        rt_thread_mdelay(delay_ms > 100U ? 100U : delay_ms);
    }
}
