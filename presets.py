from designer_render import layer,SENSORS
# name, layout, background, accent, secondary, font
CATALOG=[
('Minimal OLED','minimal','#050505','#ffffff','#aaaaaa','segoeuil.ttf'),('Swiss Modern','minimal','#f0f0ed','#171717','#555555','segoeuib.ttf'),('Ice Blue','minimal','#101c29','#8ee8ff','#a5c6db','segoeui.ttf'),('Radeon Pulse','segments','#16090e','#ff405e','#ffb4bf','segoeuib.ttf'),('CRT Green','terminal','#06150b','#65ff94','#36894d','consola.ttf'),('Amber Terminal','terminal','#1a1004','#ffbd56','#a67b40','consola.ttf'),('DOS Blue','terminal','#071b56','#e1efff','#8aaeff','consola.ttf'),('VFD Cyan','segments','#07191c','#56fce9','#78a8a8','consola.ttf'),('Cassette Deck','segments','#211c16','#ffb65a','#c1aa89','bahnschrift.ttf'),('Arcade Neon','segments','#180c30','#ff73de','#72e9ff','consolab.ttf'),('Motorsport','rings','#101114','#ff4a38','#eeeeee','bahnschrift.ttf'),('Aerospace','gauges','#101d25','#7ee8c9','#d6e7ec','consola.ttf'),('Analog Studio','gauges','#29231b','#e9c28a','#f4e7ce','georgia.ttf'),('Luxury Gold','rings','#100e0b','#e6c18a','#fff1d8','georgia.ttf'),('Arctic Instruments','rings','#e7eef3','#176a9b','#304c60','segoeuib.ttf'),('Telemetry','line','#0c1726','#65d9ff','#a5e46e','consola.ttf'),('Market Monitor','area','#101e19','#6ee7a1','#b8e8cd','segoeui.ttf'),('Spectrum Analyzer','history','#171127','#ba8cff','#66e4ff','bahnschrift.ttf'),('Industrial Steel','cards','#22272b','#ffb34c','#e4e8ec','bahnschrift.ttf'),('Paper Editorial','cards','#e9e4d9','#252525','#665849','georgia.ttf'),('Quad Metrics','quad','#10131b','#dce8ff','#8ca9e0','segoeuib.ttf'),('Cyberpunk Split','quad','#180b23','#ff73d5','#5ce7ff','consolab.ttf'),('Glass Sides','glass','#101828','#ffffff','#dce8ff','segoeui.ttf'),('Glass Bottom','bottom','#101828','#ffffff','#dce8ff','segoeui.ttf'),('Glass Top','top','#101828','#ffffff','#dce8ff','segoeui.ttf'),('Floating Left','left','#101828','#ffffff','#e4e4e4','segoeui.ttf'),('Floating Right','right','#101828','#ffffff','#e4e4e4','segoeui.ttf'),('Bare Cinema','bare','#101828','#ffffff','#ffffff','segoeuib.ttf'),('Glass Rings','glassrings','#101828','#ffffff','#9fe9ff','segoeui.ttf'),('Cinema Strip','strip','#101828','#ffffff','#dddddd','consola.ttf'),('Neon Overlay','neon','#101828','#7df9ff','#ff8fe7','consolab.ttf'),('Frosted Center','center','#101828','#ffffff','#e4e4e4','segoeui.ttf')]
OVERLAYS={r[0] for r in CATALOG[22:]}
CATALOG += [
('Performance','original','#101722','#5edcff','#b7f66d','segoeuib.ttf'),
('Digital Instrument','original','#101010','#f2a33b','#f2a33b','segoeuib.ttf'),
('Retro Terminal','original','#04140b','#63ef91','#63ef91','consola.ttf'),
('Glassmorphism','original','#233c55','#ffffff','#ffffff','segoeui.ttf'),
('Industrial','original','#201d19','#e7ac58','#f4e5cb','bahnschrift.ttf'),
('Monochrome','original','#e9e9e9','#111111','#333333','segoeuib.ttf')]
OVERLAYS.add('Glassmorphism')

