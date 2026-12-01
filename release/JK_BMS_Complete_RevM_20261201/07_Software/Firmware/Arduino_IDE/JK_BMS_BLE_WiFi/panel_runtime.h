#pragma once
#include "heater_logic.h"
#include "tft_panel.h"
#include "game_records.h"
#include <driver/gpio.h>
static Heat::Config heatConfig;
static Heat::Controller heatControl;
static bool heatConfigured=false, heatArmed=false, heatTaskReady=false;
static char heatBattery[18]={};static uint8_t heatAddressType=0;
static TFTPanel screen;
static BagTemp::Reading ntcReading;
static bool ntcTaskReady=false;
#include "src/OneWire/OneWire.h"
static void ntcWorker(void *){
  OneWire bus(DS18B20_GPIO);BagTemp::Driver<OneWire> sensor(bus);
  for(;;){
    BagTemp::Reading r;auto state=sensor.start(millis());
    if(state==BagTemp::WAIT){vTaskDelay(pdMS_TO_TICKS(800));r=sensor.finish(millis());}
    else{r.state=state;r.updated=millis();}
    lockState();ntcReading=BagTemp::qualify(r,ntcReading);unlockState();
    vTaskDelay(pdMS_TO_TICKS(r.state==BagTemp::OK?200:1000));
  }
}
static float heaterEstimate(const Snapshot &s,const Heat::Config &c,uint32_t now){
  const bool eligible=c.onlyHeater && s.connected && s.data.valid && uint32_t(now-s.data.updated)<10000
    && !strcmp(c.currentMac,s.selected) && c.currentType==s.addressType;
  return Heat::estimateCurrent(s.data.current,c.idleAmps,eligible);
}
static const char *ntcStatus(const BagTemp::Reading &n,uint32_t now){
  if(uint32_t(now-n.updated)>=BagTemp::STALE_MS)return "stale";
  if(n.state==BagTemp::OK && n.good<3)return "wait";
  return BagTemp::name(n.state);
}
static void tempText(char *out,size_t n,float value,bool valid,bool required=true){
  if(!valid)snprintf(out,n,"--");else if(!isfinite(value))snprintf(out,n,required?"ERR":"--");else snprintf(out,n,"%.1f",value);
}
static void relayOutput(bool on){gpio_set_level(gpio_num_t(RELAY_GPIO),on==RELAY_ACTIVE_HIGH?1:0);}
static void heatStopLocked(){heatArmed=false;heatControl.reset(millis());relayOutput(false);}
static void stopHeat(){lockState();autoHeatPending=false;heatStopLocked();unlockState();}
static Heat::Input heatInputLocked(){
  Heat::Input v;v.connected=shared.connected && !strcmp(shared.selected,heatBattery) && shared.addressType==heatAddressType;
  v.valid=shared.data.valid;v.updated=shared.data.updated;v.frame=shared.cells;
  v.errors=shared.data.errors;v.wireWarnings=shared.data.wireWarnings;
  memcpy(v.temp,shared.data.temp,sizeof(v.temp));v.ntc=ntcReading;return v;
}
static void heatTickLocked(uint32_t now){
    if(Startup::eligible(startupConfig,autoHeatPending,heatArmed,heatConfigured && Heat::valid(heatConfig),heatTaskReady,ntcTaskReady && BagTemp::fresh(ntcReading,now),shared.connected,shared.data.valid,uint32_t(now-shared.data.updated),shared.selected,shared.addressType)){
      // Consume only once; never reset a timeout or manual stop in this session.
      autoHeatPending=false;heatControl.reset(now);
      snprintf(heatBattery,sizeof(heatBattery),"%s",shared.selected);heatAddressType=shared.addressType;heatArmed=true;
    }
    const Heat::Input v=heatInputLocked();
    heatControl.tick(heatConfig,v,heatArmed && heatConfigured,now);relayOutput(heatControl.on);
}
static void heatWorker(void *){
  for(;;){lockState();heatTickLocked(millis());unlockState();vTaskDelay(pdMS_TO_TICKS(50));}
}
static bool armHeat(const char *expected,uint8_t type){
  lockState();const uint32_t now=millis();
  const bool ok=heatTaskReady && ntcTaskReady && BagTemp::fresh(ntcReading,now) && heatConfigured && Heat::valid(heatConfig) && shared.selected[0]
    && !strcmp(shared.selected,expected) && shared.addressType==type && shared.connected
    && shared.data.valid && uint32_t(now-shared.data.updated)<10000;
  autoHeatPending=false;heatStopLocked();
  if(ok){snprintf(heatBattery,sizeof(heatBattery),"%s",shared.selected);heatAddressType=shared.addressType;heatArmed=true;}
  unlockState();return ok;
}
static void startPanel(){
  // Set output latch BEFORE enabling output. External resistor holds OFF during reset.
  relayOutput(false);gpio_set_direction(gpio_num_t(RELAY_GPIO),GPIO_MODE_OUTPUT);
  pinMode(BUTTON_UP,INPUT_PULLUP);pinMode(BUTTON_DOWN,INPUT_PULLUP);pinMode(BUTTON_OK,INPUT_PULLUP);
  Preferences p;
  if(p.begin("jk-heat",true)){
    Heat::Config c;
    if(p.getBytesLength("config")==sizeof(c) && p.getBytes("config",&c,sizeof(c))==sizeof(c) && Heat::valid(c)){
      heatConfig=c;heatConfigured=true;
    }p.end();
  }
  if(p.begin("jk-start",true)){
    Startup::Config c;
    if(p.getBytesLength("config")==sizeof(c) && p.getBytes("config",&c,sizeof(c))==sizeof(c) && Startup::valid(c))startupConfig=c;
    p.end();
  }
  autoConnectEnabled.store(startupConfig.connect);autoHeatPending=startupConfig.heat;
  ntcTaskReady=xTaskCreate(ntcWorker,"jk-ds18b20",3072,nullptr,1,nullptr)==pdPASS;
  heatControl.reset(millis());
  heatTaskReady=xTaskCreate(heatWorker,"jk-heat",3072,nullptr,2,nullptr)==pdPASS;
  screen.begin();
}
static bool submitBle(const BleCommand &cmd){
  // Queue and heater disarm are atomic relative to the heater worker.
  lockState();const bool ok=xQueueSend(commandQueue,&cmd,0)==pdTRUE;
  if(ok){
    heatStopLocked();
    autoHeatPending=cmd.kind==2 && Startup::matches(startupConfig,cmd.mac,cmd.type);
  }
  unlockState();return ok;
}
// Called only by the main loop (web/buttons), never from the heater worker.
static bool saveStartup(bool connect,bool heat,const char *expected,uint8_t type){
  Startup::Config c;c.connect=connect;c.heat=heat;
  lockState();
  const bool match=shared.selected[0] && !strcmp(shared.selected,expected) && shared.addressType==type;
  const bool allowed=!heat || (match && heatConfigured && Heat::valid(heatConfig));
  unlockState();if(!allowed)return false;
  if(heat){snprintf(c.mac,sizeof(c.mac),"%s",expected);c.type=type;}
  if(!Startup::valid(c))return false;
  // Prevent old policy from firing while the new one is being persisted.
  stopHeat();
  Preferences p;bool saved=false;
  if(p.begin("jk-start",false)){saved=p.putBytes("config",&c,sizeof(c))==sizeof(c);p.end();}
  if(!saved)return false;
  lockState();startupConfig=c;autoHeatPending=c.heat;unlockState();
  autoConnectEnabled.store(c.connect);startupRevision.fetch_add(1);return true;
}
static void startupAction(){
  const String connect=server.arg("connect"),heat=server.arg("heat"),mac=server.arg("mac"),type=server.arg("type");
  if(!(connect=="0" || connect=="1") || !(heat=="0" || heat=="1") || !(type=="0" || type=="1" || type=="2" || type=="3")){
    server.send(400,"text/plain","Invalid startup settings");return;
  }
  if(!saveStartup(connect=="1",heat=="1",mac.c_str(),uint8_t(type.toInt()))){
    server.send(400,"text/plain","Not saved: select saved BMS and save heater settings first; check storage");return;
  }
  server.send(200,"application/json","{\"ok\":true}");
}
static bool parseNumeric(const String &s,float &out){
  if(!s.length())return false;char *end=nullptr;out=strtof(s.c_str(),&end);
  return end && end!=s.c_str() && !*end && isfinite(out);
}
static void heaterAction(){
  if(server.arg("action")=="stop"){stopHeat();server.send(200,"application/json","{\"ok\":true}");return;}
  Heat::Config c;float sensors,minutes,mode;
  const String enable=server.arg("enable"),only=server.arg("only");
  if(!parseNumeric(server.arg("on"),c.on) || !parseNumeric(server.arg("off"),c.off)
     || !parseNumeric(server.arg("limit"),c.limit) || !parseNumeric(server.arg("sensors"),sensors)
     || !parseNumeric(server.arg("minutes"),minutes) || !parseNumeric(server.arg("mode"),mode)
     || !parseNumeric(server.arg("ntclimit"),c.ntcLimit) || !parseNumeric(server.arg("ntcdelta"),c.ntcDelta)
     || !parseNumeric(server.arg("idle"),c.idleAmps) || !(only=="0" || only=="1")
     || mode<0 || mode>2 || mode!=floorf(mode) || sensors<1 || sensors>31 || sensors!=floorf(sensors)
     || minutes<1 || minutes>360 || minutes!=floorf(minutes) || !(enable=="0" || enable=="1")){
    server.send(400,"text/plain","Invalid heater settings");return;
  }
  c.sensors=uint8_t(sensors);c.maxMinutes=uint16_t(minutes);c.mode=uint8_t(mode);c.onlyHeater=only=="1";
  if(c.onlyHeater){
    const String mac=server.arg("mac"),type=server.arg("type");
    lockState();const bool match=mac.length()==17 && mac==shared.selected && type==String(shared.addressType);unlockState();
    if(!match){server.send(400,"text/plain","Select the BMS before enabling current estimation");return;}
    snprintf(c.currentMac,sizeof(c.currentMac),"%s",mac.c_str());c.currentType=uint8_t(type.toInt());
  }
  if(!Heat::valid(c)){server.send(400,"text/plain","Invalid thresholds, DS18B20 limits, mode or idle current");return;}
  stopHeat();
  Preferences p;bool saved=false;
  if(p.begin("jk-heat",false)){saved=p.putBytes("config",&c,sizeof(c))==sizeof(c);p.end();}
  if(!saved){server.send(503,"text/plain","Could not save settings; heater OFF");return;}
  lockState();heatConfig=c;heatConfigured=true;unlockState();
  if(enable=="1"){
    const String mac=server.arg("mac"),type=server.arg("type");
    if(!(type=="0" || type=="1" || type=="2" || type=="3") || !armHeat(mac.c_str(),uint8_t(type.toInt()))){
      server.send(400,"text/plain","Saved, heater OFF: check selected BMS and DS18B20, then wait for live data");return;
    }
  }
  server.send(200,"application/json","{\"ok\":true}");
}
static void appendHeaterJson(String &j,const Snapshot &s){
  lockState();const auto c=heatConfig;const auto h=heatControl;const auto n=ntcReading;const bool armed=heatArmed,configured=heatConfigured;const auto boot=startupConfig;const bool pending=autoHeatPending;unlockState();
  j+=",\"heater\":{\"configured\":"+truth(configured);
  key(j,"auto_connect",truth(boot.connect));key(j,"auto_heat",truth(boot.heat));key(j,"auto_pending",truth(pending));key(j,"auto_mac",quoted(boot.mac));
  key(j,"armed",truth(armed));key(j,"relay",truth(h.on));key(j,"reason",quoted(Heat::name(h.reason)));
  key(j,"on",number(c.on,1));key(j,"off",number(c.off,1));key(j,"limit",number(c.limit,1));
  key(j,"sensors",String(c.sensors));key(j,"minutes",String(c.maxMinutes));
  key(j,"mode",String(c.mode));key(j,"mode_name",quoted(Heat::modeName(c.mode)));key(j,"phase_s",String(h.remaining));
  key(j,"ntc_limit",number(c.ntcLimit,1));key(j,"ntc_delta",number(c.ntcDelta,1));
  key(j,"ntc",BagTemp::fresh(n,millis())?number(n.celsius,1):String("null"));
  key(j,"ntc_status",quoted(ntcStatus(n,millis())));key(j,"ntc_mv",String("null"));key(j,"ntc_gpio",String(DS18B20_GPIO));key(j,"sensor_type",quoted("DS18B20"));
  key(j,"ntc_task",truth(ntcTaskReady));key(j,"only_heater",truth(c.onlyHeater));key(j,"idle_a",number(c.idleAmps,3));
  key(j,"estimated_a",number(heaterEstimate(s,c,millis()),3));
  key(j,"episode_s",h.episode?String(uint32_t(millis()-h.started)/1000):String("null"));
  key(j,"cold",number(h.cold,1));key(j,"hot",number(h.hot,1));key(j,"task_ready",truth(heatTaskReady));
  key(j,"gpio",String(RELAY_GPIO));key(j,"active_high",truth(RELAY_ACTIVE_HIGH));
  key(j,"screen",truth(screen.present));key(j,"screen_type",quoted("ST7789 240x320 SPI"));j+='}';
}
static bool changeHeatMode(int delta){
  stopHeat();lockState();auto c=heatConfig;const bool configured=heatConfigured;unlockState();
  c.mode=(c.mode+delta+3)%3;
  if(configured){Preferences p;if(!p.begin("jk-heat",false))return false;const bool ok=p.putBytes("config",&c,sizeof(c))==sizeof(c);p.end();if(!ok)return false;}
  lockState();heatConfig=c;unlockState();return true;
}
struct PanelButton {
  bool raw=false,stable=false,longSent=false;uint32_t changed=0,pressed=0;
  // 1 = short on release; 2 = long once. INPUT_PULLUP, button shorts to GND.
  int update(bool down,uint32_t now,uint32_t holdMs=900){
    if(down!=raw){raw=down;changed=now;}
    if(raw!=stable && uint32_t(now-changed)>=35){
      stable=raw;if(stable){pressed=now;longSent=false;}else if(!longSent)return 1;
    }
    if(stable && !longSent && uint32_t(now-pressed)>=holdMs){longSent=true;return 2;}
    return 0;
  }
};
static PanelButton panelButtons[3];
static Tetris::Game tetris;
static Formula::Game formula;
static Arcade::Records gameRecords;
static bool recordsLoaded=false,recordsDirty=false,recordsError=false,runRecorded=false;
static int gamesIndex=0,recordsGame=0;
static void loadGameRecords(){
  if(recordsLoaded)return;
  recordsLoaded=true;
  Preferences p;if(!p.begin("jk-games",false)){recordsError=true;return;}
  const size_t n=p.getBytesLength("top5");
  if(n){Arcade::Records saved;if(n==sizeof(saved) && p.getBytes("top5",&saved,sizeof(saved))==sizeof(saved) && saved.valid())gameRecords=saved;else recordsError=true;}
  p.end();
}
static void saveGameRecords(){
  if(!recordsDirty)return;
  Preferences p;if(!p.begin("jk-games",false)){recordsError=true;return;}
  gameRecords.seal();const bool ok=p.putBytes("top5",&gameRecords,sizeof(gameRecords))==sizeof(gameRecords);p.end();
  recordsError=!ok;if(ok)recordsDirty=false;
}
static void finishGame(unsigned game){
  if(runRecorded)return;
  runRecorded=true;
  const bool changed=game==0?gameRecords.add(0,tetris.score,tetris.level(),tetris.lines):gameRecords.add(1,formula.score,formula.level(),formula.hits);
  recordsDirty=recordsDirty || changed;saveGameRecords();
}

