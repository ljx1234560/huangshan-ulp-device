#ifndef HOST_RTTHREAD_BLE_H
#define HOST_RTTHREAD_BLE_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef void *rt_mq_t;
typedef uint32_t rt_tick_t;
#define RT_NULL NULL
#define RT_EOK 0
#define RT_IPC_FLAG_FIFO 0
#define VELAPET_AI_BLE_SERIAL "VP-CHAT-LAB"
#define rt_memcpy memcpy
#define rt_memset memset
rt_tick_t rt_tick_get(void);
rt_tick_t rt_tick_from_millisecond(unsigned int ms);
void rt_thread_mdelay(int ms);
void rt_enter_critical(void);
void rt_exit_critical(void);
rt_mq_t rt_mq_create(const char *, size_t, size_t, int);
int rt_mq_delete(rt_mq_t);
int rt_mq_recv(rt_mq_t, void *, size_t, rt_tick_t);
int rt_mq_send(rt_mq_t, const void *, size_t);
int rt_kprintf(const char *, ...);
#endif
