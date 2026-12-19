"""Chronos: independently composed editable clocks, designed for the 480×128 canvas.
No hardware sensors or external media are required for standalone designs.
"""
import copy
from atelier_presets import Canvas
CATALOG=[]; CLOCKS=set(); CLOCK_OVERLAYS=set(); CLOCK_CATEGORIES={}; DESIGNS={}
S='georgia.ttf'; I='georgiai.ttf'; U='segoeuil.ttf'; B='bahnschrift.ttf'; H='arialbd.ttf'; T='consola.ttf'; Q='consolab.ttf'; L='LCD Seven Segment'; M='LCD Dot Matrix'; F='Split Flap'; N='Nixie Tube'

class ClockCanvas(Canvas):
    def __init__(self,name,style,bg,ink,accent,muted,ft=U,media=False):
        self.name=name;self.bg=bg;self.ink=ink;self.accent=accent;self.muted=muted;self.ft=ft;self.layers=[];self.center=media
        CATALOG.append((name,'clock',bg,ink,accent,ft));CLOCKS.add(name);CLOCK_CATEGORIES[name]=style;DESIGNS[name]=self
        if media:CLOCK_OVERLAYS.add(name)
        else:self.panel(0,0,480,128,bg,opacity=86)
    def clock(self,fmt,x,y,w,h,sz=48,ft=None,col=None,align='Center',zone='Local',**kw):
        return self.add('Clock text',x,y,w,h,name='Time · '+fmt,clock_format=fmt,clock_zone=zone,font=ft or self.ft,size=sz,color=col or self.ink,track=kw.pop('track',self.muted),align=align,**kw)
    def dial(self,x,y,w,h,face='Index',zone='Local',**kw):
        return self.add('Clock dial',x,y,w,h,name='Analog time · '+zone,clock_zone=zone,clock_face=face,font=self.ft,color=kw.pop('color',self.ink),end_color=kw.pop('end_color',self.accent),track=self.muted,hot=kw.pop('hot',self.accent),thickness=kw.pop('thickness',2),**kw)
    def progress(self,period,x,y,w,h,kind='Bar',**kw):
        return self.add('Time progress',x,y,w,h,name=period+' elapsed',clock_period=period,clock_progress=kind,color=kw.pop('color',self.accent),track=self.muted,thickness=kw.pop('thickness',3),segments=kw.pop('segments',60),radius=2,**kw)
    def calendar(self,x,y,w,h,**kw):
        return self.add('Calendar',x,y,w,h,name='Live monthly calendar',color=self.ink,end_color=self.accent,fill=self.bg,font=self.ft,size=16,**kw)
    def binary(self,x,y,w,h,**kw):
        return self.add('Binary clock',x,y,w,h,name='Binary time',color=self.ink,track=self.muted,end_color=self.accent,**kw)
def D(*a):return ClockCanvas(*a)
def O(*a):return ClockCanvas(*a,media=True)

