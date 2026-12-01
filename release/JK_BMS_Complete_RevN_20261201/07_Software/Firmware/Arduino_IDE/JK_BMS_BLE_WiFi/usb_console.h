#pragma once
// Newline-delimited commands and one JSON response per command. No unsolicited output.
static String usbReply;
static size_t usbSent=0;
static uint32_t usbReplyAt=0,usbByteAt=0;
static char usbLine[384];static size_t usbUsed=0;static bool usbOverflow=false;
static void usbRespond(const String &s){usbReply=s+"\n";usbSent=0;usbReplyAt=millis();}
static void usbResult(bool ok,const char *message){usbRespond(String("{\"ok\":")+truth(ok)+",\"message\":"+quoted(message)+"}");}
static void usbStatus(){
 Snapshot s;lockState();s=shared;unlockState();
 bool fresh=s.connected&&s.data.valid&&uint32_t(millis()-s.data.updated)<10000;
 String j="{\"ok\":true,\"kind\":\"status\",\"protocol\":1";
 key(j,"firmware",quoted(FIRMWARE));key(j,"connected",truth(s.connected));key(j,"fresh",truth(fresh));
 key(j,"selected",quoted(s.selected));key(j,"address_type",String(s.addressType));
 key(j,"voltage",fresh?number(s.data.voltage):String("null"));key(j,"current",fresh?number(s.data.current):String("null"));
 key(j,"power",fresh?number(s.data.power):String("null"));
 j+=",\"temperatures\":[";for(int i=0;i<5;i++){if(i)j+=',';j+=fresh?number(s.data.temp[i],1):String("null");}j+=']';
 appendHeaterJson(j,s);j+='}';usbRespond(j);
}
static bool usbConfigField(Heat::Config &c,const char *name,const char *value){
 float v;if(!parseNumeric(String(value),v))return false;
 if(!strcmp(name,"on"))c.on=v;else if(!strcmp(name,"off"))c.off=v;
 else if(!strcmp(name,"limit"))c.limit=v;else if(!strcmp(name,"ntclimit"))c.ntcLimit=v;
 else if(!strcmp(name,"ntcdelta"))c.ntcDelta=v;
 else if(!strcmp(name,"minutes")){if(v<1||v>360||v!=floorf(v))return false;c.maxMinutes=uint16_t(v);}
 else if(!strcmp(name,"mode")){if(v<0||v>2||v!=floorf(v))return false;c.mode=uint8_t(v);}
 else if(!strcmp(name,"sensors")){if(v<1||v>31||v!=floorf(v))return false;c.sensors=uint8_t(v);}
 else return false;return true;
}
static void usbCommand(char *line){
 char *ctx=nullptr;char *cmd=strtok_r(line," \t",&ctx);if(!cmd){usbResult(false,"Empty command");return;}
 if(!strcmp(cmd,"help")){usbResult(true,"status | heat start | heat stop | config on=5 off=10 limit=35 ntclimit=40 ntcdelta=3 minutes=360 mode=0 sensors=3 | bms scan | bms list | bms connect AA:BB:CC:DD:EE:FF 0 | bms disconnect. Config validates, stops heating and saves. mode: 0 LIGHT, 1 MEDIUM, 2 BOOST. sensors: bitmask 1..31. USB unplug does not stop heating.");return;}
 if(!strcmp(cmd,"status")&&!strtok_r(nullptr," \t",&ctx)){usbStatus();return;}
 if(!strcmp(cmd,"heat")){
  char *action=strtok_r(nullptr," \t",&ctx);if(!action||strtok_r(nullptr," \t",&ctx)){usbResult(false,"Use heat start/stop");return;}
  if(!strcmp(action,"stop")){stopHeat();usbResult(true,"Heater stopped");return;}
  if(!strcmp(action,"start")){char mac[18];uint8_t type;lockState();memcpy(mac,shared.selected,18);type=shared.addressType;unlockState();bool ok=armHeat(mac,type);usbResult(ok,ok?"Heater armed; protections remain active":"Start rejected: configure heater, connect BMS and check fresh BMS/DS18B20 data");return;}
 }
 if(!strcmp(cmd,"config")){
  lockState();auto c=heatConfig;unlockState();bool any=false;char *part;
  while((part=strtok_r(nullptr," \t",&ctx))){char *eq=strchr(part,'=');if(!eq){usbResult(false,"Expected key=value");return;}*eq=0;
   if(!usbConfigField(c,part,eq+1)){usbResult(false,"Unknown field or invalid number");return;}any=true;}
  if(!any||!Heat::valid(c)){usbResult(false,"Invalid thresholds/configuration; no changes");return;}
  stopHeat();Preferences p;bool ok=false;if(p.begin("jk-heat",false)){ok=p.putBytes("config",&c,sizeof(c))==sizeof(c);p.end();}
  if(ok){lockState();heatConfig=c;heatConfigured=true;unlockState();}
  usbResult(ok,ok?"Settings saved; heater OFF. Use heat start":"Save failed; heater OFF");return;
 }
 if(!strcmp(cmd,"bms")){
  char *action=strtok_r(nullptr," \t",&ctx);if(!action){usbResult(false,"Missing BMS action");return;}
  BleCommand b;
  if(!strcmp(action,"connect")){
   char *mac=strtok_r(nullptr," \t",&ctx),*type=strtok_r(nullptr," \t",&ctx);
   if(!mac||strlen(mac)!=17||!type||strlen(type)!=1||type[0]<'0'||type[0]>'3'||strtok_r(nullptr," \t",&ctx)){usbResult(false,"Expected bms connect MAC TYPE(0..3)");return;}
   for(int i=0;i<17;i++)if((i%3==2)?mac[i]!=':':!isxdigit((unsigned char)mac[i])){usbResult(false,"Invalid MAC");return;}
   b.kind=2;b.type=type[0]-'0';snprintf(b.mac,sizeof(b.mac),"%s",mac);lockState();b.mode=shared.mode;unlockState();
  }else{
   if(strtok_r(nullptr," \t",&ctx)){usbResult(false,"Unexpected argument");return;}
   if(!strcmp(action,"list")){
    Snapshot s;lockState();s=shared;unlockState();String j="{\"ok\":true,\"kind\":\"devices\",\"devices\":[";
    for(int i=0;i<s.deviceCount;i++){if(i)j+=',';j+="{\"mac\":"+quoted(s.devices[i].mac);key(j,"type",String(s.devices[i].type));j+='}';}j+="]}";usbRespond(j);return;
   }
   if(!strcmp(action,"scan"))b.kind=1;else if(!strcmp(action,"disconnect"))b.kind=3;else{usbResult(false,"Unknown BMS action");return;}
  }
  bool ok=submitBle(b);usbResult(ok,ok?"BMS action queued; heater disarmed":"BMS queue busy");return;
 }
 usbResult(false,"Unknown command; use help");
}
static void usbConsoleBegin(){Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
 Serial.setTxTimeoutMs(0);
#endif
 usbReply.reserve(3500);}
