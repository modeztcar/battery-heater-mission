#pragma once
#include <stdint.h>
#include <string.h>
namespace Startup {
struct Config {uint32_t magic=0x4A4B4101;bool connect=true,heat=false;char mac[18]={};uint8_t type=0;};
inline bool valid(const Config &c){return c.magic==0x4A4B4101 && c.type<=3 && c.mac[17]==0 && (!c.heat || strlen(c.mac)==17);}
inline bool matches(const Config &c,const char *mac,uint8_t type){return c.heat && c.type==type && !strcmp(c.mac,mac);}
inline bool eligible(const Config &c,bool pending,bool armed,bool configured,bool taskReady,bool ntcReady,bool connected,bool validData,uint32_t age,const char *mac,uint8_t type){
 return pending && !armed && configured && taskReady && ntcReady && connected && validData && age<10000 && matches(c,mac,type);
}
}
