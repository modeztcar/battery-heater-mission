#pragma once
#include <stdint.h>
// Arcade racing/shooting game: 3 lanes, bounded storage, no delays or allocation.
namespace Formula {
class Game {
 uint32_t rng=1,lastRoad=0,lastBullet=0,lastShot=0;
 uint8_t spawnSteps=0;
 uint32_t random(){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
 public:
 struct Enemy{int8_t lane=0,y=-3;bool active=false;};
 struct Bullet{int8_t lane=0,y=0;bool active=false;};
 Enemy enemies[5];Bullet bullets[4];
 uint8_t lane=1,road=0;bool over=false;uint32_t score=0,hits=0,passed=0;
 uint32_t level()const{return score/500>=10?11:1+score/500;}
 uint32_t interval()const{return 220-(level()-1)*15;}
 void reset(uint32_t seed,uint32_t now){rng=seed?seed:1;lastRoad=lastBullet=now;lastShot=now-200;spawnSteps=0;lane=1;road=0;over=false;score=hits=passed=0;for(auto &e:enemies)e=Enemy();for(auto &b:bullets)b=Bullet();}
 void move(int dx){if(over)return;int n=int(lane)+dx;if(n>=0 && n<3)lane=n;collisions();}
 void shoot(uint32_t now){if(over || uint32_t(now-lastShot)<200)return;for(auto &b:bullets)if(!b.active){b.active=true;b.lane=lane;b.y=16;lastShot=now;collisions();return;}}
 void collisions(){
   if(over)return;
   for(auto &b:bullets)if(b.active)for(auto &e:enemies)if(e.active && b.lane==e.lane && b.y>=e.y && b.y<e.y+3){e.active=false;b.active=false;score+=25;++hits;break;}
   for(const auto &e:enemies)if(e.active && e.lane==lane && e.y+3>17 && e.y<20){over=true;return;}
 }
 void tick(uint32_t now){
   if(over)return;
   if(uint32_t(now-lastBullet)>=40){lastBullet=now;for(auto &b:bullets)if(b.active){--b.y;if(b.y<0)b.active=false;}collisions();}
   if(over)return;
   if(uint32_t(now-lastRoad)>=interval()){
     lastRoad=now;road=(road+1)%4;
     for(auto &e:enemies)if(e.active){++e.y;if(e.y>=20){e.active=false;score+=10;++passed;}}
     collisions();if(over)return;
     // One opponent per wave; at least two lanes remain open.
     if(spawnSteps==0){for(auto &e:enemies)if(!e.active){e.active=true;e.lane=random()%3;e.y=-3;break;}spawnSteps=5;}
     --spawnSteps;
   }
 }
 uint8_t cell(int row,int col)const{
   if(row<0 || row>=20 || col<0 || col>=10)return 0;
   if(col==0 || col==9)return ((row+road)%4<2)?4:5;
   for(const auto &b:bullets)if(b.active && row==b.y && col==1+b.lane*3)return 3;
   if(row>=17 && col>=1+lane*3 && col<=2+lane*3)return over?6:1;
   for(const auto &e:enemies)if(e.active && row>=e.y && row<e.y+3 && col>=1+e.lane*3 && col<=2+e.lane*3)return 2;
   return 0;
 }
};
}
