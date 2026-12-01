#pragma once
#include <stdint.h>
#include <math.h>
#include "bag_temperature.h"
namespace Heat {
enum PowerMode : uint8_t { LIGHT=0, MEDIUM=1, BOOST=2 };
inline const char *modeName(uint8_t m){return m==LIGHT?"LIGHT":m==MEDIUM?"MEDIUM":"BOOST";}
inline uint32_t onDuration(uint8_t m){return m==LIGHT?60000:m==MEDIUM?120000:180000;}
struct Config {
  float on=5, off=10, limit=35;
  float ntcLimit=40,ntcDelta=3,idleAmps=0;
  uint16_t maxMinutes=360;
  uint8_t sensors=3,version=2,mode=LIGHT;
  bool onlyHeater=false;
  char currentMac[18]={};uint8_t currentType=0;
};
inline bool valid(const Config &c) {
  return c.version==2 && isfinite(c.on) && isfinite(c.off) && isfinite(c.limit)
    && c.on>=-30 && c.off>=c.on+1 && c.limit>=c.off+1 && c.limit<=50
    && isfinite(c.ntcLimit) && c.ntcLimit>=5 && c.ntcLimit<=50
    && isfinite(c.ntcDelta) && c.ntcDelta>=1 && c.ntcDelta<=15
    && c.ntcLimit-c.ntcDelta>=-10 && c.mode<=BOOST
    && isfinite(c.idleAmps) && c.idleAmps>=0 && c.idleAmps<=20
    && (!c.onlyHeater || (c.currentMac[0] && c.currentMac[17]==0 && c.currentType<=3))
    && c.maxMinutes>=1 && c.maxMinutes<=360 && c.sensors && !(c.sensors&~31);
}
enum Reason : uint8_t { R_DISABLED, R_CONFIG, R_NO_DATA, R_SENSOR, R_ALARM, R_HOT, R_VERIFY, R_REST, R_IDLE, R_HEATING, R_TIMEOUT, R_NTC, R_NTC_HOT, R_PAUSE };
inline const char *name(Reason r){
  static const char *const names[]={"disabled","config","no_data","sensor","alarm","hot","verify","rest","idle","heating","timeout","ntc_fault","ntc_hot","cycle_pause"};
  return names[r];
}
struct Input {
  bool connected=false, valid=false;
  uint32_t updated=0, frame=0, errors=0, wireWarnings=0;
  float temp[5]={NAN,NAN,NAN,NAN,NAN};
  BagTemp::Reading ntc;
};
class Controller {
 public:
  bool on=false, latched=false,demand=false,ntcHold=false,episode=false,cycleStarted=false;
  Reason reason=R_DISABLED;
  float cold=NAN, hot=NAN;
  uint8_t samples=0;
  uint32_t started=0,lastOff=0,lastFrame=0,cycleAt=0,remaining=0;
  bool seenFrame=false;
  void reset(uint32_t now){*this=Controller();lastOff=now;}
  void stop(uint32_t now,Reason why,bool restartSamples=true){
    if(on)lastOff=now;
    on=false;reason=why;
    if(restartSamples){samples=0;seenFrame=false;}
  }
  void tick(const Config &c,const Input &v,bool armed,uint32_t now){
    cold=hot=NAN;remaining=0;
    if(!armed){stop(now,R_DISABLED);demand=episode=cycleStarted=ntcHold=false;return;}
    if(!valid(c)){stop(now,R_CONFIG);return;}
    if(latched){stop(now,R_TIMEOUT);return;}
    // Entire warm-up episode includes scheduled pauses and temporary faults.
    if(episode && uint32_t(now-started)>=uint32_t(c.maxMinutes)*60000){latched=true;stop(now,R_TIMEOUT);return;}
    if(!BagTemp::fresh(v.ntc,now)){stop(now,R_NTC);return;}
    if(!v.connected || !v.valid || uint32_t(now-v.updated)>=10000){stop(now,R_NO_DATA);return;}
    const uint32_t coldAlarms=(1UL<<9)|(1UL<<27);
    if((v.errors&~coldAlarms) || v.wireWarnings){stop(now,R_ALARM);return;}
    float lowest=1000,highest=-1000;
    for(int i=0;i<5;++i){
      const float t=v.temp[i];
      if(c.sensors&(1<<i)){
        if(!isfinite(t) || t < -40 || t > 85){stop(now,R_SENSOR);return;}
        if(t<lowest)lowest=t;
      }
      if(isfinite(t) && t>highest)highest=t;
    }
    cold=lowest;hot=highest;
    if(highest>=c.limit){stop(now,R_HOT);return;}
    if(v.ntc.celsius>=c.ntcLimit)ntcHold=true;
    else if(v.ntc.celsius<=c.ntcLimit-c.ntcDelta)ntcHold=false;
    if(ntcHold){stop(now,R_NTC_HOT);return;}
    if(!seenFrame || v.frame!=lastFrame){lastFrame=v.frame;seenFrame=true;if(samples<3)++samples;}
    if(samples<3){stop(now,R_VERIFY,false);return;}
    if(lowest>=c.off){demand=false;episode=false;cycleStarted=false;stop(now,R_IDLE,false);return;}
    if(lowest<c.on)demand=true;
    if(!demand){stop(now,R_IDLE,false);return;}
    if(!cycleStarted){
      if(uint32_t(now-lastOff)<10000){stop(now,R_REST,false);remaining=(10000-uint32_t(now-lastOff)+999)/1000;return;}
      cycleAt=now;cycleStarted=true;if(!episode){started=now;episode=true;}
    }
    const uint32_t phase=uint32_t(now-cycleAt)%180000,window=onDuration(c.mode);
    if(c.mode!=BOOST && phase>=window){stop(now,R_PAUSE,false);remaining=(180000-phase+999)/1000;return;}
    if(!on && uint32_t(now-lastOff)<10000){stop(now,R_REST,false);remaining=(10000-uint32_t(now-lastOff)+999)/1000;return;}
    if(!on && c.mode!=BOOST && window-phase<10000){stop(now,R_PAUSE,false);remaining=(180000-phase+999)/1000;return;}
    on=true;reason=R_HEATING;
    if(c.mode!=BOOST)remaining=(window-phase+999)/1000;
  }
};
// Explicit user assumption; not an independent current measurement.
inline float estimateCurrent(float signedBatteryCurrent,float idle,bool eligible){
  if(!eligible || !isfinite(signedBatteryCurrent) || signedBatteryCurrent>0 || !isfinite(idle))return NAN;
  return fmaxf(0,-signedBatteryCurrent-idle);
}
}
