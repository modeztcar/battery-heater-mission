#pragma once
#include <stdint.h>
#include <string.h>
namespace Tetris {
class Game {
 uint32_t rng=1,lastFall=0;uint8_t bag[7]={},bagAt=7;
 uint32_t random(){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
 uint8_t take(){if(bagAt==7){for(int i=0;i<7;++i)bag[i]=i;for(int i=6;i>0;--i){int j=random()%(i+1);uint8_t t=bag[i];bag[i]=bag[j];bag[j]=t;}bagAt=0;}return bag[bagAt++];}
 public:
 uint8_t board[20][10]={};int x=3,y=0;uint8_t piece=0,next=0,rotation=0;bool over=false;
 uint32_t score=0,lines=0;
 static bool block(uint8_t p,uint8_t rot,int xx,int yy){
   if(p>=7 || xx<0 || yy<0 || xx>=4 || yy>=4)return false;
   static const uint16_t masks[]={0x0F00,0x6600,0x4E00,0x8E00,0x2E00,0x6C00,0xC600};
   const int n=p==0?4:3;if(p==1)rot=0;
   if(p!=1 && (xx>=n || yy>=n))return false;
   for(int i=0;i<(rot&3);++i){int t=xx;xx=yy;yy=n-1-t;}
   return (masks[p] & (uint16_t(0x8000)>>(yy*4+xx)))!=0;
 }
 bool fits(int nx,int ny,uint8_t nr)const{
   for(int yy=0;yy<4;++yy)for(int xx=0;xx<4;++xx)if(block(piece,nr,xx,yy)){
     int bx=nx+xx,by=ny+yy;if(bx<0 || bx>=10 || by<0 || by>=20 || board[by][bx])return false;
   }return true;
 }
 void spawn(uint32_t now){piece=next;next=take();rotation=0;x=3;y=0;lastFall=now;over=!fits(x,y,rotation);}
 void reset(uint32_t seed,uint32_t now){memset(board,0,sizeof(board));rng=seed?seed:1;bagAt=7;score=lines=0;over=false;next=take();spawn(now);}
 void move(int dx){if(!over && fits(x+dx,y,rotation))x+=dx;}
 void rotate(){if(over)return;const uint8_t r=(rotation+1)&3;const int kicks[]={0,-1,1,-2,2};for(int dx:kicks)if(fits(x+dx,y,r)){x+=dx;rotation=r;return;}}
 int clearLines(){int count=0;for(int row=19;row>=0;--row){bool full=true;for(int c=0;c<10;++c)if(!board[row][c])full=false;if(!full)continue;
   for(int r=row;r>0;--r){memcpy(board[r],board[r-1],10);}
   memset(board[0],0,10);++count;++row;
 }return count;}
 void fall(uint32_t now){if(over)return;if(fits(x,y+1,rotation)){++y;return;}
   for(int yy=0;yy<4;++yy)for(int xx=0;xx<4;++xx)if(block(piece,rotation,xx,yy))board[y+yy][x+xx]=piece+1;
   const int cleared=clearLines();static const uint16_t reward[]={0,100,300,500,800};score+=reward[cleared]*level();lines+=cleared;spawn(now);
 }
 // Speed follows score, including hard-drop points. Level is capped at 11.
 uint32_t level()const{return score/1000>=10?11:1+score/1000;}
 uint32_t interval()const{return 700-(level()-1)*60;}
 void hardDrop(uint32_t now){if(over)return;while(fits(x,y+1,rotation)){++y;score+=2;}fall(now);}
 void tick(uint32_t now){if(!over && uint32_t(now-lastFall)>=interval()){lastFall=now;fall(now);}}
 uint8_t cell(int row,int col)const{if(row<0 || row>=20 || col<0 || col>=10)return 0;if(!over && block(piece,rotation,col-x,row-y))return piece+1;return board[row][col];}
};
}
