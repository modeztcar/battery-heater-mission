#pragma once
#include <stdint.h>
#include <string.h>
#include <math.h>
namespace BatteryRGB {
struct Input { bool scanning,connected,valid,selected; uint32_t updated; const char *status;
 bool relay=false,ntcOk=false;float temperature=NAN;
};
inline uint32_t color(const Input &s,uint32_t now){
  if(s.scanning)return now%500<250?0x000020:0;
  if(!strcmp(s.status,"starting"))return 0x100010;
  if(!strcmp(s.status,"paused") || !strcmp(s.status,"select_bms") || !strcmp(s.status,"scan_done"))return 0x000008;
  if(s.connected){
    if(s.valid && uint32_t(now-s.updated)<10000)return 0x002000;
    return now%1000<500?0x201000:0;
  }
  if(!strcmp(s.status,"connecting") || !strcmp(s.status,"discovering"))return now%500<250?0x001818:0;
  if(!s.selected && !strcmp(s.status,"streaming"))return 0x000008;
  return now%1000<250?0x200000:0;
}

// Temperature scale is visual only; it does not change heater thresholds.
inline uint32_t blend(uint32_t a,uint32_t b,float f){
 if(f<0)f=0;
 if(f>1)f=1;
 uint32_t out=0;
 for(int shift=0;shift<=16;shift+=8){
   const float x=(a>>shift)&255,y=(b>>shift)&255;
   out|=uint32_t(x+(y-x)*f+0.5f)<<shift;
 }
 return out;
}
inline uint32_t temperatureColor(float t){
 if(!isfinite(t))return 0;
 const float points[]={0,10,20,30,40};
 const uint32_t colors[]={0x000020,0x002020,0x002000,0x201000,0x200000};
 if(t<=points[0])return colors[0];
 for(int i=1;i<5;++i)if(t<points[i])return blend(colors[i-1],colors[i],(t-points[i-1])/10.f);
 return colors[4];
}
inline float smooth(float x){return x*x*(3.f-2.f*x);}
struct Animator {
 bool heating=false;uint32_t started=0;
 uint32_t tick(const Input &s,uint32_t now){
   const bool online=s.connected && s.valid && uint32_t(now-s.updated)<10000 && !s.scanning;
   // Connection/freshness always takes priority. Do not animate stale readings.
   if(!online || !s.relay){heating=false;return color(s,now);}
   if(!s.ntcOk || !isfinite(s.temperature)){
     heating=false;return now%500<250?0x200010:0; // sensor fault, magenta
   }
   if(!heating){heating=true;started=now;}
   const uint32_t phase=uint32_t(now-started)%6000;
   if(phase<2000){
     const float triangle=phase<1000?phase/1000.f:(2000-phase)/1000.f;
     return blend(0,0x200800,smooth(triangle));
   }
   // Four seconds of temperature, with 400 ms fade-in/out.
   const uint32_t t=phase-2000;
   const float brightness=t<400?smooth(t/400.f):(t>3600?smooth((4000-t)/400.f):1.f);
   return blend(0,temperatureColor(s.temperature),brightness);
 }
};
}
