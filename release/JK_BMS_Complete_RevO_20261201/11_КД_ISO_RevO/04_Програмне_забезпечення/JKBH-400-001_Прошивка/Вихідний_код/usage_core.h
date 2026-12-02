#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
#include <stdio.h>
namespace Usage {
constexpr uint64_t IDLE_MS=600000, LOST_MS=15000, MAX_STEP_MS=5000;
enum Event:uint32_t { EVENT_SAMPLE=0,EVENT_START=1,EVENT_LOW_VOLTAGE=2,EVENT_END=3 };
enum Reason:uint32_t { NONE=0,IDLE=1,LINK_LOST=2,DIRECTION=3,BATTERY=4,POWER_LOSS=5 };
inline const char *reasonName(uint32_t r){switch(r){case IDLE:return "idle_10min";case LINK_LOST:return "link_lost";case DIRECTION:return "direction_change";case BATTERY:return "battery_change";case POWER_LOSS:return "power_loss";default:return "active";}}
inline const char *kindName(uint32_t k){return k==1?"discharge":k==2?"charge":"idle";}
inline uint32_t hash(const void *data,size_t n){const auto *p=(const uint8_t*)data;uint32_t h=2166136261U;while(n--){h^=*p++;h*=16777619U;}return h;}
struct Config {float threshold=.20f,cellWarn=0,packWarn=0,margin=.15f;uint32_t intervalSec=10;};
inline bool valid(const Config &c){return isfinite(c.threshold)&&c.threshold>=.01f&&c.threshold<=100&&isfinite(c.cellWarn)&&(c.cellWarn==0||(c.cellWarn>=1&&c.cellWarn<=4.5f))&&isfinite(c.packWarn)&&c.packWarn>=0&&c.packWarn<=150&&isfinite(c.margin)&&c.margin>=.02f&&c.margin<=.5f&&c.intervalSec>=5&&c.intervalSec<=60;}
struct Battery {char mac[18]={};uint8_t addressType=0,reserved=0;double chargeAh=0,dischargeAh=0,chargeWh=0,dischargeWh=0;uint32_t charges=0,discharges=0;};
struct Session {
 uint32_t id=0,boot=0,kind=0,slot=0,reason=0,low=0;
 uint64_t startMono=0,lastActiveMono=0,endMono=0,startEpoch=0,endEpoch=0,activeMs=0;
 double ah=0,wh=0;
 float startV=0,endV=0,minV=0,peakA=0,peakW=0;
};
struct State {uint32_t seq=0,nextSession=0,active=0,slots=0;Battery battery[8];Session session;};
struct Input {bool fresh=false;char mac[18]={};uint8_t type=0;float voltage=0,current=0,minCell=0,autoUVP=0;};
class Clock {
 public:uint32_t boot=0;bool synced=false;uint64_t anchorMono=0,anchorEpoch=0;int32_t tzMinutes=0;
 uint64_t epoch(uint64_t mono)const{if(!synced)return 0;const int64_t t=int64_t(anchorEpoch)+int64_t(mono)-int64_t(anchorMono);return t>0?uint64_t(t):0;}
 void sync(uint64_t mono,uint64_t utc,int32_t tz){anchorMono=mono;anchorEpoch=utc;tzMinutes=tz;synced=true;}
};
class Engine {
 Input previous;uint64_t previousMono=0,lastFresh=0;bool havePrevious=false;
 public:
 State state;Config config;Input latest;bool live=false,slotsFull=false;float effectiveWarn=0;
 void (*emit)(void*,Event,uint64_t,uint64_t)=nullptr;void *context=nullptr;
 void event(Event e,uint64_t now,uint64_t epoch){if(emit)emit(context,e,now,epoch);}
 void finish(Reason r,uint64_t now,uint64_t epoch){
  if(!state.active)return;
  state.session.reason=r;state.session.endMono=state.session.lastActiveMono;
  state.active=0;havePrevious=false;event(EVENT_END,now,epoch);
 }
 void recover(uint64_t now,uint64_t epoch){finish(POWER_LOSS,now,epoch);havePrevious=false;live=false;}
 int slot(const Input &v){for(uint32_t i=0;i<state.slots;++i)if(!strcmp(state.battery[i].mac,v.mac)&&state.battery[i].addressType==v.type)return i;
  if(state.slots>=8){slotsFull=true;return -1;}int i=state.slots++;snprintf(state.battery[i].mac,18,"%s",v.mac);state.battery[i].addressType=v.type;return i;}
 void sample(const Input &v,uint64_t now,uint64_t epoch,uint32_t boot){
  if(!v.fresh || !v.mac[0] || !isfinite(v.voltage)||v.voltage<=0||!isfinite(v.current)){missing(now,epoch);return;}
  live=true;lastFresh=now;latest=v;
  effectiveWarn=config.cellWarn>0?config.cellWarn:(isfinite(v.autoUVP)&&v.autoUVP>=1&&v.autoUVP<=4.5f?v.autoUVP+config.margin:0);
  int ix=slot(v);if(ix<0){finish(BATTERY,now,epoch);havePrevious=false;return;}
  const uint32_t kind=v.current<=-config.threshold?1:v.current>=config.threshold?2:0;
  if(state.active && state.session.slot!=uint32_t(ix))finish(BATTERY,now,epoch);
  if(state.active && kind && state.session.kind!=kind)finish(DIRECTION,now,epoch);
  if(!state.active && kind){
   Session s;s.id=++state.nextSession;s.boot=boot;s.kind=kind;s.slot=ix;s.startMono=s.lastActiveMono=now;s.startEpoch=s.endEpoch=epoch;
   s.startV=s.endV=s.minV=v.voltage;s.peakA=fabsf(v.current);s.peakW=fabsf(v.current*v.voltage);state.session=s;state.active=1;
   if(kind==1)++state.battery[ix].discharges;else ++state.battery[ix].charges;
   havePrevious=false;event(EVENT_START,now,epoch);
  }
  if(state.active){
   Session &s=state.session;s.endV=v.voltage;if(v.voltage<s.minV)s.minV=v.voltage;
   if(fabsf(v.current)>s.peakA)s.peakA=fabsf(v.current);
   if(fabsf(v.current*v.voltage)>s.peakW)s.peakW=fabsf(v.current*v.voltage);
   if(kind){
    if(havePrevious && now>=previousMono && now-previousMono<=MAX_STEP_MS && !strcmp(previous.mac,v.mac) && previous.type==v.type){
     const uint32_t pk=previous.current<=-config.threshold?1:previous.current>=config.threshold?2:0;
     if(pk==kind){double hours=double(now-previousMono)/3600000.;double ah=(fabs(previous.current)+fabs(v.current))*.5*hours;
      double wh=(fabs(previous.current*previous.voltage)+fabs(v.current*v.voltage))*.5*hours;
      s.ah+=ah;s.wh+=wh;s.activeMs+=now-previousMono;auto &b=state.battery[ix];if(kind==1){b.dischargeAh+=ah;b.dischargeWh+=wh;}else{b.chargeAh+=ah;b.chargeWh+=wh;}
     }
    }
    s.lastActiveMono=now;s.endMono=now;s.endEpoch=epoch;
   }
   bool low=(effectiveWarn>0&&isfinite(v.minCell)&&v.minCell>0&&v.minCell<=effectiveWarn)||(config.packWarn>0&&v.voltage<=config.packWarn);
   if(s.kind==1 && low && !s.low){s.low=1;event(EVENT_LOW_VOLTAGE,now,epoch);}
   if(!kind && now-s.lastActiveMono>=IDLE_MS)finish(IDLE,now,epoch);
  }
  previous=v;previousMono=now;havePrevious=true;
 }
 void missing(uint64_t now,uint64_t epoch){live=false;havePrevious=false;if(state.active && now-lastFresh>=LOST_MS)finish(LINK_LOST,now,epoch);}
};
struct Record {
 uint32_t magic=0x55475234,version=1,seq=0,event=0,active=0,nextSession=0,boot=0,slot=0;
 uint64_t mono=0,epoch=0;
 float voltage=0,current=0,minCell=0;
 uint32_t fresh=0;Battery battery;Session session;
 uint32_t crc=0;
 void seal(){crc=hash(this,offsetof(Record,crc));}
 bool valid()const{return magic==0x55475234&&version==1&&slot<8&&active<=1&&session.slot<8&&session.kind<=2&&crc==hash(this,offsetof(Record,crc));}
};
struct Checkpoint {uint32_t magic=0x55474334,version=1;State state;uint32_t crc=0;
 void seal(){crc=hash(this,offsetof(Checkpoint,crc));}
 bool valid()const{return magic==0x55474334&&version==1&&state.slots<=8&&state.active<=1&&state.session.slot<8&&crc==hash(this,offsetof(Checkpoint,crc));}
};
static_assert(sizeof(Record)==248 && sizeof(Checkpoint)==656,"Usage disk layout changed: update format version");
inline bool restore(State &s,const Record &r){if(!r.valid()||r.seq<=s.seq)return false;s.seq=r.seq;s.nextSession=r.nextSession;s.active=r.active;s.session=r.session;s.battery[r.slot]=r.battery;if(s.slots<=r.slot)s.slots=r.slot+1;return true;}
struct Anchor {uint32_t magic=0x55474134,boot=0;uint64_t mono=0,epoch=0;int32_t tz=0;uint32_t crc=0;
 void seal(){crc=hash(this,offsetof(Anchor,crc));}bool valid()const{return magic==0x55474134&&crc==hash(this,offsetof(Anchor,crc));}
};
}
