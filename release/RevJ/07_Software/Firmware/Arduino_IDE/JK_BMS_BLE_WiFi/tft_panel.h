#pragma once
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include "hardware_config.h"
#include "tetris_game.h"
#include "formula_game.h"
// One 15 KB strip, rather than a 154 KB framebuffer. No PSRAM needed.
namespace PanelColor {
static constexpr uint16_t BG=0x0862, CARD=0x10C4, WHITE=0xFFFF, MUTED=0x9D55;
static constexpr uint16_t GREEN=0x47EC, CYAN=0x3E7F, AMBER=0xFDC0, RED=0xF986;
}
class TFTPanel {
 struct Row {char text[40]={};uint16_t fg=PanelColor::WHITE,bg=PanelColor::CARD;};
 SPIClass spi{FSPI};
 Adafruit_ST7789 lcd{&spi,TFT_CS,TFT_DC,TFT_RST};
 GFXcanvas16 strip{240,32};
 Row next[10],shown[10];bool invalid=true;
 uint8_t gameCells[20][10]={};bool gameVisible=false;int gameKind=0;uint32_t gameBest=0xffffffff,gameLevel=0xffffffff;uint32_t gameScore=0xffffffff,gameLines=0xffffffff;int gameNext=-1;bool gameOver=false;char gameStatus[40]={};
 public:
 static constexpr int rows=10;
 bool present=false; // software initialized, NOT a physical display detection
 bool begin(){
   if(!strip.getBuffer())return false;
   spi.begin(TFT_SCK,-1,TFT_MOSI,TFT_CS);
   lcd.init(240,320,SPI_MODE0);lcd.setSPISpeed(TFT_SPI_HZ);
   lcd.setRotation(TFT_ROTATION);lcd.invertDisplay(TFT_INVERT);
   lcd.fillScreen(PanelColor::BG);strip.setTextWrap(false);
   present=true;invalid=true;return true;
 }
 void leaveGame(){if(gameVisible){gameVisible=false;invalid=true;}}
 void clear(){leaveGame();for(auto &r:next){r=Row();}}
 void text(int row,const char *p,uint16_t fg=PanelColor::WHITE,uint16_t bg=PanelColor::CARD){
   if(row<0 || row>=rows)return;
   Row &r=next[row];r.fg=fg;r.bg=bg;size_t n=0;
   // Built-in GFX font is ASCII. Show device MAC even for non-ASCII names.
   while(*p && n<sizeof(r.text)-1){const unsigned char c=*p++;if(c>=32 && c<127)r.text[n++]=c;}
   r.text[n]=0;
 }
 void drawGame(const Tetris::Game &g,const char *status,uint32_t best){
   if(!present)return;
   const uint16_t colors[]={PanelColor::BG,0x07FF,0xFFE0,0xA81F,0x041F,0xFC00,0x07E0,0xF800};
   if(!gameVisible || gameKind!=1){
     lcd.fillScreen(PanelColor::BG);lcd.setTextWrap(false);lcd.setTextSize(2);lcd.setTextColor(PanelColor::CYAN);
     lcd.setCursor(8,8);lcd.print("TETRIS");lcd.drawRect(7,39,122,242,PanelColor::MUTED);
     memset(gameCells,255,sizeof(gameCells));gameScore=gameLines=0xffffffff;gameNext=-1;gameStatus[0]=0;gameOver=!g.over;gameVisible=true;gameKind=1;gameBest=gameLevel=0xffffffff;
     lcd.setTextSize(1);lcd.setTextColor(PanelColor::MUTED);
     lcd.setCursor(140,208);lcd.print("UP: LEFT");lcd.setCursor(140,220);lcd.print("DOWN: RIGHT");
     lcd.setCursor(140,232);lcd.print("OK: ROTATE");lcd.setCursor(140,244);lcd.print("HOLD DN: DROP");
     lcd.setCursor(140,268);lcd.print("HOLD OK: EXIT");
   }
   for(int row=0;row<20;++row)for(int col=0;col<10;++col){const uint8_t v=g.cell(row,col);if(v!=gameCells[row][col]){
     lcd.fillRect(8+col*12,40+row*12,12,12,PanelColor::BG);
     if(v)lcd.fillRect(8+col*12,40+row*12,11,11,colors[v]);
     gameCells[row][col]=v;
   }}
   if(gameScore!=g.score || gameLines!=g.lines){
     lcd.fillRect(138,40,102,66,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::WHITE);
     lcd.setCursor(140,42);lcd.print("SCORE");lcd.setCursor(140,56);lcd.print(g.score);
     lcd.setCursor(140,76);lcd.print("LINES");lcd.setCursor(140,90);lcd.print(g.lines);gameScore=g.score;gameLines=g.lines;
   }
   if(gameNext!=g.next){lcd.fillRect(138,112,96,60,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::WHITE);lcd.setCursor(140,112);lcd.print("NEXT");
     for(int yy=0;yy<4;++yy)for(int xx=0;xx<4;++xx)if(Tetris::Game::block(g.next,0,xx,yy))lcd.fillRect(140+xx*10,126+yy*10,9,9,colors[g.next+1]);
     gameNext=g.next;}
   if(gameBest!=best || gameLevel!=g.level()){
     lcd.fillRect(138,172,102,30,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::GREEN);
     lcd.setCursor(140,174);lcd.print("LEVEL ");lcd.print(g.level());lcd.setCursor(140,188);lcd.print("BEST ");lcd.print(best);
     gameBest=best;gameLevel=g.level();
   }
   if(gameOver!=g.over){lcd.fillRect(130,8,110,24,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::RED);if(g.over){lcd.setCursor(138,8);lcd.print("GAME OVER");lcd.setCursor(138,22);lcd.print("OK: RESTART");}gameOver=g.over;}
   if(strcmp(gameStatus,status)){
     lcd.fillRect(0,286,240,34,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::AMBER);lcd.setCursor(4,294);lcd.print(status);
     snprintf(gameStatus,sizeof(gameStatus),"%s",status);
   }
 }
 void drawFormula(const Formula::Game &g,const char *status,uint32_t best){
   if(!present)return;
   if(!gameVisible || gameKind!=2){
     lcd.fillScreen(PanelColor::BG);lcd.setTextWrap(false);lcd.setTextSize(2);lcd.setTextColor(PanelColor::CYAN);
     lcd.setCursor(8,8);lcd.print("FORMULA 1");
     memset(gameCells,255,sizeof(gameCells));gameScore=gameLines=gameBest=gameLevel=0xffffffff;
     gameOver=!g.over;gameStatus[0]=0;gameVisible=true;gameKind=2;
     lcd.setTextSize(1);lcd.setTextColor(PanelColor::MUTED);
     lcd.setCursor(140,208);lcd.print("UP: LEFT");lcd.setCursor(140,220);lcd.print("DOWN: RIGHT");
     lcd.setCursor(140,232);lcd.print("OK: SHOOT");lcd.setCursor(140,268);lcd.print("HOLD OK: EXIT");
   }
   const uint16_t color[]={0x18E3,PanelColor::GREEN,PanelColor::RED,PanelColor::AMBER,0xffff,0xf800,0xfd20};
   for(int row=0;row<20;++row)for(int col=0;col<10;++col){uint8_t v=g.cell(row,col);if(v==gameCells[row][col])continue;
     int x=8+col*12,y=40+row*12;lcd.fillRect(x,y,12,12,color[0]);
     if(v==3)lcd.fillRect(x+5,y+2,3,8,color[v]);
     else if(v==4 || v==5)lcd.fillRect(x,y,12,12,color[v]);
     else if(v){lcd.fillRect(x+1,y,10,12,color[v]);lcd.fillRect(x+(col%3==1?0:9),y+2,3,7,0x0000);}
     gameCells[row][col]=v;
   }
   if(gameScore!=g.score || gameLines!=g.hits || gameBest!=best || gameLevel!=g.level()){
     lcd.fillRect(138,40,102,160,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::WHITE);
     lcd.setCursor(140,42);lcd.print("SCORE");lcd.setCursor(140,56);lcd.print(g.score);
     lcd.setCursor(140,78);lcd.print("BEST");lcd.setCursor(140,92);lcd.print(best);
     lcd.setCursor(140,114);lcd.print("LEVEL ");lcd.print(g.level());
     lcd.setCursor(140,138);lcd.print("HITS ");lcd.print(g.hits);
     lcd.setCursor(140,162);lcd.print("PASS ");lcd.print(g.passed);
     gameScore=g.score;gameLines=g.hits;gameBest=best;gameLevel=g.level();
   }
   if(gameOver!=g.over){lcd.fillRect(0,29,240,9,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::RED);
     if(g.over){lcd.setCursor(8,29);lcd.print("GAME OVER - OK: RESTART");}gameOver=g.over;}
   if(strcmp(gameStatus,status)){lcd.fillRect(0,286,240,34,PanelColor::BG);lcd.setTextSize(1);lcd.setTextColor(PanelColor::AMBER);lcd.setCursor(4,294);lcd.print(status);snprintf(gameStatus,sizeof(gameStatus),"%s",status);}
 }
 bool show(){
   if(!present)return false;
   for(int row=0;row<rows;++row){
     const Row &r=next[row];
     if(!invalid && r.fg==shown[row].fg && r.bg==shown[row].bg && !strcmp(r.text,shown[row].text))continue;
     strip.fillScreen(r.bg);strip.drawFastHLine(0,31,240,PanelColor::BG);
     const bool selected=r.text[0]=='>';
     if(selected)strip.fillRect(0,0,4,31,PanelColor::CYAN);
     const char *p=selected?r.text+1:r.text;
     const uint8_t size=strlen(p)<=19?2:1;
     strip.setTextSize(size);strip.setTextColor(r.fg,r.bg);
     strip.setCursor(6,size==2?8:12);strip.print(p);
     lcd.drawRGBBitmap(0,row*32,strip.getBuffer(),240,32);
     shown[row]=r;
   }
   invalid=false;return true;
 }
};
