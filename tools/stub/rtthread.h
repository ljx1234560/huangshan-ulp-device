#ifndef STUB_RTTHREAD_H
#define STUB_RTTHREAD_H

/* RT-Thread 内核 API 桩：仅 -fsyntax-only 用，签名对照 RT-Thread 5.x。 */

#include <stdint.h>
#include <stddef.h>

typedef int rt_err_t;
typedef unsigned long rt_size_t;
typedef int32_t rt_int32_t;
typedef uint8_t rt_uint8_t;
typedef uint32_t rt_uint32_t;
typedef uint32_t rt_tick_t;
#define RT_NULL NULL
#define RT_TICK_PER_SECOND 1000U
rt_tick_t rt_tick_get(void);
rt_tick_t rt_tick_from_millisecond(int32_t ms);
void rt_enter_critical(void);
void rt_exit_critical(void);

typedef struct rt_thread *rt_thread_t;
typedef struct rt_messagequeue *rt_mq_t;
rt_err_t rt_mq_delete(rt_mq_t mq);

#define RT_EOK 0
#define RT_WAITING_FOREVER -1
#define RT_IPC_FLAG_FIFO 0

rt_err_t rt_mq_send(rt_mq_t mq, const void *buffer, rt_size_t size);
rt_err_t rt_mq_recv(rt_mq_t mq, void *buffer, rt_size_t size,
                    rt_int32_t timeout);
rt_mq_t rt_mq_create(const char *name, rt_size_t msg_size, rt_size_t max_msgs,
                     rt_uint8_t flag);
rt_thread_t rt_thread_create(const char *name, void (*entry)(void *),
                             void *param, rt_uint32_t stack_size,
                             rt_uint8_t priority, rt_uint32_t tick);
rt_err_t rt_thread_startup(rt_thread_t thread);
rt_err_t rt_thread_mdelay(rt_int32_t ms);
void rt_kprintf(const char *fmt, ...);

#endif
