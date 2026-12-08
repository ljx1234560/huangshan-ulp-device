#include <stdint.h>
typedef void *sibles_hdl;
typedef struct {uint8_t idx; uint16_t len, offset; uint8_t *value;} sibles_set_cbk_t;
typedef struct {sibles_hdl hdl; uint8_t idx; uint16_t len; uint8_t *value;} sibles_value_t;
typedef struct {uint8_t conn_idx; uint16_t mtu;} sibles_mtu_exchange_ind_t;
typedef uint8_t *(*sibles_get_cbk)(uint8_t,uint8_t,uint16_t *);
typedef uint8_t (*sibles_set_cbk)(uint8_t,sibles_set_cbk_t *);
struct attm_desc_128 {uint8_t uuid[16]; uint16_t perm, perm2, max_len;};
typedef struct {struct attm_desc_128 *db; int count; uint16_t perm; uint8_t *uuid;} sibles_register_svc_128_t;
#define BLE_GATT_SERVICE_INIT_128(name,db,n,perm,uuid) sibles_register_svc_128_t name = {db,n,perm,uuid}
#define ATT_DECL_PRIMARY_SERVICE 0x2800
#define ATT_DECL_CHARACTERISTIC 0x2803
#define ATT_DESC_CLIENT_CHAR_CFG 0x2902
#define BLE_GATT_PERM_READ_ENABLE 1
#define BLE_GATT_PERM_WRITE_REQ_ENABLE 2
#define BLE_GATT_PERM_WRITE_COMMAND_ENABLE 4
#define BLE_GATT_PERM_NOTIFY_ENABLE 8
#define BLE_GATT_VALUE_PERM_UUID_128 16
#define BLE_GATT_VALUE_PERM_RI_ENABLE 32
#define BLE_GATT_SERVICE_PERM_NOAUTH 0
#define BLE_GATT_SERVICE_PERM_UUID_128 1
#define SIBLES_MTU_EXCHANGE_IND 3
sibles_hdl sibles_register_svc_128(sibles_register_svc_128_t *);
void sibles_register_cbk(sibles_hdl, sibles_get_cbk, sibles_set_cbk);
int sibles_write_value(uint8_t, sibles_value_t *);
