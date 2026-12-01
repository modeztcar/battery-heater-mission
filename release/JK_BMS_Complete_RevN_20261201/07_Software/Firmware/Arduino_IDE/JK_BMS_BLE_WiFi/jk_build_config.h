#pragma once
#define JK_OPTIMIZED_BUILD 1
#include "sdkconfig.h"
// Only a BLE central/observer is needed to read a JK BMS.
#undef CONFIG_BT_NIMBLE_ROLE_PERIPHERAL
#undef CONFIG_BT_NIMBLE_ROLE_BROADCASTER
#undef CONFIG_NIMBLE_ROLE_PERIPHERAL
#undef CONFIG_NIMBLE_ROLE_BROADCASTER
#define CONFIG_BT_NIMBLE_ROLE_PERIPHERAL 0
#define CONFIG_BT_NIMBLE_ROLE_BROADCASTER 0
#define CONFIG_BT_NIMBLE_ROLE_PERIPHERAL_DISABLED 1
#define CONFIG_BT_NIMBLE_ROLE_BROADCASTER_DISABLED 1
#define CONFIG_NIMBLE_CPP_LOG_LEVEL 0
#undef CONFIG_BT_NIMBLE_LOG_LEVEL
#define CONFIG_BT_NIMBLE_LOG_LEVEL 5
// Reuse the crypto implementation already required by Wi-Fi.
#define CONFIG_BT_NIMBLE_CRYPTO_STACK_MBEDTLS 1
// JK FFE0/FFE1 read requests use an unpaired GATT connection (AUTH_REQ_NONE).
// Pairing/bonding is not used by this monitor.
#define MYNEWT_VAL_BLE_SM_LEGACY 0
#define MYNEWT_VAL_BLE_SM_SC 0