# Electronics, vintage instruments, and roadside signage.
d=D('Chronos / Quartz Field','Retro electronics','#aab79b','#172d21','#3c5641','#859176',T)
d.panel(6,6,468,116,'#b9c4a7',96,5,'#50624b').clock('%a  %d.%m',15,10,245,19,16,T,align='Left',clock_caps=True).text('24 H',397,10,62,18,13,align='Right').line(15,33,450,1).clock('%H:%M',13,36,322,72,70,L).clock('%S',342,63,114,46,43,L).progress('Minute',17,112,444,5,'Ticks',segments=60)
d=D('Chronos / VFD Radio','Retro electronics','#081716','#a5fff0','#48dec0','#1c433a',T)
d.clock('%H:%M:%S',10,8,460,75,72,L,glow=3).line(9,88,462,1).clock('%A  %d %B',12,94,310,24,18,T,align='Left',clock_caps=True).progress('Minute',333,99,135,13,'Dots',segments=15)
d=D('Chronos / Amber Console','Retro electronics','#1c1309','#ffbf69','#fa9e33','#4c3118',Q)
d.clock('%H',11,12,145,103,98,L).clock('%M',173,12,145,103,98,L).panel(157,22,6,82,'#a25824',r=2).clock('%S',340,21,128,43,42,M).clock('%a',340,69,128,28,24,clock_caps=True).progress('Minute',340,103,128,12,'Ticks',segments=24)
d=D('Chronos / Dot Terminal','Retro electronics','#10151d','#a3e5fe','#55b6dc','#263a48',T)
d.clock('%H:%M',10,5,460,81,74,M).clock('%Y-%m-%d',12,92,210,25,17,Q,align='Left').clock('SEC %S',260,92,208,25,17,Q,align='Right').progress('Minute',12,120,456,4,'Ticks')
d=D('Chronos / Tube Laboratory','Retro electronics','#170f0a','#ffbb6b','#df8543','#654029',S)
d.clock('%H:%M:%S',8,3,464,105,101,N,fill='#251810').clock('%A • %d %B',8,111,464,15,12,S,clock_caps=True,spacing=1)
d=D('Chronos / Split-Flap Transit','Retro electronics','#17191b','#f6f1dc','#e2b862','#4b4c49',B)
d.clock('%H:%M',9,5,310,116,110,F,fill='#272829').panel(330,8,142,112,'#242729',r=4).clock('%a',338,13,126,25,21,clock_caps=True).clock('%d',339,40,124,55,52,H).clock('%b  %Y',337,98,128,18,14,clock_caps=True)
d=D('Chronos / Pocket LCD','Retro electronics','#1e2525','#263c2d','#5f7059','#9ca78d',T)
d.panel(12,8,456,112,'#c0cca9',r=8,border='#667565').clock('%I:%M',20,42,299,67,61,L,track='#9ba989').clock('%p',22,15,48,23,17,Q,align='Left').clock('%a %m/%d',90,15,222,23,17,T,align='Right',clock_caps=True).line(326,16,1,88,'#667565',points='0,0;0,100').dial(337,18,88,88,'Minimal',hot='#517052',end_color='#273c2d').clock('%S',430,73,33,22,17,L,track='#9ba989')
d=D('Chronos / Nightstand','Retro electronics','#080810','#fe4f43','#ff7b64','#28171d',B)
d.clock('%I:%M',31,4,418,104,106,L,clock_ghost=False).clock('%p',356,106,74,18,14,B,align='Right').progress('Minute',50,109,281,10,'Dots',segments=15)
d=D('Chronos / LED Marquee','Retro electronics','#0a1317','#fadb73','#e8bd58','#303426',Q)
d.panel(6,7,468,114,'#141b1d',r=4,border='#4a4936').clock('%H:%M:%S',12,15,456,94,88,M).progress('Minute',12,113,456,5,'Ticks',segments=30)

