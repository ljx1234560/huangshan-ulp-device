#include "live_frame.h"
#include "../diagnostics/asr_capture.h"
#include <rtthread.h>
#include <rtdevice.h>
#include <board.h>
#include <finsh.h>

/* sf32lb52-lchspi-ulp. The BSP already supplies GS_3V3. Do not toggle power
 * or share PA39/40 with the optional 8080 LCD. Only probe the onboard IMU. */
#if defined(BSP_LCDC_USING_QADSPI) && defined(BSP_USING_I2C3)
#define IMU_ADDRESS 0x6a
#define WHO_AM_I 0x0f
#define CTRL1_XL 0x10
#define CTRL3_C 0x12
#define CTRL10_C 0x19
#define OUTX_L_XL 0x28
#define STEP_COUNTER_L 0x4b

static struct rt_i2c_bus_device *bus;

static int read_imu(uint8_t reg, uint8_t *out, unsigned len)
{
    return rt_i2c_mem_read(bus, IMU_ADDRESS, reg, 8, out, len) == len;
}

static int configure(uint8_t reg, uint8_t mask, uint8_t value)
{
    uint8_t previous, check;
    if (!read_imu(reg, &previous, 1)) return 0;
    uint8_t target = (previous & ~mask) | value;
    if (previous != target && rt_i2c_mem_write(bus, IMU_ADDRESS, reg, 8, &target, 1) != 1)
        return 0;
    return read_imu(reg, &check, 1) && (check & mask) == value;
}

static int init_imu(void)
{
    uint8_t id;
    bus = rt_i2c_bus_device_find("i2c3");
    if (!bus) return 0;
    HAL_PIN_Set(PAD_PA40, I2C3_SCL, PIN_PULLUP, 1);
    HAL_PIN_Set(PAD_PA39, I2C3_SDA, PIN_PULLUP, 1);
    rt_thread_mdelay(50);
    if (!read_imu(WHO_AM_I, &id, 1) || id != 0x6a) return 0;
    /* LSM6DS3TR-C, little endian, BDU, auto increment, 26 Hz ±2 g.
       Enable embedded pedometer without clearing its 16-bit counter. */
    return configure(CTRL3_C, 0x46, 0x44) && configure(CTRL1_XL, 0xfc, 0x20)
        && configure(CTRL10_C, 0x14, 0x14);
}

static int32_t axis_mg(const uint8_t *p)
{
    int16_t raw = (int16_t)(p[0] | (p[1] << 8));
    return raw * 61 / 1000;
}

static int feed_accel(velapet_motion_t *motion, uint32_t now)
{
    uint8_t raw[6];
    if (!read_imu(OUTX_L_XL, raw, sizeof(raw))) return 0;
    return velapet_motion_feed_accel(motion, now, axis_mg(raw), axis_mg(raw + 2),
                                       axis_mg(raw + 4)) == 0;
}

static int feed_steps(velapet_motion_t *motion, uint32_t now)
{
    uint8_t raw[2];
    if (!read_imu(STEP_COUNTER_L, raw, sizeof(raw))) return 0;
    return velapet_motion_feed_steps(motion, now, raw[0] | (raw[1] << 8)) == 0;
}
#else
static int init_imu(void) { return 0; }
static int feed_accel(velapet_motion_t *m, uint32_t now) { return 0; }
static int feed_steps(velapet_motion_t *m, uint32_t now) { return 0; }
#endif

static uint16_t read_mv(void)
{
#ifdef BSP_USING_ADC1
    rt_device_t dev = rt_device_find("bat1");
    rt_uint32_t sample = 0;
    if (!dev || rt_device_open(dev, RT_DEVICE_OFLAG_RDONLY) != RT_EOK) return 0;
    if (rt_adc_enable((rt_adc_device_t)dev, 7) == RT_EOK)
    {
        /* The 52x averaged driver already applies the factory VBAT factor.
           Read via device ops to retain conversion errors. Unit = 0.1 mV. */
        if (rt_device_read(dev, 7, &sample, sizeof(sample)) != sizeof(sample))
            sample = 0;
        rt_adc_disable((rt_adc_device_t)dev, 7);
    }
    rt_device_close(dev);
    if (sample >= 10000 && sample <= 47000) return (uint16_t)((sample + 5) / 10);
#endif
    return 0;
}