def build(name):
    name,style,bg,a,b,ft=next((r for r in CATALOG if r[0]==name),CATALOG[0]); out=[]
    track='#c0c6cc' if bg in ('#f0f0ed','#e7eef3','#e9e4d9') else '#35404a'
    def add(k,x,y,w,h,**kw):out.append(layer(k,x=x,y=y,w=w,h=h,**kw))
    def text(s,x,y,w,h,size=12,col=b,**kw):add('Text',x,y,w,h,text=s,name=s,size=size,color=col,font=ft,**kw)
    def value(i,x,y,w,h,size=30,col=a,**kw):add('Value',x,y,w,h,sensor=SENSORS[i],name=SENSORS[i],size=size,color=col,font=ft,**kw)
    def graph(k,i,x,y,w,h,col=a,**kw):add(k,x,y,w,h,sensor=SENSORS[i],name=SENSORS[i]+' '+k,color=col,**dict({'track':track},**kw))
    def glass(x,y,w,h):add('Glass',x,y,w,h,name='Glass panel',fill='#101828',tint=35,opacity=85,blur=7,border_width=1,radius=10)
    if name in ('Minimal OLED','Performance','Digital Instrument','Retro Terminal','Glassmorphism','Telemetry','Industrial','Monochrome'):
        for j in range(2):
            x=j*240; i=j*2; label=['CPU','GPU'][j]
            if name in ('Performance','Digital Instrument'):
                col=a if j==0 else b
                graph('Ring',i,x+49,15,102,102,col,thickness=8,start_angle=135,sweep=270)
                value(i,x+59,43,82,36,30,'#ffffff',align='Center',suffix='°')
                text(label,x+60,77,80,20,12,'#bbbbbb',align='Center')
                value(i+1,x+155,40,78,32,23,'#ffffff');text('LOAD',x+155,72,70,17,11,'#aaaaaa')
            elif name=='Retro Terminal':
                if j==0:text('SYSTEM_MONITOR // ONLINE',16,4,224,17,12,a)
                text(label+'_TEMP',x+16,32,112,25,18,a);value(i,x+128,32,104,25,19,a)
                text('LOAD',x+16,62,75,25,18,a);value(i+1,x+91,62,110,25,19,a)
                graph('Segments',i+1,x+16,96,204,15,a,segments=20,track='#163d23')
            elif name=='Telemetry':
                col=a if j==0 else b
                text(label+' TELEMETRY',x+12,5,215,20,12,'#9caec6');value(i,x+12,26,138,39,31,'#ffffff');value(i+1,x+160,29,65,33,20,col,align='Right')
                graph('Line graph',i+1,x+12,72,216,48,col,thickness=2)
            elif name=='Glassmorphism':
                add('Glass',x+12,15,222,98,name=label+' glass',fill='#ffffff',tint=16,opacity=100,blur=8,border_width=1,radius=13)
                text(label,x+26,22,190,22,13,'#ffffff',spacing=2);value(i,x+26,46,129,51,42,'#ffffff',suffix='°');value(i+1,x+160,58,64,32,21,'#ffffff',align='Right')
            elif name in ('Industrial','Monochrome'):
                dark=name=='Industrial'; col='#e7ac58' if dark else '#333333'; fg='#f4e5cb' if dark else '#111111'
                add('Shape',x+18,15,208,98,fill='#302c26' if dark else '#d8d8d8',border='#695d47' if dark else '#bcbcbc',border_width=1,radius=2 if dark else 10)
                text(['PROCESSOR','GRAPHICS'][j],x+30,23,185,19,12,col,spacing=1);value(i,x+30,43,124,47,39,fg,suffix='°');value(i+1,x+156,51,60,35,19,col,align='Right');graph('Bar',i+1,x+30,94,184,6,col,radius=2)
            else:
                text(label,x+24,12,190,23,13,'#ffffff',spacing=3);value(i,x+24,33,130,62,52,'#ffffff',suffix='°');value(i+1,x+150,52,66,35,18,'#aaaaaa',align='Right');graph('Bar',i+1,x+24,103,192,3,'#ffffff',radius=0)
        if name=='Minimal OLED':add('Shape',240,20,1,88,fill='#333333',radius=0)
        return bg,out
    if style in ('quad','top','bottom','strip','left','right','center'):
        vertical=style in ('left','right'); y0=0 if style=='top' else 76 if style in ('bottom','strip') else 38 if style=='center' else 5
        if style in ('top','bottom','strip','center'):glass(5 if style!='center' else 68,y0,470 if style!='center' else 344,49)
        if vertical:glass(5 if style=='left' else 351,4,124,120)
        for i in range(4):
            x=(9 if style=='left' else 355) if vertical else (74+i*84 if style=='center' else 10+i*117); y=5+i*29 if vertical else y0+3; w=115 if style!='center' else 83
            if vertical:text(['CPU °C','CPU %','GPU °C','GPU %'][i],x,y,57,27,10);value(i,x+57,y,56,27,16,align='Right')
            else:
                text(['CPU TEMP','CPU LOAD','GPU TEMP','GPU LOAD'][i],x,y,w,16,10);value(i,x,y+16,w,28 if style!='quad' else 60,23 if style!='quad' else 35)
                if style=='quad':graph('Bar',i,x,99,104,8,radius=3)
        return bg,out
    for j in range(2):
        x=8+j*240; i=j*2; label=['CPU','GPU'][j]; col=a if j==0 else b
        if style in ('glass','glassrings'):glass(x,7,224,114)
        if style=='cards':add('Shape',x,7,224,114,fill=('#f8f5ee' if bg=='#e9e4d9' else '#30383e'),border=track,border_width=1,radius=8)
        if style in ('rings','gauges','glassrings'):
            graph('Gauge' if style=='gauges' else 'Ring',i,x+2,8,108,108,col,thickness=7,start_angle=135,sweep=270 if style=='gauges' else 360)
            if style!='gauges':value(i,x+13,39,86,43,25,col,align='Center',suffix='°')
            else:value(i,x+12,81,90,29,21,col,align='Center',suffix='°')
            text(label,x+119,17,95,22,15,col);value(i+1,x+117,42,100,44,32,col);graph('Bar',i+1,x+120,94,94,6,col,radius=3)
        elif style in ('line','area','history'):
            text(label+' / LIVE',x,3,210,19,12,col);value(i,x,22,128,42,34,col);value(i+1,x+130,25,90,36,24,col,align='Right');graph({'line':'Line graph','area':'Area graph','history':'History bars'}[style],i+1,x+2,69,218,50,col,thickness=2)
        elif style=='terminal':
            text('> '+label+'_MONITOR',x,4,220,22,15,col);value(i,x,31,220,28,23,col,prefix='TEMP ');value(i+1,x,63,220,25,21,col,prefix='LOAD ');graph('Segments',i+1,x+2,100,216,12,col,segments=24)
        else:
            text(label,x+8,12,200,20,14,col,spacing=2);value(i,x+6,34,142,59,43,col,suffix='°',shadow=2 if style in ('bare','neon') else 0);value(i+1,x+146,48,72,35,23,col,align='Right',shadow=2 if style in ('bare','neon') else 0)
            if style!='bare':graph('Segments' if style=='segments' else 'Bar',i+1,x+9,103,204,8,col,radius=3,segments=18)
    return bg,out

