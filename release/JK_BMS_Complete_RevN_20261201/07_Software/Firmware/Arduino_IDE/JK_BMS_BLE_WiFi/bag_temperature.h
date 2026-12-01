#pragma once
#include <stdint.h>
#include <math.h>
namespace BagTemp {
enum State:uint8_t { WAIT, OK, MISSING, CRC_ERROR, RANGE, POWER_ON, BUS_ERROR, MULTIPLE, PARASITE, CONVERSION_TIMEOUT };
inline const char *name(State s){static const char *const n[]={"wait","ok","missing","crc_error","range","power_on_85","bus_error","multiple","external_power_required","conversion_timeout"};return n[s];}
static constexpr uint32_t STALE_MS=2500;
struct Reading{float celsius=NAN;uint32_t updated=0;State state=WAIT;uint8_t good=0;};
inline uint8_t crc8(const uint8_t *p,unsigned n){uint8_t crc=0;while(n--){uint8_t b=*p++;for(int i=0;i<8;i++){uint8_t mix=(crc^b)&1;crc>>=1;if(mix)crc^=0x8c;b>>=1;}}return crc;}
inline Reading decode(const uint8_t *p,uint32_t now){
 Reading r;r.updated=now;
 if(crc8(p,8)!=p[8]){r.state=CRC_ERROR;return r;}
 if(p[4]!=0x7f){r.state=BUS_ERROR;return r;} // this driver requests 12-bit resolution
 int16_t raw=int16_t(uint16_t(p[0])|(uint16_t(p[1])<<8));
 if(raw==0x0550){r.state=POWER_ON;return r;} // conservatively reject reset default, including real 85 C
 float t=raw/16.f;if(t < -55 || t > 125){r.state=RANGE;return r;}
 r.celsius=t;r.state=OK;return r;
}
inline bool fresh(const Reading&r,uint32_t now){return r.state==OK&&isfinite(r.celsius)&&uint32_t(now-r.updated)<STALE_MS&&r.good>=3;}
inline Reading qualify(Reading r,const Reading &old){if(r.state==OK)r.good=(old.state==OK&&uint32_t(r.updated-old.updated)<STALE_MS)?uint8_t(old.good<3?old.good+1:3):1;return r;}
// Single externally powered DS18B20 on a dedicated bus. All bus access stays in one task.
template<class Bus>class Driver{
 Bus &bus;uint8_t rom[8]={};bool ready=false,converting=false;uint32_t started=0;
 public:
 explicit Driver(Bus &b):bus(b){}
 State start(uint32_t now){
  converting=false;
  if(!ready){
   bus.reset_search();uint8_t found[8];unsigned count=0;
   while(bus.search(found)){
    if(++count>1)return MULTIPLE;
    if(crc8(found,7)!=found[7])return CRC_ERROR;
    if(found[0]!=0x28)return BUS_ERROR;
    for(int i=0;i<8;i++)rom[i]=found[i];
   }
   if(count!=1)return MISSING;
   ready=true;
  }
  if(!bus.reset()){ready=false;return MISSING;}bus.select(rom);bus.write(0xb4);
  if(!bus.read_bit()){ready=false;return PARASITE;}
  if(!bus.reset()){ready=false;return MISSING;}bus.select(rom);bus.write(0x4e);bus.write(0x4b);bus.write(0x46);bus.write(0x7f);
  if(!bus.reset()){ready=false;return MISSING;}bus.select(rom);bus.write(0x44,0);
  started=now;converting=true;return WAIT;
 }
 Reading finish(uint32_t now){
  Reading r;r.updated=now;
  if(!converting||uint32_t(now-started)<800){r.state=WAIT;return r;}
  converting=false;
  if(!bus.read_bit()){r.state=CONVERSION_TIMEOUT;ready=false;return r;}
  if(!bus.reset()){r.state=MISSING;ready=false;return r;}
  bus.select(rom);bus.write(0xbe);uint8_t p[9];for(int i=0;i<9;i++)p[i]=bus.read();
  r=decode(p,now);if(r.state!=OK)ready=false;return r;
 }
};
}