# Precision watchmaking and industrial dials.
d=D('Chronos / Rail Terminal','Analog watchmaking','#e9e4d7','#232726','#b34032','#b5b3a6',H)
d.dial(10,4,120,120,'Index',end_color='#232726',hot='#b34032').clock('%H:%M',147,8,320,67,66,H,align='Left').line(148,78,320,2,'#b34032').clock('%A  %d %B',148,83,318,36,20,B,align='Left')
d=D('Chronos / Observatory','Analog watchmaking','#101a29','#d8e6ee','#80bcd5','#395166',S)
d.dial(14,4,120,120,'Roman',hot='#e8aa77').dial(352,4,108,108,'Index',zone='UTC',clock_seconds=False).clock('%H:%M',147,31,186,60,47,S).text('LOCAL',150,11,180,17,12,align='Center',spacing=3).text('UTC',357,111,100,16,11,align='Center').clock('%d %b %Y',147,98,186,21,15,T)
d=D('Chronos / Maritime','Analog watchmaking','#172a32','#f4e7c9','#d6ae72','#4d6063',S)
d.panel(4,4,472,120,'#1b3139',r=10,border='#ad9971').dial(180,4,120,120,'Arabic',hot='#edaf70').clock('%A',12,20,157,28,23,I,align='Center').clock('%d %B',12,63,157,32,25,S).text('UNIVERSAL TIME',310,17,157,18,12,'#d6ae72',align='Center').clock('%H:%M',310,40,157,54,42,S,zone='UTC').clock('%Z',310,97,157,19,13,T,zone='UTC')
d=D('Chronos / Gilt Regulator','Analog watchmaking','#1c1814','#f5deb6','#d1af70','#51452e',S)
d.dial(15,4,120,120,'Roman',thickness=3,hot='#f6e3c3').clock('%I',153,4,117,66,62,S).clock('%M',270,4,129,66,62,S).text(':',256,17,20,42,27).clock('%p',406,22,55,37,19,S).line(151,75,310,1,'#c6aa76').clock('%A, %d %B',151,80,310,39,25,I)
d=D('Chronos / Pilot Horizon','Analog watchmaking','#11171e','#e6f0ef','#b0e8c7','#36464e',B)
d.dial(6,3,122,122,'Arabic',thickness=3,hot='#ff986f').text('LOCAL TIME',140,10,327,18,13,spacing=2).clock('%H:%M',140,28,327,68,67,B,align='Left').progress('Minute',141,102,326,16,'Ticks',segments=50)
d=D('Chronos / Orbit Rings','Analog watchmaking','#11141e','#e7edf9','#9fbbea','#343e53',U)
d.dial(178,0,128,128,'Orbit',thickness=5,hot='#e6a7cc').clock('%A',8,12,156,36,26,U,align='Right').clock('%d %b',8,53,156,45,30,U,align='Right').text('SECOND',316,13,156,20,13,spacing=2).clock('%S',316,34,156,67,58,U,align='Left').progress('Minute',316,108,155,8,'Dots',segments=12)
d=D('Chronos / Dual Meridian','Analog watchmaking','#182522','#e5eed9','#f2c77b','#4a6152',B)
d.dial(8,6,116,116,'Arabic').clock('%H:%M',130,8,106,48,31,B).text('LOCAL',130,63,106,18,12,align='Center').line(241,12,1,105,points='0,0;0,100').clock('%H:%M',246,8,106,48,31,B,zone='Asia/Tokyo').text('TOKYO',246,63,106,18,12,align='Center').dial(356,6,116,116,'Arabic',zone='Asia/Tokyo')