static void usbConsoleLoop(){
 // Bound both directions. Never wait for a host or call Serial.flush().
 if(usbReply.length()){
  if(uint32_t(millis()-usbReplyAt)>1500){usbReply="";usbSent=0;}
  else{int room=Serial.availableForWrite();size_t left=usbReply.length()-usbSent;
   if(room>0){size_t n=left<size_t(room)?left:size_t(room);if(n>64)n=64;usbSent+=Serial.write((const uint8_t*)usbReply.c_str()+usbSent,n);}
   if(usbSent>=usbReply.length()){usbReply="";usbSent=0;}else return;}
 }
 if((usbUsed||usbOverflow)&&uint32_t(millis()-usbByteAt)>2000){usbUsed=0;usbOverflow=false;usbResult(false,"Partial command timed out");return;}
 for(int budget=0;budget<64&&Serial.available();budget++){
  char c=char(Serial.read());usbByteAt=millis();if(c=='\r')continue;
  if(c=='\n'){usbLine[usbUsed]=0;if(usbOverflow)usbResult(false,"Command too long");else usbCommand(usbLine);usbUsed=0;usbOverflow=false;return;}
  if(c=='\b'||c==127){if(usbUsed&&!usbOverflow)--usbUsed;continue;}
  if(c<32||c>126){usbOverflow=true;continue;}
  if(usbUsed<sizeof(usbLine)-1&&!usbOverflow)usbLine[usbUsed++]=c;else usbOverflow=true;
 }
}
