#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
namespace Arcade {
// Separate top-five tables. Equal scores retain the earlier result first.
struct Entry{uint32_t score=0,level=0,detail=0,run=0;};
struct Records {
 uint32_t magic=0x4A4B4733,version=1,sequence=0;
 Entry top[2][5];uint32_t checksum=0;
 uint32_t hash()const{const auto *p=reinterpret_cast<const uint8_t*>(this);uint32_t h=2166136261U;for(size_t i=0;i<offsetof(Records,checksum);++i){h^=p[i];h*=16777619U;}return h;}
 void seal(){checksum=hash();}
 bool valid()const{
   if(magic!=0x4A4B4733 || version!=1 || checksum!=hash())return false;
   for(const auto &table:top)for(int i=0;i<5;++i){const auto &e=table[i];if(e.score && (!e.run || e.level<1 || e.level>11))return false;if(i && table[i-1].score<e.score)return false;}
   return true;
 }
 bool add(unsigned game,uint32_t score,uint32_t level,uint32_t detail){
   if(game>1 || !score)return false;
   int at=0;while(at<5 && top[game][at].score>=score)++at;if(at==5)return false;
   for(int i=4;i>at;--i)top[game][i]=top[game][i-1];
   if(++sequence==0)sequence=1;
   top[game][at]={score,level,detail,sequence};seal();return true;
 }
};
static_assert(sizeof(Records)==176,"Persistent record layout changed");
}