# Editorial, modern, Japanese and design-object inspired.
d=D('Chronos / Monolith','Minimal & editorial','#050506','#f7f8f4','#dddcd8','#303135',U)
d.clock('%H:%M',5,0,470,128,132,U,spacing=1)
d=D('Chronos / Swiss Folio','Minimal & editorial','#eee9df','#1d2221','#b43e32','#c3b9a7',H)
d.panel(0,0,9,128,'#b43e32').clock('%H:%M',22,3,330,90,93,H,align='Left').clock('%d',365,8,103,59,55,H,col='#b43e32').clock('%b',365,70,103,25,22,B,clock_caps=True).line(22,96,446,1).clock('%A  /  %Y',22,100,446,24,17,B,align='Left',clock_caps=True,spacing=2)
d=D('Chronos / Ink Journal','Minimal & editorial','#eee4d0','#3d3025','#a05e47','#bba995',S)
d.clock('%A',11,9,207,35,31,I,align='Left').clock('{day} {month}',11,47,207,49,33,S,align='Left').clock('%Y',13,101,207,20,16,T,align='Left').line(225,8,1,112,points='0,0;0,100').clock('%H:%M',238,2,232,120,74,S)
d=D('Chronos / Noon Poster','Minimal & editorial','#e6dcd1','#2d292b','#a13e42','#c5b4a7',H)
d.panel(0,0,238,128,'#b94b46').clock('%H',10,1,218,126,126,H,col='#fff3df').clock('%M',251,1,217,126,126,H).panel(232,44,16,40,'#e6dcd1',r=1).progress('Minute',252,120,214,5,'Bar',color='#a13e42')
d=D('Chronos / Hours in Words','Minimal & editorial','#101d1b','#e7e9db','#a2b7a3','#374945',I)
d.clock('{hour_word}',13,7,454,52,52,S,align='Left',clock_caps=True,spacing=1).clock('{minute_word}',13,62,454,42,40,I,align='Right',col='#a9c6af').progress('Hour',13,114,454,3)
d=D('Chronos / Sunday Paper','Minimal & editorial','#f1e8d5','#303029','#a55238','#c9bea8',S)
d.clock('%A',12,7,222,28,25,I,align='Left').clock('{day}',12,32,222,70,76,S,align='Left').clock('%B %Y',15,104,220,18,15,T,align='Left').line(239,8,1,111,points='0,0;0,100').clock('%H:%M',250,16,220,62,60,S).clock('%Z',250,85,220,22,14,T)
d=D('Chronos / Studio Soft','Minimal & editorial','#28232d','#eee5e6','#c9a4b4','#63535e',U)
d.panel(15,10,450,108,'#302a34',r=22).clock('%H:%M',23,9,434,81,81,U).clock('%A  ·  %d %B',25,91,430,23,17,U)
d=D('Chronos / Architect','Minimal & editorial','#d9dcd6','#272d2c','#46695e','#a8b1a8',B)
d.clock('%H',12,7,155,112,99,H).clock('%M',178,7,155,112,99,H).progress('Minute',169,12,6,104,'Vertical',color='#46695e').panel(345,8,127,112,'#2c3e37').clock('%S',351,11,115,72,65,B,col='#eaf0df').clock('%a',352,86,113,27,21,B,col='#eaf0df',clock_caps=True)

# Automotive, aerospace, game and anime-adjacent interfaces.
d=D('Chronos / Apex Timer','Motorsport & sci-fi','#16191d','#f5f5ed','#f6634d','#423a3e',B)
d.poly(0,0,166,128,'0,0;100,0;80,100;0,100','#b63b33').clock('%H',7,5,142,116,103,H,col='#ffffff').clock('%M:%S',169,19,300,79,70,B).progress('Minute',170,104,296,15,'Ticks',segments=30)
d=D('Chronos / Grand Tourer','Motorsport & sci-fi','#171819','#e7ded0','#efa663','#4f4944',B)
d.dial(5,4,120,120,'Index',hot='#f85f42',thickness=3).clock('%H:%M',136,10,329,78,72,B,align='Left').progress('Minute',138,94,330,23,'Ticks',segments=60)
d=D('Chronos / Spacecraft UTC','Motorsport & sci-fi','#101e30','#d8f4ff','#67c7e3','#324e64',T)
d.text('UTC / MISSION TIME',12,5,450,20,15,spacing=2).clock('%H:%M:%S',9,27,462,65,63,Q,zone='UTC').progress('Day',12,100,328,12,'Ticks',segments=48).clock('DOY {day_of_year}',351,97,118,23,14,T,zone='UTC',align='Right')
d=D('Chronos / Neural Sync','Motorsport & sci-fi','#15130e','#ffbd65','#ee773e','#523c27',Q)
d.poly(0,0,480,22,'0,0;100,0;96,100;0,100','#6b3224').clock('%a  /  %d.%m.%Y',7,1,455,20,15,Q,col='#ffdbb5',align='Left',clock_caps=True).clock('%H:%M',8,27,348,80,73,L).clock('%S',361,27,111,69,63,L).progress('Minute',8,113,464,11,'Ticks',segments=48)
d=D('Chronos / Midnight RPG','Motorsport & sci-fi','#1c192a','#f4e2b7','#c5a4e2','#514463',S)
d.line(5,5,470,118,'#9d8259',points='0,0;100,0;100,100;0,100;0,0').dial(179,4,120,120,'Roman',hot='#e1b975').clock('%A',10,21,160,26,23,I,align='Center').clock('{day} %b',10,58,160,45,33,S).clock('%H:%M',307,29,163,55,48,S).progress('Hour',320,103,138,9,'Dots',segments=12)
d=D('Chronos / Arcade Scoreboard','Motorsport & sci-fi','#141122','#fff0a8','#ff79b7','#45334e',Q)
d.panel(5,5,470,118,'#211731',r=5,border='#d47fa8').clock('%H:%M:%S',13,7,454,85,77,M).clock('%a %d/%m',14,96,216,21,16,Q,align='Left',clock_caps=True).progress('Minute',246,98,219,17,'Dots',segments=22,color='#78d9dc')