CENTER_SPECS=[
('Neural Synchronization','#120d09','#ff993c','#f44b3e','consolab.ttf','Slanted segments','hud'),
('Android Interface','#d6d0be','#49473e','#827c6c','segoeuil.ttf','Bar','editorial'),
('Night City','#11151a','#f8ed40','#ff426e','bahnschrift.ttf','Slanted segments','hud'),
('Grace of Gold','#101611','#d7c28b','#8b8056','georgia.ttf','Crystal','ornate'),
('Phantom','#141414','#ffffff','#ed2440','arialbi.ttf','Slanted segments','bold'),
('Soul Vessel','#0b101e','#e3e9fa','#8191b9','georgia.ttf','Ring','ornate'),
('Astral Network','#100a05','#ffae57','#b95d27','consola.ttf','Segments','terminal'),
('Spirit Realm','#182d2c','#e4e9d2','#e8bcb2','georgiai.ttf','Bar','ornate'),
('Adventurer','#1c1720','#f0d8a0','#986cba','palab.ttf','Crystal','ornate'),
('Orbital Command','#101c29','#e7f5ff','#55bce8','bahnschrift.ttf','Hex cells','hud'),
('Neon Arcade','#090617','#ff50ce','#59eaff','consolab.ttf','Segments','bold'),
('Japanese Minimalism','#eee8dc','#a72c35','#252525','georgia.ttf','Bar','editorial'),
('Cybernetic HUD','#07151a','#52e9df','#a0e4df','consola.ttf','Hex cells','hud'),
('Luxury Timepiece','#10100e','#dfc18a','#c4b9a3','times.ttf','Ring','ornate'),
('Retro VFD','#051813','#63ffc1','#63ffc1','consola.ttf','Segments','terminal'),
('Brutalist Editorial','#e7e7e2','#171717','#171717','arialbd.ttf','Bar','bold'),
('Deep Space','#080d21','#a6aaff','#ffffff','segoeuil.ttf','Area graph','hud'),
('Analog Motorsport','#181818','#ff693b','#ffffff','bahnschrift.ttf','Gauge','hud'),
('Moonlit Chronicle','#15101d','#e7d9ff','#a89ac8','palai.ttf','Crystal','ornate'),
('Pocket Console','#b8c89a','#243a28','#526747','consolab.ttf','Segments','terminal'),
('Signal Lost','#17171a','#ff6666','#dddddd','courbd.ttf','Line graph','terminal'),
('Crystal Engine','#101d28','#a9eaff','#91a5ff','segoeui.ttf','Hex cells','glass'),
('Celestial Glass','#202439','#ffffff','#d3c7ff','segoeuil.ttf','Ring','glass'),
('Ink and Ember','#eee5d5','#342a26','#ad4834','georgiai.ttf','Bar','editorial')]
CENTER={r[0] for r in CENTER_SPECS}
CATALOG.extend((n,'centerstage',bg,a,b,ft) for n,bg,a,b,ft,k,style in CENTER_SPECS)
OVERLAYS.update(CENTER)
_old_build=build
def build(name):
    if name not in CENTER:return _old_build(name)
    _,bg,a,b,ft,k,style=next(r for r in CENTER_SPECS if r[0]==name)
    out=[layer('Media window',name='Center animation',x=143,y=0,w=194,h=128,radius=0,mask='Rectangle')]
    dark=bg not in ('#d6d0be','#eee8dc','#e7e7e2','#b8c89a','#eee5d5')
    track='#303b44' if dark else '#b2b5a9'
    for j,x in enumerate((8,344)):
        i=j*2; label=('CPU','GPU')[j]; col=a if j==0 else b
        if style=='glass':out.append(layer('Glass',name=label+' glass',x=x,y=5,w=128,h=118,fill=bg,tint=45,border_width=1))
        if style in ('hud','ornate'):out.append(layer('Ornament',name=label+' frame',x=x,y=7,w=126,h=114,color=b,thickness=1))
        if style=='bold':out.append(layer('Shape',name=label+' stripe',x=x,y=6,w=126,h=4,fill=b,radius=0))
        out.append(layer('Text',name=label+' label',text=label,x=x+8,y=10,w=110,h=19,font=ft,size=13,color=col,spacing=2))
        if k in ('Ring','Gauge'):
            out.append(layer(k,name=label+' dial',x=x+32,y=28,w=64,h=64,sensor=SENSORS[i],color=col,track=track,thickness=4,start_angle=135,sweep=270))
            out.append(layer('Value',name=label+' temperature',x=x+35,y=46,w=58,h=27,font=ft,size=23,color=a,sensor=SENSORS[i],suffix='°',align='Center'))
        else:
            out.append(layer('Value',name=label+' temperature',x=x+6,y=30,w=116,h=48,font=ft,size=40,color=col,sensor=SENSORS[i],suffix='°'))
            out.append(layer(k,name=label+' graph',x=x+8,y=99,w=110,h=17,sensor=SENSORS[i+1],color=col,track=track,segments=12,thickness=2,radius=2))
        out.append(layer('Value',name=label+' utilization',x=x+8,y=78 if k not in ('Ring','Gauge') else 94,w=112,h=22,font=ft,size=16,color=col,sensor=SENSORS[i+1],suffix='% LOAD',align='Center' if k in ('Ring','Gauge') else 'Left'))
    return bg,out

