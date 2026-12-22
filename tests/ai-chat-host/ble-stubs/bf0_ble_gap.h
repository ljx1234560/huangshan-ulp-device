#include <stdint.h>
#define BLE_GAP_CONNECTED_IND 1
#define BLE_GAP_DISCONNECTED_IND 2
typedef struct {uint8_t conn_idx;} ble_gap_connect_ind_t;
typedef struct {uint8_t conn_idx;} ble_gap_disconnected_ind_t;
