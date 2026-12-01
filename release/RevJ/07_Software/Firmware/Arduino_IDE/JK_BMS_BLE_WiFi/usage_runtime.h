#pragma once
#include "usage_core.h"
#include <LittleFS.h>
#include <esp_timer.h>
#include <time.h>
static Usage::Engine usageEngine;
static Usage::Clock usageClock;
static SemaphoreHandle_t usageMutex=nullptr;
static bool usageMounted=false,usageIoError=false,usageLogFull=false,usageReportsFull=false,usageTaskReady=false,usageTraceBad=false,usageReportBad=false;
static uint32_t usageTraceBytes=0,usageReportBytes=0,usageClockBytes=0;
static bool usageClockBad=false,usageAnchorSaved=false;
static uint8_t usageCpNext=0;
static uint64_t usageLastLog=0,usageLastCheckpoint=0;
static constexpr uint32_t USAGE_TRACE_LIMIT=1536*1024,USAGE_REPORT_LIMIT=192*1024;
struct UsagePoint{uint64_t mono;float voltage,current,power;uint32_t valid;};
static UsagePoint usagePoints[180]={};static uint16_t usagePointCount=0,usagePointAt=0;
static uint64_t usageNow(){return uint64_t(esp_timer_get_time())/1000;}
static void usageLock(){if(usageMutex)xSemaphoreTake(usageMutex,portMAX_DELAY);}
static void usageUnlock(){if(usageMutex)xSemaphoreGive(usageMutex);}
static String usageU64(uint64_t v){char b[24];snprintf(b,sizeof(b),"%llu",(unsigned long long)v);return String(b);}
static void usageDate(uint64_t epoch,char *out,size_t n,int32_t offset=0){
 if(!epoch){snprintf(out,n,"UNSYNCED");return;}time_t t=epoch/1000+offset*60;struct tm tm;gmtime_r(&t,&tm);strftime(out,n,"%Y-%m-%d %H:%M:%S",&tm);
}
static bool usageWriteFile(const char *path,const void *data,size_t size){
 File f=LittleFS.open(path,"w");if(!f)return false;bool ok=f.write((const uint8_t*)data,size)==size;f.flush();f.close();return ok;
}
static void usageCheckpoint(){
 if(!usageMounted)return;
 Usage::Checkpoint cp;cp.state=usageEngine.state;cp.seal();const char *path=usageCpNext?"/usage-b.chk":"/usage-a.chk";
 if(usageWriteFile(path,&cp,sizeof(cp))){usageCpNext^=1;usageLastCheckpoint=usageNow();}else usageIoError=true;
}
static bool usageAppend(const char *path,const Usage::Record &r,uint32_t &bytes,uint32_t cap,bool &full,bool bad){
 if(!usageMounted||bad)return false;
 if(bytes+sizeof(r)>cap || LittleFS.totalBytes()-LittleFS.usedBytes()<32768){full=true;return false;}
 File f=LittleFS.open(path,LittleFS.exists(path)?"r+":"w");
 if(!f || !f.seek(bytes)){usageIoError=true;return false;}
 bool ok=f.write((const uint8_t*)&r,sizeof(r))==sizeof(r);f.flush();f.close();
 if(ok)bytes+=sizeof(r);else usageIoError=true;return ok;
}
static void usagePersist(void *,Usage::Event event,uint64_t now,uint64_t epoch){
 auto &s=usageEngine.state;if(!s.slots)return;
 Usage::Record r;r.seq=++s.seq;r.event=event;r.active=s.active;r.nextSession=s.nextSession;r.boot=usageClock.boot;r.mono=now;r.epoch=epoch;
 r.slot=s.session.slot;r.session=s.session;r.battery=s.battery[r.slot];r.fresh=usageEngine.live?1:0;
 r.voltage=usageEngine.latest.voltage;r.current=usageEngine.latest.current;r.minCell=usageEngine.latest.minCell;
 if(event==Usage::EVENT_END){r.fresh=0;r.voltage=s.session.endV;r.current=0;}
 r.seal();usageAppend("/usage.trace",r,usageTraceBytes,USAGE_TRACE_LIMIT,usageLogFull,usageTraceBad);
 if(event==Usage::EVENT_LOW_VOLTAGE || event==Usage::EVENT_END)usageAppend("/usage.reports",r,usageReportBytes,USAGE_REPORT_LIMIT,usageReportsFull,usageReportBad);
 usageLastLog=now;
 if(event!=Usage::EVENT_SAMPLE || now-usageLastCheckpoint>=30000)usageCheckpoint();
}
static uint32_t usageReplay(const char *path,bool &bad){
 File f=LittleFS.open(path,"r");if(!f)return 0;Usage::Record r;uint32_t bytes=0;
 while(f.available()>=int(sizeof(r))){if(f.read((uint8_t*)&r,sizeof(r))!=sizeof(r)||!r.valid()){bad=true;break;}Usage::restore(usageEngine.state,r);bytes+=sizeof(r);}
 // A partial final record is ignored and overwritten at the next append.
 f.close();return bytes;
}
static void usageLoad(){
 Usage::Checkpoint best;bool have=false;
 for(int i=0;i<2;++i){File f=LittleFS.open(i?"/usage-b.chk":"/usage-a.chk","r");Usage::Checkpoint cp;
  if(f && f.size()==sizeof(cp) && f.read((uint8_t*)&cp,sizeof(cp))==sizeof(cp) && cp.valid() && (!have||cp.state.seq>=best.state.seq)){best=cp;have=true;usageCpNext=i^1;}f.close();}
 if(have)usageEngine.state=best.state;
 usageTraceBytes=usageReplay("/usage.trace",usageTraceBad);usageReportBytes=usageReplay("/usage.reports",usageReportBad);
 File clockFile=LittleFS.open("/usage.clock","r");Usage::Anchor anchor;
 while(clockFile && clockFile.available()>=int(sizeof(anchor))){if(clockFile.read((uint8_t*)&anchor,sizeof(anchor))!=sizeof(anchor)||!anchor.valid()){usageClockBad=true;break;}usageClockBytes+=sizeof(anchor);}clockFile.close();
 if(usageTraceBad||usageReportBad||usageClockBad)usageIoError=true;
}
static void usageWorker(void *){
 uint32_t lastUpdate=0;char lastMac[18]={};uint8_t lastType=255;uint64_t lastPoint=0;
 for(;;){
  Usage::Input in;uint32_t updated=0;
  lockState();in.fresh=shared.connected&&shared.data.valid&&uint32_t(millis()-shared.data.updated)<=5000;updated=shared.data.updated;
  snprintf(in.mac,sizeof(in.mac),"%s",shared.selected);in.type=shared.addressType;in.voltage=shared.data.voltage;in.current=shared.data.current;in.minCell=shared.data.minimum;
  if(shared.settingsValid)in.autoUVP=shared.settings[0];unlockState();
  const uint64_t now=usageNow();usageLock();
  if(in.fresh){if(updated!=lastUpdate||strcmp(lastMac,in.mac)||lastType!=in.type){if(strcmp(lastMac,in.mac)||lastType!=in.type){usagePointCount=usagePointAt=0;}usageEngine.sample(in,now,usageClock.epoch(now),usageClock.boot);lastUpdate=updated;lastType=in.type;snprintf(lastMac,18,"%s",in.mac);}}
  else usageEngine.missing(now,usageClock.epoch(now));
  if(usageEngine.state.active && now-usageLastLog>=usageEngine.config.intervalSec*1000ULL)usagePersist(nullptr,Usage::EVENT_SAMPLE,now,usageClock.epoch(now));
  if(now-lastPoint>=5000){lastPoint=now;usagePoints[usagePointAt]={now,in.voltage,in.current,in.voltage*in.current,uint32_t(in.fresh)};usagePointAt=(usagePointAt+1)%180;if(usagePointCount<180)++usagePointCount;}
  usageUnlock();vTaskDelay(pdMS_TO_TICKS(200));
 }
}
static void usageBegin(){
 usageMutex=xSemaphoreCreateMutex();if(!usageMutex){usageIoError=true;return;}
 Preferences p;bool bootOk=false;
 if(p.begin("jk-usage",false)){
  uint32_t boot=p.getUInt("boot",0)+1;if(!boot)boot=1;bootOk=p.putUInt("boot",boot)==sizeof(uint32_t);usageClock.boot=boot;
  usageClock.tzMinutes=p.getInt("tz",0);Usage::Config c;if(p.getBytesLength("config")==sizeof(c)&&p.getBytes("config",&c,sizeof(c))==sizeof(c)&&Usage::valid(c))usageEngine.config=c;p.end();
 }
 usageMounted=LittleFS.begin(false,"/littlefs",10,"spiffs");
 if(usageMounted)usageLoad();if(!bootOk){usageIoError=true;return;}
 usageEngine.emit=usagePersist;usageEngine.recover(usageNow(),0);
 usageTaskReady=xTaskCreate(usageWorker,"jk-usage",8192,nullptr,1,nullptr)==pdPASS;
}
struct UsageView{Usage::State state;Usage::Input input;Usage::Config config;Usage::Clock clock;bool live,mounted,error,full,reportsFull,task,slotsFull;float warning;uint32_t traceBytes;};
static UsageView usageView(){usageLock();UsageView v={usageEngine.state,usageEngine.latest,usageEngine.config,usageClock,usageEngine.live,usageMounted,usageIoError,usageLogFull,usageReportsFull,usageTaskReady,usageEngine.slotsFull,usageEngine.effectiveWarn,usageTraceBytes};usageUnlock();return v;}
static void usageTimeAction(){
 String text=server.arg("epoch_ms"),tzText=server.arg("tz_minutes");char *end=nullptr;
 unsigned long long utc=strtoull(text.c_str(),&end,10);bool valid=text.length()&&end&&!*end&&utc>=1577836800000ULL&&utc<=4102444800000ULL;
 long tz=strtol(tzText.c_str(),&end,10);valid=valid&&tzText.length()&&end&&!*end&&tz>=-840&&tz<=840;
 if(!valid){server.send(400,"text/plain","Invalid UTC time or timezone");return;}
 usageLock();uint64_t now=usageNow();const int64_t correction=int64_t(utc)-int64_t(usageClock.epoch(now));
 const bool needAnchor=!usageAnchorSaved||correction>2000||correction< -2000||usageClock.tzMinutes!=tz;usageClock.sync(now,utc,tz);
 auto &s=usageEngine.state.session;if(s.boot==usageClock.boot&&s.id){if(!s.startEpoch)s.startEpoch=usageClock.epoch(s.startMono);if(!s.endEpoch)s.endEpoch=usageClock.epoch(s.lastActiveMono);}
 Usage::Anchor a;a.boot=usageClock.boot;a.mono=now;a.epoch=utc;a.tz=tz;a.seal();
 bool saved=usageAnchorSaved;if(needAnchor){saved=false;}if(needAnchor && usageMounted && !usageClockBad){File f=LittleFS.open("/usage.clock",LittleFS.exists("/usage.clock")?"r+":"w");if(f && usageClockBytes+sizeof(a)<=32768 && f.seek(usageClockBytes)){saved=f.write((uint8_t*)&a,sizeof(a))==sizeof(a);f.flush();if(saved){usageClockBytes+=sizeof(a);usageAnchorSaved=true;}}f.close();if(!saved)usageIoError=true;usageCheckpoint();}
 Preferences prefsTime;if(prefsTime.begin("jk-usage",false)){if(prefsTime.getInt("tz",0)!=tz)prefsTime.putInt("tz",tz);prefsTime.end();}
 usageUnlock();server.send(200,"application/json",String("{\"ok\":true,\"saved\":")+(saved?"true":"false")+"}");
}
static bool usageFloatArg(const char *name,float &out){String s=server.arg(name);if(!s.length())return false;char *e=nullptr;out=strtof(s.c_str(),&e);return e&&!*e&&isfinite(out);}
static void usageConfigAction(){
 Usage::Config c;float period;
 if(!usageFloatArg("threshold",c.threshold)||!usageFloatArg("cell_warn",c.cellWarn)||!usageFloatArg("pack_warn",c.packWarn)||!usageFloatArg("margin",c.margin)||!usageFloatArg("period",period)||period<5||period>60||floorf(period)!=period){server.send(400,"text/plain","Invalid fields");return;}
 c.intervalSec=period;if(!Usage::valid(c)){server.send(400,"text/plain","Out of range");return;}
 Preferences p;bool ok=false;if(p.begin("jk-usage",false)){ok=p.putBytes("config",&c,sizeof(c))==sizeof(c);p.end();}
 if(ok){usageLock();usageEngine.config=c;usageUnlock();}server.send(ok?200:503,"text/plain",ok?"Saved":"NVS write failed");
}
static void usageStorageAction(){
 if(server.arg("confirm")!="ERASE_STATISTICS"){server.send(400,"text/plain","Confirmation required");return;}
 usageLock();const String action=server.arg("action");bool ok=false;
 if(action=="init"&&!usageMounted){ok=LittleFS.format()&&LittleFS.begin(false,"/littlefs",10,"spiffs");usageMounted=ok;}
 else if(action=="clear"&&usageMounted){
  bool a=!LittleFS.exists("/usage.trace")||LittleFS.remove("/usage.trace");bool b=!LittleFS.exists("/usage.reports")||LittleFS.remove("/usage.reports");
  if(a){usageTraceBytes=0;usageLogFull=usageTraceBad=false;}if(b){usageReportBytes=0;usageReportsFull=usageReportBad=false;}ok=a&&b;
 }
 if(ok){usageTraceBytes=usageReportBytes=0;usageLogFull=usageReportsFull=usageTraceBad=usageReportBad=usageIoError=false;usageCheckpoint();}
 usageUnlock();server.send(ok?200:503,"text/plain",ok?"Ready; lifetime totals retained":"Storage operation failed");
}
// Snapshot-sized reads avoid holding the statistics lock while a phone downloads a file.
struct UsageAnchors{
 Usage::Anchor list[64];unsigned count=0;
 void load(){File f=LittleFS.open("/usage.clock","r");Usage::Anchor a;while(f&&f.available()>=int(sizeof(a))){if(f.read((uint8_t*)&a,sizeof(a))!=sizeof(a)||!a.valid())break;bool exists=false;for(unsigned i=0;i<count;++i)if(list[i].boot==a.boot)exists=true;if(!exists){if(count==64){memmove(list,list+1,63*sizeof(a));--count;}list[count++]=a;}}f.close();}
 uint64_t epoch(uint32_t boot,uint64_t mono,uint64_t stored)const{if(stored)return stored;for(unsigned i=0;i<count;++i)if(list[i].boot==boot){int64_t t=int64_t(list[i].epoch)+int64_t(mono)-int64_t(list[i].mono);return t>0?uint64_t(t):0;}return 0;}
};
static String usageRecordCsv(const Usage::Record &r,const UsageAnchors &anchors,bool report){
 const auto &s=r.session;char date[24];uint64_t utc=anchors.epoch(r.boot,r.mono,r.epoch);usageDate(utc,date,sizeof(date));
 String row;row.reserve(600);
 row+=String(r.seq)+","+String(r.boot)+","+usageU64(r.mono)+","+(utc?usageU64(utc):String(""))+","+(utc?String(date):String(""))+","+r.battery.mac+","+String(r.battery.addressType)+","+String(s.id)+","+Usage::kindName(s.kind)+","+String(r.event)+",";
 if(report){
  uint64_t start=anchors.epoch(s.boot,s.startMono,s.startEpoch),finish=anchors.epoch(s.boot,s.lastActiveMono,s.endEpoch);char a[24],b[24];usageDate(start,a,sizeof(a));usageDate(finish,b,sizeof(b));
  row+=String(start?a:"")+","+String(finish?b:"")+","+usageU64(s.activeMs)+","+String(s.ah,6)+","+String(s.wh,6)+","+String(s.startV,3)+","+String(s.endV,3)+","+String(s.minV,3)+","+String(s.peakA,3)+","+String(s.peakW,3)+","+Usage::reasonName(s.reason)+","+String(s.low)+","+String(r.active);
 }else row+=String(r.fresh)+","+String(r.voltage,3)+","+String(r.current,3)+","+String(r.voltage*r.current,3)+","+String(r.minCell,3)+","+String(s.ah,6)+","+String(s.wh,6);
 row+='\n';return row;
}
static void usageDownload(bool reports){
 if(!usageMounted){server.send(503,"text/plain","Initialize statistics storage first");return;}
 usageLock();if(usageEngine.state.active)usagePersist(nullptr,Usage::EVENT_SAMPLE,usageNow(),usageClock.epoch(usageNow()));uint32_t limit=reports?usageReportBytes:usageTraceBytes;usageUnlock();
 File f=LittleFS.open(reports?"/usage.reports":"/usage.trace","r");UsageAnchors anchors;anchors.load();
 if(!server.beginDownload(reports?"battery_sessions.csv":"battery_samples.csv"))return;
 String header="sequence,boot_id,monotonic_ms,epoch_ms,utc,battery_mac,address_type,session_id,direction,event,";
 header+=reports?"start_utc,end_utc,measured_active_ms,Ah,Wh,start_V,end_V,min_V,peak_A,peak_W,reason,low_voltage,partial\n":"fresh,voltage_V,current_A,power_W,min_cell_V,session_Ah,session_Wh\n";
 if(!server.sendChunk(header))return;
 Usage::Record r;for(uint32_t pos=0;f&&pos+sizeof(r)<=limit;pos+=sizeof(r)){
  if(f.read((uint8_t*)&r,sizeof(r))!=sizeof(r)||!r.valid())break;
  if(!server.sendChunk(usageRecordCsv(r,anchors,reports)))return;
  panelLoop();delay(1);
 }f.close();server.endDownload();
}
static void usageTotalsDownload(){
 UsageView v=usageView();if(!server.beginDownload("battery_totals.csv"))return;
 if(!server.sendChunk("battery_mac,address_type,charge_Ah,discharge_Ah,charge_Wh,discharge_Wh,charge_sessions,discharge_sessions,recorded_at_epoch_ms\n"))return;
 for(uint32_t i=0;i<v.state.slots;++i){auto &b=v.state.battery[i];String row=String(b.mac)+","+String(b.addressType)+","+String(b.chargeAh,6)+","+String(b.dischargeAh,6)+","+String(b.chargeWh,6)+","+String(b.dischargeWh,6)+","+String(b.charges)+","+String(b.discharges)+","+usageU64(v.clock.epoch(usageNow()))+"\n";if(!server.sendChunk(row))return;}
 server.endDownload();
}
static void usageApi(){
 UsageView v=usageView();UsagePoint points[180];uint16_t count;
 usageLock();count=usagePointCount;for(unsigned i=0;i<count;++i)points[i]=usagePoints[(usagePointAt+180-count+i)%180];usageUnlock();
 const auto &s=v.state.session;String j="{\"version\":4";j.reserve(16000);
 key(j,"live",truth(v.live));key(j,"active",truth(v.state.active));key(j,"direction",quoted(Usage::kindName(v.state.active?s.kind:0)));
 key(j,"voltage",v.live?number(v.input.voltage):String("null"));key(j,"current",v.live?number(v.input.current):String("null"));key(j,"power",v.live?number(v.input.voltage*v.input.current):String("null"));
 key(j,"battery",quoted(v.input.mac));key(j,"synced",truth(v.clock.synced));key(j,"now",usageU64(v.clock.epoch(usageNow())));key(j,"boot",String(v.clock.boot));
 uint64_t start=s.startEpoch;if(!start&&s.boot==v.clock.boot)start=v.clock.epoch(s.startMono);
 uint64_t end=s.endEpoch;if(!end&&s.boot==v.clock.boot)end=v.clock.epoch(s.lastActiveMono);
 key(j,"end",s.id?usageU64(end):String("0"));key(j,"start",s.id?usageU64(start):String("0"));key(j,"session",String(s.id));key(j,"ah",String(s.ah,6));key(j,"wh",String(s.wh,6));key(j,"active_s",usageU64(s.activeMs/1000));key(j,"reason",quoted(Usage::reasonName(s.reason)));
 key(j,"low",truth(s.low));key(j,"warning",number(v.warning));key(j,"mounted",truth(v.mounted));key(j,"io_error",truth(v.error));key(j,"full",truth(v.full));key(j,"reports_full",truth(v.reportsFull));key(j,"task",truth(v.task));key(j,"slots_full",truth(v.slotsFull));key(j,"log_bytes",String(v.traceBytes));key(j,"log_limit",String(USAGE_TRACE_LIMIT));
 key(j,"threshold",number(v.config.threshold));key(j,"cell_warn",number(v.config.cellWarn));key(j,"pack_warn",number(v.config.packWarn));key(j,"margin",number(v.config.margin));key(j,"period",String(v.config.intervalSec));
 j+=",\"totals\":[";for(uint32_t i=0;i<v.state.slots;++i){auto &b=v.state.battery[i];if(i)j+=',';j+="{\"mac\":";j+=quoted(b.mac);key(j,"type",String(b.addressType));key(j,"charge_ah",String(b.chargeAh,6));key(j,"discharge_ah",String(b.dischargeAh,6));key(j,"charge_wh",String(b.chargeWh,6));key(j,"discharge_wh",String(b.dischargeWh,6));key(j,"charges",String(b.charges));key(j,"discharges",String(b.discharges));j+='}';}
 j+="],\"points\":[";for(unsigned i=0;i<count;++i){const auto &p=points[i];if(i)j+=',';j+='[';j+=usageU64(p.mono);j+=',';j+=usageU64(v.clock.epoch(p.mono));j+=',';j+=p.valid?number(p.voltage):String("null");j+=',';j+=p.valid?number(p.current):String("null");j+=',';j+=p.valid?number(p.power):String("null");j+=']';}j+="]}";server.send(200,"application/json",j);
}