from creative_presets import CATALOG as NEW_CATALOG, FULL as CREATIVE_FULL, CENTER as CREATIVE_CENTER, CATEGORIES as CREATIVE_CATEGORIES, build as creative_build
CATALOG.extend(NEW_CATALOG)
CENTER.update(CREATIVE_CENTER)
OVERLAYS.update(CREATIVE_CENTER)
_previous_build=build
def build(name):
    return creative_build(name) if name in CREATIVE_CATEGORIES else _previous_build(name)

# Atelier presets are distinct from the previous creative generator.
from atelier_presets import CATALOG as ATELIER_CATALOG, FULL as ATELIER_FULL, CENTER as ATELIER_CENTER, CATEGORIES as ATELIER_CATEGORIES, build as atelier_build
LEGACY_NAMES={r[0] for r in CATALOG}
CATALOG.extend(ATELIER_CATALOG)
CENTER.update(ATELIER_CENTER)
OVERLAYS.update(ATELIER_CENTER)
_legacy_build=build
def build(name):
    return atelier_build(name) if name in ATELIER_CATEGORIES else _legacy_build(name)

# Chronos extends, rather than replaces, all previously shipped collections.
from clock_presets import CATALOG as CLOCK_CATALOG, CLOCKS, CLOCK_OVERLAYS, CLOCK_CATEGORIES, build as clock_build
CATALOG.extend(CLOCK_CATALOG)
OVERLAYS.update(CLOCK_OVERLAYS)
_previous_atelier_build=build
def build(name):
    return clock_build(name) if name in CLOCKS else _previous_atelier_build(name)

from nexus_presets import CATALOG as NEXUS_CATALOG,NEXUS_NAMES,build as nexus_build
CATALOG.extend(NEXUS_CATALOG)
_previous_clock_build=build
def build(name):
    return nexus_build(name) if name in NEXUS_NAMES else _previous_clock_build(name)

from atelier2_presets import CATALOG as ATELIER2_CATALOG,NAMES as ATELIER2_NAMES,OVERLAYS as ATELIER2_OVERLAYS,FULL as ATELIER2_FULL,CATEGORIES as ATELIER2_CATEGORIES,build as atelier2_build
CATALOG.extend(ATELIER2_CATALOG)
OVERLAYS.update(ATELIER2_OVERLAYS)
_previous_nexus_build=build
def build(name):
    return atelier2_build(name) if name in ATELIER2_NAMES else _previous_nexus_build(name)

from spectrum_presets import NAMES as SPECTRUM_NAMES,CATALOG as SPECTRUM_CATALOG,build as spectrum_build
CATALOG.extend(SPECTRUM_CATALOG)
_previous_atelier2_build=build
def build(name):
    return spectrum_build(name) if name in SPECTRUM_NAMES else _previous_atelier2_build(name)