static struct
{
    uint32_t pending;
    rt_tick_t updated;
    uint16_t mv;
    uint8_t steps_ok;
    velapet_activity_t activity;
} sensors;
static uint8_t frame[VP_LIVE_BYTES];

static uint32_t clock_ms(void)
{
    return (uint32_t)((uint64_t)rt_tick_get() * 1000 / RT_TICK_PER_SECOND);
}

static void collect(void *arg)
{
    (void)arg;
    velapet_motion_t motion;
    int imu = init_imu();
    rt_kprintf("[live] imu=%s\n", imu ? "READY" : "UNAVAILABLE");
    uint32_t start = clock_ms(), last_report = start, last_adc = start - 10000U;
    uint32_t last_step = start - 2000U;
    int steps_ok = 0;
    uint16_t mv = 0;
    unsigned count = 0, failures = 0;
    velapet_motion_init(&motion, RT_NULL, start);
    for (;;)
    {
        uint32_t now = clock_ms();
        if (imu)
        {
            if (feed_accel(&motion, now))
            {
                ++count;
                failures = 0;
            }
            else if (++failures >= 5)
            {
                imu = 0; /* Stop polling a failed bus until reboot. */
                steps_ok = 0;
            }
            if (imu && now - last_step >= 2000U)
            {
                steps_ok = feed_steps(&motion, now);
                last_step = now;
            }
        }
        if (now - last_adc >= 10000U && !velapet_asr_capture_busy())
        {
            mv = read_mv();
            last_adc = now;
        }
        if (now - last_report >= 1000U)
        {
            velapet_motion_status_t status;
            velapet_motion_tick(&motion, now);
            velapet_motion_status(&motion, &status);
            uint32_t delta = velapet_motion_take_steps(&motion);
            rt_enter_critical();
            sensors.pending += delta;
            sensors.activity = imu && count >= 12 && !failures ? status.activity : VELAPET_ACTIVITY_UNKNOWN;
            sensors.steps_ok = steps_ok;
            sensors.mv = now - last_adc < 20000U ? mv : 0;
            sensors.updated = rt_tick_get();
            rt_exit_critical();
            count = 0;
            last_report = now;
        }
        rt_thread_mdelay(imu ? 40 : 250);
    }
}

int vp_live_pump(void)
{
    static rt_tick_t last;
    static uint8_t sequence;
    uint8_t next[VP_LIVE_BYTES];
    rt_tick_t now = rt_tick_get();
    if (frame[0] && now - last < RT_TICK_PER_SECOND) return 0;
    last = now;
    rt_enter_critical();
    uint32_t delta = sensors.pending;
    sensors.pending = 0;
    int fresh = (rt_tick_get() - sensors.updated) < 3U * RT_TICK_PER_SECOND;
    int valid = fresh && sensors.steps_ok;
    velapet_activity_t activity = fresh ? sensors.activity : VELAPET_ACTIVITY_UNKNOWN;
    uint16_t mv = fresh ? sensors.mv : 0;
    rt_exit_critical();

    /* Only the UI thread accesses the business service and its scratch snapshot. */
    if (delta) velapet_service_record_steps(delta);
    live_encode(next, ++sequence, velapet_service_snapshot(), valid, activity, mv);
    rt_enter_critical();
    rt_memcpy(frame, next, sizeof(frame));
    rt_exit_critical();
    return delta != 0;
}

void vp_live_start(void)
{
    vp_live_pump();
    rt_thread_t t = rt_thread_create("vp_live", collect, RT_NULL, 4096, 22, 10);
    if (t) rt_thread_startup(t);
    else rt_kprintf("[live] worker=FAIL\n");
}

void vp_live_read(uint8_t out[VP_LIVE_BYTES])
{
    rt_enter_critical();
    rt_memcpy(out, frame, sizeof(frame));
    rt_exit_critical();
}

#ifdef FINSH_USING_MSH
static void live_status(void)
{
    uint8_t data[VP_LIVE_BYTES];
    vp_live_read(data);
    rt_kprintf("[live] v=%u seq=%u flags=%u activity=%u mv=%u level=%u\n",
               data[0], data[2], data[1] & 7, data[1] >> 4,
               data[8] | (data[9] << 8), data[10] | (data[11] << 8));
}
MSH_CMD_EXPORT(live_status, read cached watch sensor status);
#endif
