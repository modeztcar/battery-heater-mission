#pragma once
// v4.3.0 GMT020-02-7P / WeAct ESP32-C5-A. Numbers below are GPIO, not header positions.
#if !defined(CONFIG_IDF_TARGET_ESP32C5)
#error "This TFT edition requires ESP32C5 Dev Module."
#endif
static constexpr int TFT_SCK=6, TFT_MOSI=8, TFT_CS=10, TFT_DC=4, TFT_RST=5;
static constexpr uint32_t TFT_SPI_HZ=16000000;
static constexpr uint8_t TFT_ROTATION=0; // 0 or 2: portrait 240x320
static constexpr bool TFT_INVERT=true; // try false if colors/black are inverted
static_assert(TFT_ROTATION==0 || TFT_ROTATION==2,"Portrait rotation must be 0 or 2");
// GMT020-02-7P backlight is powered on the module; no BL pin.
// GPIO13/14 reserved for native USB. GPIO11/12 reserved for UART bridge.
static constexpr int BUTTON_UP=0, BUTTON_DOWN=9, BUTTON_OK=23;
static constexpr int DS18B20_GPIO=1, RELAY_GPIO=24, STATUS_RGB_GPIO=27;
static constexpr bool RELAY_ACTIVE_HIGH=true;
// Relay IN must accept 3.3 V. External 10k pull-down for active HIGH,
// or pull-up to 3.3 V for active LOW, to keep relay OFF during reset.
constexpr bool distinctPins(){
 const int p[]={TFT_SCK,TFT_MOSI,TFT_CS,TFT_DC,TFT_RST,BUTTON_UP,BUTTON_DOWN,BUTTON_OK,DS18B20_GPIO,RELAY_GPIO,STATUS_RGB_GPIO};
 for(unsigned i=0;i<sizeof(p)/sizeof(p[0]);++i)for(unsigned j=i+1;j<sizeof(p)/sizeof(p[0]);++j)
   if(p[i]>=0 && p[i]==p[j])return false;
 return true;
}
static_assert(distinctPins(),"GPIO conflict in hardware_config.h");
