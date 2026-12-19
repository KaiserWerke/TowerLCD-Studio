from designer_render import layer,SENSORS
# Each family has its own typography, palette, and instrument vocabulary.
FAMILIES=[
('Retro electronics','Pocket Quartz|Amber Quartz|VFD Stereo|Calculator 1984|Dot Clock','#a8b58c','#26382a','#41573b','LCD Seven Segment','Matrix','Segments'),
('Automotive','Turbo Cluster|Night Highway|Rally Stage|Digital Coupe|Boost Control','#10151a','#ff743b','#e8f1ff','LCD Seven Segment','Gauge','Slanted segments'),
('Anime HUD','Sync Protocol|Orbital Relay|Mecha Core|Neural Gate|Zero Signal','#17100c','#ffb343','#ff6757','bahnschrift.ttf','Radial segments','Hex cells'),
('Fantasy','Moon Relic|Arcane Archive|Silver Cathedral|Ember Covenant|Crystal Quest','#171323','#e5d3ff','#c6a36e','georgia.ttf','Crystal','Ring'),
('Audio','Tape Monitor|Studio Peak|Valve Meter|Equalizer 88|Analog Signal','#211a14','#e8b46a','#a6dfb5','consola.ttf','History bars','Segments'),
('Cyberpunk','Acid Circuit|Neon District|Ghost Terminal|Data Breach|Ultraviolet','#100b21','#f8ed55','#ff57c8','consolab.ttf','Slanted segments','Matrix'),
('Modern','Quiet Glass|Polar Grid|Swiss Signal|Soft Geometry|Carbon Minimal','#101b28','#bcecff','#ffffff','segoeuil.ttf','Area graph','Bar'),
('Space','Lunar Station|Deep Orbit|Ion Drive|Star Compass|Cosmic Relay','#080e20','#79d9ff','#b9a8ff','bahnschrift.ttf','Dual ring','Line graph'),
('Arcade','Pixel Reactor|Dungeon Meter|Mana Tank|Console 16|High Score','#181327','#8cf6b5','#ffbded','LCD Seven Segment','Liquid','Matrix'),
('Editorial','Ink Journal|Golden Hour|Rose Archive|Paper Machine|Midnight Type','#211921','#f1d8c4','#d3a1af','palab.ttf','Line graph','Crystal')]
SPECS={}; CATEGORIES={}; FULL=set(); CENTER=set()
for fi,(category,names,bg,a,b,ft,g1,g2) in enumerate(FAMILIES):
 for v,n in enumerate(names.split('|')):
  for centered in (False,True):
   name=n+(' / Center' if centered else '')
   SPECS[name]=(fi,v,centered,bg,a,b,ft,g1,g2); CATEGORIES[name]=category; (CENTER if centered else FULL).add(name)
CATALOG=[(n,'creative',s[3],s[4],s[5],s[6]) for n,s in SPECS.items()]
def build(name):
 fi,v,center,bg,a,b,ft,g1,g2=SPECS[name]; out=[]
 # distinct palette variants, including dark digital watch faces
 if fi==0 and v: bg,a,b=[('#20160b','#ffb65a','#e9cf98'),('#061d1c','#6dffe0','#a0c9c2'),('#c1c5ad','#252d24','#52634c'),('#121c14','#a8f4a1','#d0e5bd')][v-1]
 track='#46514a' if fi==0 and v in (0,3) else '#354052'
 def add(k,x,y,w,h,**kw):out.append(layer(k,x=x,y=y,w=w,h=h,**kw))
 def txt(s,x,y,w,h,col,size=12):add('Text',x,y,w,h,name=s,text=s,font='consola.ttf' if ft=='LCD Seven Segment' else ft,color=col,size=size,align='Center')
 def val(i,x,y,w,h,col,size):add('Value',x,y,w,h,name=SENSORS[i],sensor=SENSORS[i],font=ft,color=col,size=size,align='Center',suffix='°' if i%2==0 else '%',glow=2 if fi in (2,5,7) else 0,gradient=fi in (3,9),end_color=b,shadow=1 if fi!=0 else 0)
 def graph(k,i,x,y,w,h,col):add(k,x,y,w,h,name=SENSORS[i]+' '+k,sensor=SENSORS[i],color=col,track=track,thickness=4 if k in ('Ring','Gauge','Radial segments','Dual ring') else 2,segments=12 if center else 20,radius=3,start_angle=135 if k=='Gauge' else -90,sweep=270 if k=='Gauge' else 360,reactive= i%2==0 and fi in (1,2),cool=col,warm='#ffbd55',hot='#ff4545')
 if center:add('Media window',143,0,194,128,name='Center animation',radius=0,mask='Rectangle')
 for j in range(2):
  x=(5 if j==0 else 342) if center else 5+j*240; w=133 if center else 230; i=j*2; col=a if j==0 else b; label=['CPU','GPU'][j]
  add('Glass',x,4,w,120,name=label+' backdrop',fill=bg,tint=82,opacity=88,blur=5,radius=2 if fi in (0,1,2,5,8) else 12,border_width=1,border=col)
  if fi in (2,3,5,7,9):add('Ornament',x+3,7,w-6,113,color=col,thickness=1,name=label+' trim')
  txt(label+' / '+['TEMP','CORE','LIVE','THERMAL','SYSTEM'][v],x+4,9,w-8,17,col,11)
  if v==0 or v==3:
   if center:
    val(i,x+6,29,w-12,42,col,34);val(i+1,x+6,73,w-12,22,col,18);graph(g2,i+1,x+9,101,w-18,14,col)
   else:
    val(i,x+5,29,125,48,col,40);val(i+1,x+132,36,91,35,col,26);graph(g2,i+1,x+9,93,w-18,20,col)
  elif v==1:
   if center:
    graph('Radial segments' if fi!=1 else 'Gauge',i,x+31,27,70,70,col);val(i,x+34,48,64,25,col,21);val(i+1,x+6,98,w-12,20,col,17)
   else:
    graph('Gauge' if fi==1 else 'Radial segments',i,x+8,25,88,88,col);val(i,x+15,55,74,27,col,23);val(i+1,x+105,30,118,43,col,34);graph(g2,i+1,x+110,88,105,22,col)
  elif v==2:
   val(i,x+5,27,w-10,35,col,30);val(i+1,x+5,63,w-10,23,col,19);graph('History bars' if fi in (0,4,8) else 'Area graph',i+1,x+8,88,w-16,29,col)
  else:
   if center:
    graph('Liquid',i+1,x+8,31,25,78,col);val(i,x+36,30,w-40,39,col,29);val(i+1,x+36,76,w-40,30,col,19)
   else:
    graph('Liquid',i+1,x+10,29,34,83,col);val(i,x+49,27,w-54,43,col,38);val(i+1,x+49,74,w-54,35,col,26)
 return bg,out