# Alternative ways of communicating time.
d=D('Chronos / BCD Lab','Calendar & world time','#101a18','#b9f69a','#a1c5bc','#33483d',T)
d.binary(7,9,230,110).clock('%H:%M:%S',251,11,220,54,42,Q).clock('%A',251,70,220,24,18,T,align='Center',clock_caps=True).clock('%d %B %Y',251,97,220,23,16,T)
d=D('Chronos / Three Time Zones','Calendar & world time','#111a24','#d7e8f2','#82c1db','#394c5d',B)
for x,label,zone in [(7,'NEW YORK','America/New_York'),(164,'LONDON','Europe/London'),(321,'TOKYO','Asia/Tokyo')]:
    d.text(label,x,8,151,20,13,align='Center',spacing=1).clock('%H:%M',x,36,151,50,42,B,zone=zone).clock('%a %d %b',x,88,151,20,14,T,zone=zone,clock_caps=True)
d.line(156,15,1,96,points='0,0;0,100').line(315,15,1,96,points='0,0;0,100')
d=D('Chronos / Calendar Leaf','Calendar & world time','#e7e0d1','#2d332b','#a45036','#bcb29c',B)
d.clock('%B  %Y',9,4,215,27,23,S,align='Center').calendar(9,36,215,87).line(233,8,1,112,points='0,0;0,100').clock('%H:%M',243,11,229,76,68,B).clock('%A',243,96,229,23,19,S)
d=D('Chronos / Year in Motion','Calendar & world time','#101820','#e8f0ef','#82c7b7','#344951',T)
d.clock('%H:%M',10,3,270,74,69,B,align='Left').clock('%A %d %b',285,10,185,38,21,T,align='Right').clock('WEEK {week}',285,51,185,20,15,T,align='Right')
for j,(period,lab) in enumerate([('Day','DAY'),('Week','WEEK'),('Year','YEAR')]):
    x=10+j*156;d.text(lab,x,86,148,14,11,align='Left').progress(period,x,105,148,13,'Bar')
d=D('Chronos / Digital Almanac','Calendar & world time','#222622','#e1ebd8','#c6cb89','#525c48',T)
d.clock('%Y',11,4,168,36,33,Q,align='Left').clock('WEEK {week}',11,45,168,31,23,T,align='Left').clock('DAY {day_of_year}',11,83,168,34,22,T,align='Left').calendar(188,5,181,118).clock('%H',377,9,93,52,44,L).clock('%M',377,65,93,52,44,L)
d=D('Chronos / Six-Bit Clock','Calendar & world time','#101722','#b3d5ff','#e2a6f2','#33425a',Q)
d.binary(9,4,270,120,clock_binary='6 bit').clock('%H:%M',289,15,180,61,49,B).clock('%S SEC',289,83,180,30,22,T)
d=D('Chronos / Daylight Cycle','Calendar & world time','#1c2530','#e2e6e7','#f7c97c','#475162',U)
d.clock('%H:%M',13,7,454,73,77,U).progress('Day',15,86,450,20,'Ticks',segments=48).text('00',13,108,35,16,12).text('06',119,108,42,16,12,align='Center').text('12',218,108,44,16,12,align='Center').text('18',329,108,42,16,12,align='Center').text('24',430,108,35,16,12,align='Right')

