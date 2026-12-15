#ifndef VP_BLE_CHAT_GATT_H
#define VP_BLE_CHAT_GATT_H

#include <stdint.h>

int vp_ble_chat_gatt_register(void);
void vp_ble_chat_gatt_poll(void);
void vp_ble_chat_gatt_event(uint16_t event_id, const void *data);

#endif