static int panelPage=0,menuIndex=0,deviceIndex=0,cellPage=0,startupIndex=0;
static Nearby panelDevices[24],chosenDevice;static int panelDeviceCount=0;
static bool panelWaiting=false;static uint32_t panelScanAt=0;
static char panelMessage[22]={};static uint32_t panelMessageAt=0;
static void panelNote(const char *message){snprintf(panelMessage,sizeof(panelMessage),"%s",message);panelMessageAt=millis();}
static void panelSelect(const Snapshot &s){
  panelDeviceCount=s.deviceCount;memcpy(panelDevices,s.devices,sizeof(panelDevices));
  for(int i=0;i<panelDeviceCount;++i)for(int k=i+1;k<panelDeviceCount;++k)
    if((panelDevices[k].likely && !panelDevices[i].likely) || (panelDevices[k].likely==panelDevices[i].likely && panelDevices[k].rssi>panelDevices[i].rssi)){
      Nearby t=panelDevices[i];panelDevices[i]=panelDevices[k];panelDevices[k]=t;
    }
  deviceIndex=0;panelPage=2;
}
static void panelKey(int which,int event,const Snapshot &s){
  if(panelPage==9 || panelPage==11){
    const unsigned game=panelPage==9?0:1;
    if(which==2 && event==2){finishGame(game);panelPage=10;screen.leaveGame();return;}
    const bool over=game==0?tetris.over:formula.over;
    if(over){if(which==2 && event==1){finishGame(game);runRecorded=false;if(game==0)tetris.reset(millis(),millis());else formula.reset(millis(),millis());}return;}
    if(game==0 && which==1 && event==2){tetris.hardDrop(millis());return;}
    if(event!=1)return;
    if(which==2){if(game==0)tetris.rotate();else formula.shoot(millis());}
    else {if(game==0)tetris.move(which==0?-1:1);else formula.move(which==0?-1:1);}
    return;
  }
  if(panelPage==10){
    if(which==2 && event==2){panelPage=1;return;}
    if(event!=1)return;
    if(which!=2){gamesIndex=(gamesIndex+(which==0?-1:1)+4)%4;return;}
    if(gamesIndex==0){tetris.reset(millis(),millis());runRecorded=false;panelPage=9;}
    else if(gamesIndex==1){formula.reset(millis(),millis());runRecorded=false;panelPage=11;}
    else if(gamesIndex==2){saveGameRecords();panelPage=12;}
    else panelPage=1;
    return;
  }
  if(panelPage==13){if(which==2 && event)panelPage=1;return;}
  if(panelPage==12){
    if(which==2 && event){panelPage=10;return;}
    if(event==1)recordsGame=1-recordsGame;
    return;
  }
  if(which==2 && event==2){panelPage=panelPage?0:1;return;}
  if(event!=1)return;
  const int delta=which==0?-1:1;
  if(panelPage==0){if(which==2)panelPage=1;else panelPage=4;return;}
  if(panelPage==1){
    if(which!=2){menuIndex=(menuIndex+delta+12)%12;return;}
    BleCommand cmd;
    switch(menuIndex){
      case 0:cmd.kind=1;if(submitBle(cmd)){panelWaiting=true;panelScanAt=millis();panelDeviceCount=0;panelPage=2;}else panelNote("BUSY - RETRY");break;
      case 1:panelSelect(s);break;
      case 2:if(!s.selected[0]){panelNote("NO SAVED BATTERY");break;}
        cmd.kind=2;cmd.type=s.addressType;cmd.mode=s.mode;snprintf(cmd.mac,sizeof(cmd.mac),"%s",s.selected);
        if(submitBle(cmd))panelPage=0;else panelNote("BUSY - RETRY");break;
      case 3:panelPage=6;break;
      case 4:panelPage=4;break;
      case 5:panelPage=5;cellPage=0;break;
      case 6:panelPage=7;break;
      case 7:cmd.kind=3;if(submitBle(cmd))panelPage=0;else panelNote("BUSY - RETRY");break;
      case 8:panelPage=8;startupIndex=0;break;
      case 9:loadGameRecords();panelPage=10;gamesIndex=0;break;
      case 10:panelPage=13;break;
      case 11:panelPage=0;break;
    }return;
  }
  if(panelPage==2){
    if(panelWaiting || s.scanning)return;
    if(!panelDeviceCount){if(which==2)panelPage=1;return;}
    if(which!=2)deviceIndex=(deviceIndex+delta+panelDeviceCount)%panelDeviceCount;
    else{chosenDevice=panelDevices[deviceIndex];panelPage=3;}return;
  }
  if(panelPage==3){
    if(which!=2){panelPage=2;return;}
    BleCommand cmd;cmd.kind=2;cmd.type=chosenDevice.type;cmd.mode=s.mode;
    snprintf(cmd.mac,sizeof(cmd.mac),"%s",chosenDevice.mac);
    if(submitBle(cmd))panelPage=0;else panelNote("BUSY - RETRY");return;
  }
  if(panelPage==8){
    if(which!=2){startupIndex=(startupIndex+delta+3)%3;return;}
    if(startupIndex==2){panelPage=1;return;}
    lockState();const auto c=startupConfig;unlockState();
    if(saveStartup(startupIndex==0?!c.connect:c.connect,startupIndex==1?!c.heat:c.heat,s.selected,s.addressType))panelNote("STARTUP SAVED");
    else panelNote("CHECK BMS/WEB CONFIG");
    return;
  }
  if(panelPage==6){
    if(which==2){
      lockState();const bool armed=heatArmed;unlockState();
      if(armed){stopHeat();panelNote("HEATER DISABLED");}
      else if(!armHeat(s.selected,s.addressType))panelNote("CHECK WEB / DS18B20 / BMS");
      else panelNote("AUTO ARMED");
    }else if(changeHeatMode(delta))panelNote("MODE SET - OK TO ARM");else panelNote("SAVE FAILED - OFF");return;
  }
  if(panelPage==5 && which!=2){const int pages=(s.data.cells+3)/4;cellPage=(cellPage+delta+(pages?pages:1))%(pages?pages:1);return;}
  if(which==2)panelPage=1;else panelPage=panelPage==4?7:4;
}
static void drawPanel(const Snapshot &s){
  using namespace PanelColor;
  screen.clear();char b[80];const uint32_t now=millis();
  const bool fresh=s.connected && s.data.valid && uint32_t(now-s.data.updated)<10000;
  lockState();const auto h=heatControl;const auto c=heatConfig;const auto n=ntcReading;const bool armed=heatArmed;unlockState();
  const bool ntcOK=BagTemp::fresh(n,now);
  auto line=[&](int row,const char *text,uint16_t color=WHITE){screen.text(row,text,color,row==0?BG:CARD);};
  auto value=[&](float v,bool valid,char *out){tempText(out,12,v,valid);};
  const bool fault=h.reason==Heat::R_TIMEOUT || h.reason==Heat::R_ALARM || h.reason==Heat::R_SENSOR || h.reason==Heat::R_NTC || h.reason==Heat::R_HOT || h.reason==Heat::R_NTC_HOT;
  if(panelPage==0){
    line(0,fresh?"JK BMS - LIVE":(s.connected?"BLE: WAITING DATA":"BMS: DISCONNECTED"),fresh?GREEN:AMBER);
    if(fresh)snprintf(b,sizeof(b),"%.1fV  SOC %.0f%%",s.data.voltage,s.data.soc);else snprintf(b,sizeof(b),"%s",s.status);line(1,b,fresh?WHITE:AMBER);
    char t1[12],t2[12],ext[12];value(s.data.temp[0],fresh,t1);value(s.data.temp[1],fresh,t2);value(n.celsius,ntcOK,ext);
    snprintf(b,sizeof(b),"T1:%s T2:%s C",t1,t2);line(2,b);
    snprintf(b,sizeof(b),"BAG %s C  %s",ext,ntcStatus(n,now));line(3,b,ntcOK?(n.celsius>=c.ntcLimit?RED:CYAN):RED);
    snprintf(b,sizeof(b),"%s AUTO:%s",Heat::modeName(c.mode),armed?"ON":"OFF");line(4,b,armed?GREEN:MUTED);
    snprintf(b,sizeof(b),"RELAY %s  %lus",h.on?"ON":"OFF",(unsigned long)h.remaining);line(5,b,h.on?AMBER:MUTED);
    if(fresh)snprintf(b,sizeof(b),"IBAT %+.3f A",s.data.current);else snprintf(b,sizeof(b),"IBAT -- A");line(6,b);
    const float estimate=heaterEstimate(s,c,now);
    if(isfinite(estimate))snprintf(b,sizeof(b),"IHEAT~ %.3f A",estimate);else snprintf(b,sizeof(b),"IHEAT~ -- SEE WEB");line(7,b,MUTED);
    line(8,Heat::name(h.reason),fault?RED:(h.on?AMBER:MUTED));line(9,"OK: MENU  UP/DN: TEMPS",CYAN);
  }else if(panelPage==1){
    static const char *const items[]={"SCAN BATTERIES","BATTERY LIST","CONNECT SAVED","HEATER AUTO","TEMPERATURES","CELL VOLTAGES","WIFI INFO","DISCONNECT","AUTO START","GAMES","BATTERY STATS","BACK"};
    line(0,"MENU  UP/DOWN + OK",CYAN);
    const int first=(menuIndex/9)*9;
    for(int row=0;row<9 && first+row<12;++row){const int i=first+row;snprintf(b,sizeof(b),"%c%s",i==menuIndex?'>':' ',items[i]);screen.text(row+1,b,i==menuIndex?CYAN:WHITE,i==menuIndex?0x19A7:CARD);}
  }else if(panelPage==13){
    const auto v=usageView();const auto &u=v.state.session;
    line(0,"BATTERY STATISTICS",CYAN);
    if(v.live){snprintf(b,sizeof(b),"%.2f V  %+.2f A",v.input.voltage,v.input.current);line(1,b);snprintf(b,sizeof(b),"POWER %+.1f W",v.input.voltage*v.input.current);line(2,b);}
    else {line(1,"BMS DATA UNAVAILABLE",AMBER);line(2,"NO ESTIMATED ENERGY",MUTED);}
    snprintf(b,sizeof(b),"%s #%lu",Usage::kindName(v.state.active?u.kind:0),(unsigned long)u.id);line(3,b);
    uint64_t epoch=u.startEpoch;if(!epoch&&u.boot==v.clock.boot&&u.id)epoch=v.clock.epoch(u.startMono);
    char stamp[24];usageDate(epoch,stamp,sizeof(stamp),v.clock.tzMinutes);snprintf(b,sizeof(b),"START %s",stamp);line(4,b,epoch?WHITE:AMBER);
    snprintf(b,sizeof(b),"%.3f Ah / %.2f Wh",u.ah,u.wh);line(5,b);
    snprintf(b,sizeof(b),"ACTIVE %lus",(unsigned long)(u.activeMs/1000));line(6,b);
    line(7,!v.task?"LOGGER TASK FAILED":!v.mounted?"INIT STORAGE IN WEB":v.error?"STORAGE ERROR":v.full?"LOG FULL - EXPORT CSV":u.low?"LOW VOLTAGE REPORT":"AUTO END: 10 MIN IDLE",(!v.task||!v.mounted||v.error||v.full)?RED:GREEN);
    line(8,"192.168.4.1/usage",CYAN);line(9,"OK: MENU / CSV IN WEB",MUTED);
  }else if(panelPage==10){
    line(0,"GAMES",CYAN);const char *items[]={"TETRIS","FORMULA 1","RECORDS / TOP 5","BACK"};
    for(int i=0;i<4;++i){snprintf(b,sizeof(b),"%c%s",gamesIndex==i?'>':' ',items[i]);line(i+2,b,gamesIndex==i?CYAN:WHITE);}
    line(8,"UP/DOWN: SELECT",MUTED);line(9,"OK: OPEN  HOLD: BACK",MUTED);
  }else if(panelPage==12){
    line(0,recordsGame==0?"TETRIS TOP 5":"FORMULA 1 TOP 5",CYAN);
    line(1,"RANK SCORE LEVEL RUN",MUTED);
    for(int i=0;i<5;++i){const auto &e=gameRecords.top[recordsGame][i];
      if(e.score)snprintf(b,sizeof(b),"%d %lu L%02lu #%lu",i+1,(unsigned long)e.score,(unsigned long)e.level,(unsigned long)e.run);
      else snprintf(b,sizeof(b),"%d ---",i+1);line(i+2,b,i==0?AMBER:WHITE);
    }
    line(7,recordsError?"SAVE ERROR / RAM ONLY":"RECORDS SAVED IN FLASH",recordsError?RED:GREEN);
    line(8,"UP/DOWN: SWITCH GAME",MUTED);line(9,"OK: GAMES",MUTED);
  }else if(panelPage==2){
    line(0,"BATTERY SEARCH",CYAN);
    if(panelWaiting || s.scanning){line(2,"SCANNING BLE...",AMBER);line(3,"WAIT ABOUT 8 SEC");line(5,"HEATER DISABLED",MUTED);}
    else if(!panelDeviceCount){line(2,"NO DEVICES",AMBER);line(3,"CLOSE PHONE JK APP");line(4,"WAKE BMS / RETRY");line(8,"OK: MENU");}
    else{const auto &d=panelDevices[deviceIndex];snprintf(b,sizeof(b),"BATTERY %d / %d",deviceIndex+1,panelDeviceCount);line(1,b);
      line(3,d.name[0]?d.name:"UNNAMED");line(4,d.mac,CYAN);snprintf(b,sizeof(b),"SIGNAL %d dBm",d.rssi);line(5,b);
      line(6,d.likely?"JK CANDIDATE":"CHECK THIS DEVICE",d.likely?GREEN:AMBER);line(8,"UP/DOWN   OK: SELECT");}
    line(9,"HOLD OK: HOME",MUTED);
  }else if(panelPage==3){line(0,"CONNECT THIS BMS?",CYAN);line(2,chosenDevice.name);line(3,chosenDevice.mac,CYAN);line(5,"OK: CONNECT",GREEN);line(6,"UP/DOWN: CANCEL",MUTED);line(9,"HOLD OK: HOME",MUTED);}
  else if(panelPage==4){
    line(0,"TEMPERATURES (C)",CYAN);
    for(int i=0;i<5;++i){char t[12];tempText(t,sizeof(t),s.data.temp[i],fresh,c.sensors&(1<<i));snprintf(b,sizeof(b),"T%d: %s %s",i+1,t,(c.sensors&(1<<i))?"REQUIRED":"");line(i+1,b,fresh && isfinite(s.data.temp[i])?WHITE:MUTED);}
    char ext[12];value(n.celsius,ntcOK,ext);snprintf(b,sizeof(b),"BAG DS18B20: %s C",ext);line(6,b,ntcOK?CYAN:RED);
    line(7,ntcStatus(n,now),ntcOK?GREEN:RED);snprintf(b,sizeof(b),"DS18B20 LIMIT %.1f C",c.ntcLimit);line(8,b,AMBER);line(9,"OK: MENU / HOLD: HOME",MUTED);
  }else if(panelPage==5){
    const int count=s.data.cells;snprintf(b,sizeof(b),"CELLS %d-%d",cellPage*4+1,(cellPage*4+4<count?cellPage*4+4:count));line(0,b,CYAN);
    if(!fresh)line(2,"NO FRESH DATA",AMBER);else for(int row=0;row<4;++row){const int index=cellPage*4+row;if(index>=count)break;
      snprintf(b,sizeof(b),"CELL %02d  %.3f V",index+1,s.data.cellV[index]);line(row+2,b,GREEN);}
    line(8,"UP/DOWN: NEXT PAGE");line(9,"OK: MENU / HOLD: HOME",MUTED);
  }else if(panelPage==6){
    snprintf(b,sizeof(b),"HEATER %s",Heat::modeName(c.mode));line(0,b,CYAN);
    snprintf(b,sizeof(b),"AUTO %s  RELAY %s",armed?"ON":"OFF",h.on?"ON":"OFF");line(1,b,h.on?AMBER:(armed?GREEN:MUTED));
    line(2,Heat::name(h.reason),fault?RED:MUTED);
    snprintf(b,sizeof(b),"BMS ON %.1f OFF %.1f C",c.on,c.off);line(3,b);
    snprintf(b,sizeof(b),"BAG MAX %.1f D %.1f C",c.ntcLimit,c.ntcDelta);line(4,b);
    const unsigned long elapsed=h.episode?uint32_t(now-h.started)/60000:0;
    snprintf(b,sizeof(b),"CYCLE %lu/%u min",elapsed,unsigned(c.maxMinutes));line(5,b);
    snprintf(b,sizeof(b),"PHASE LEFT %lus",(unsigned long)h.remaining);line(6,b);
    line(7,"UP/DOWN: POWER MODE");line(8,armed?"OK: STOP HEATING":"OK: ARM AUTO",armed?AMBER:GREEN);line(9,"HOLD OK: HOME",MUTED);
  }else if(panelPage==8){
    lockState();const auto boot=startupConfig;const bool pending=autoHeatPending;unlockState();
    line(0,"AUTO START",CYAN);
    snprintf(b,sizeof(b),"%cAUTO BMS: %s",startupIndex==0?'>':' ',boot.connect?"ON":"OFF");line(2,b,startupIndex==0?CYAN:WHITE);
    snprintf(b,sizeof(b),"%cAUTO HEAT: %s",startupIndex==1?'>':' ',boot.heat?"ON":"OFF");line(3,b,startupIndex==1?CYAN:WHITE);
    line(4,startupIndex==2?">BACK":" BACK",startupIndex==2?CYAN:WHITE);
    line(5,boot.heat?boot.mac:"HEATER START MANUAL",MUTED);
    line(6,pending?"WAIT BMS / DS18B20":(armed?"HEATER AUTO ARMED":"HEATER STOPPED"),armed?GREEN:AMBER);
    line(8,"OK: TOGGLE + SAVE");line(9,"HOLD OK: HOME",MUTED);
  }else{line(0,"WI-FI ACCESS POINT",CYAN);line(2,"JK_BATTERY_BLE");line(3,"PASS: JkBattery2026");line(5,"http://192.168.4.1",CYAN);line(7,"NO INTERNET NEEDED",MUTED);line(9,"OK: MENU / HOLD: HOME",MUTED);}
  if(panelMessage[0] && uint32_t(now-panelMessageAt)<2500)screen.text(9,panelMessage,AMBER,BG);
  screen.show();
}
static void panelLoop(){
  const uint32_t now=millis();int event[3];
  event[0]=panelButtons[0].update(digitalRead(BUTTON_UP)==LOW,now);
  event[1]=panelButtons[1].update(digitalRead(BUTTON_DOWN)==LOW,now,panelPage==9?350:900);
  event[2]=panelButtons[2].update(digitalRead(BUTTON_OK)==LOW,now);
  static uint32_t drawAt=0;const bool key=event[0] || event[1] || event[2];
  if(!key && uint32_t(now-drawAt)<((panelPage==9 || panelPage==11)?40:400))return;
  Snapshot s;lockState();s=shared;unlockState();
  if(panelWaiting && !s.scanning && uint32_t(now-panelScanAt)>1000){
    // Wait for actual worker completion, not just command queue admission.
    if(!strcmp(s.status,"scan_done") || !strcmp(s.status,"scan_failed") || uint32_t(now-panelScanAt)>15000){panelWaiting=false;panelSelect(s);}
  }
  for(int i=0;i<3;++i)if(event[i])panelKey(i,event[i],s);
  drawAt=now;
  if(panelPage==9 || panelPage==11){
    if(panelPage==9){tetris.tick(now);if(tetris.over)finishGame(0);}
    else {formula.tick(now);if(formula.over)finishGame(1);}
    char status[40];
    lockState();const auto h=heatControl;unlockState();
    const bool live=s.connected && s.data.valid && uint32_t(now-s.data.updated)<10000;
    snprintf(status,sizeof(status),"BMS:%s HEAT:%s %s",live?"OK":"--",h.on?"ON":"OFF",Heat::name(h.reason));
    if(recordsError)snprintf(status,sizeof(status),"BMS:%s HEAT:%s SAVE ERR",live?"OK":"--",h.on?"ON":"OFF");
    if(panelPage==9)screen.drawGame(tetris,status,gameRecords.top[0][0].score);
    else screen.drawFormula(formula,status,gameRecords.top[1][0].score);
  }else drawPanel(s);
}