# Artwork-forward clocks: no CPU/GPU statistics, just time + chosen media.
d=O('Chronos / Cinema Caption','Clock + artwork','#0d1018','#ffffff','#d4dce6','#47515e',U)
d.media(0,0,480,128).add('Glass',0,83,480,45,name='Clock glass',fill='#111520',tint=55,blur=6,radius=0).clock('%H:%M',11,85,220,41,39,U,align='Left').clock('%A  %d %B',247,89,222,35,17,U,align='Right')
d=O('Chronos / Portrait Meridian','Clock + artwork','#11191d','#eaf3e9','#c5dbbc','#3b4b4e',B)
d.media(152,0,176,128,r=0).clock('%H',9,7,134,106,95,B).clock('%M',337,7,134,106,95,B).progress('Minute',10,117,132,6,'Dots',segments=12).progress('Minute',338,117,132,6,'Dots',segments=12)
d=O('Chronos / Cameo Watch','Clock + artwork','#19151e','#f1dfc8','#d1b387','#594c59',S)
d.media(180,4,120,120,mask='Circle').dial(9,7,114,114,'Roman',hot='#e5ac7f').clock('%H:%M',312,24,158,61,47,S).clock('%d %B',312,90,158,28,19,I)
d=O('Chronos / Glass Gallery','Clock + artwork','#161d27','#ffffff','#a5cced','#3d4e5d',U)
d.media(0,0,480,128).add('Glass',10,10,220,108,name='Frosted clock panel',fill='#111a24',tint=38,blur=8,border_width=1,radius=13).clock('%H:%M',18,16,204,66,64,U).clock('%A %d %b',19,84,203,25,17,U)
d=O('Chronos / Retro Film Strip','Clock + artwork','#121a17','#b6ffcb','#6dcba4','#28463a',T)
d.media(112,4,256,120,r=0).clock('%H',6,8,100,67,62,L).clock('%M',374,8,100,67,62,L).clock('%S SEC',6,83,100,25,15,Q).clock('%a %d',374,83,100,25,15,Q,clock_caps=True).progress('Minute',6,112,100,8,'Ticks',segments=20)
d=O('Chronos / Lunar Window','Clock + artwork','#10182a','#e9e7fc','#a6abeb','#3d4869',U)
d.media(183,7,114,114,mask='Circle').progress('Minute',176,0,128,128,'Ring',thickness=3).clock('%H:%M',8,20,161,67,57,U).clock('%A',310,26,162,26,21,U).clock('%d %b',310,61,162,33,27,U)
d=O('Chronos / Date Card','Clock + artwork','#eee6d4','#382e28','#ac6954','#b4aa98',S)
d.media(155,7,317,114,r=0).clock('%a',7,6,141,26,20,I,clock_caps=True).clock('{day}',7,34,141,58,57,S).clock('%B',7,96,141,26,20,S)
d=O('Chronos / HUD Window','Clock + artwork','#11191e','#dcf3ee','#8fdfc9','#3b5355',Q)
d.media(96,5,288,94,r=0).clock('%H',6,13,84,69,57,L).clock('%M',390,13,84,69,57,L).panel(0,104,480,24,'#203036',r=0).clock('%Y-%m-%d  /  %A',7,106,279,20,15,T,align='Left',clock_caps=True).progress('Minute',298,111,174,10,'Ticks',segments=28)

def build(name):
    d=DESIGNS[name];return d.bg,copy.deepcopy(d.layers)
