"""Four distinct editable designs for Nexus's new system sources."""
from designer_render import layer
CATALOG=[
('Nexus / Lap Telemetry','nexus','#0b1119','#a6fc69','#aab5c4','bahnschrift.ttf'),
('Nexus / Signal Exchange','nexus','#071b1c','#56e8db','#a6d9d1','consola.ttf'),
('Nexus / Storage Deck','nexus','#231c18','#ffad60','#e5d3bf','consola.ttf'),
('Nexus / Weather Folio','nexus','#e6dfd0','#203340','#5a777f','georgia.ttf'),
('Nexus / System Ledger','nexus','#10131c','#dce7ff','#a3b9ef','segoeuib.ttf')]
NEXUS_NAMES={r[0] for r in CATALOG}
SAMPLES={'Frame rate':144,'Frame time':6.94,'Frame time P95':9.8,'Network upload':240,'Network download':8400,'Storage read':1460,'Storage write':732,'System disk usage':62,'System disk free':715,'RAM usage':42,'RAM used':13.4,'CPU load':18,'Processes':185,'System uptime hours':7.4,'Weather temperature':24,'Weather feels like':25,'Weather humidity':63,'Weather wind':12,'Weather precipitation':0}
def build(name):
    _,_,bg,a,b,ft=next(r for r in CATALOG if r[0]==name);ls=[]
    def add(k,x,y,w,h,**kw):ls.append(layer(k,x=x,y=y,w=w,h=h,**kw))
    def txt(text,x,y,w,h,size=12,col=b,**kw):add('Text',x,y,w,h,name=text,text=text,size=size,color=col,font=ft,**kw)
    def val(sensor,x,y,w,h,size=26,col=a,**kw):add('Value',x,y,w,h,name=sensor,sensor=sensor,size=size,color=col,font=ft,**kw)
    def graph(kind,sensor,x,y,w,h,col=a,maximum=100,**kw):add(kind,x,y,w,h,name=sensor+' '+kind,sensor=sensor,color=col,track='#34404b',maximum=maximum,**kw)
    def rule(x,y,w,h,col='#475562'):add('Shape',x,y,w,h,fill=col,radius=0)
    if name.endswith('Lap Telemetry'):
        rule(0,0,7,128,a);txt('PRESENT RATE',16,6,190,18,13);val('Frame rate',14,24,198,74,62,a,suffix=' FPS')
        txt('FRAME TIME',235,5,136,17);val('Frame time',235,22,140,36,25,'#ffffff',decimals=1,suffix=' ms');txt('P95',380,5,87,17);val('Frame time P95',380,22,90,36,22,'#ffffff',decimals=1)
        graph('Line graph','Frame time',235,63,231,55,a,maximum=25,thickness=2);txt('PRESENTMON',16,104,195,17,12)
    elif name.endswith('Signal Exchange'):
        txt('←  RECEIVE',12,5,212,19,13,a);txt('TRANSMIT  →',256,5,212,19,13,'#ffcf7c',align='Right')
        val('Network download',12,24,215,41,31,'#ffffff',decimals=0);val('Network upload',256,24,212,41,31,'#ffffff',align='Right')
        graph('Area graph','Network download',12,68,215,50,a,maximum=15000,thickness=2)
        graph('History bars','Network upload',253,68,215,50,'#ffcf7c',maximum=2000,segments=32);rule(239,8,1,111,'#3b5e60')
    elif name.endswith('Storage Deck'):
        txt('DISK / OPERATIONS',12,7,236,16,12);val('Storage read',12,26,225,40,30,a,prefix='R ',suffix=' KB/s');val('Storage write',12,66,225,40,30,'#fff1db',prefix='W ',suffix=' KB/s')
        graph('Segments','System disk usage',252,14,215,23,a,segments=22);val('System disk usage',250,43,215,42,32,'#fff1db',suffix='% USED');val('System disk free',250,87,217,32,23,a,suffix=' GB FREE')
        rule(240,10,1,109,'#6b5342')
    elif name.endswith('Weather Folio'):
        rule(0,0,10,128,'#456979');txt('OUTSIDE',24,9,210,19,15,b);val('Weather temperature',24,30,198,70,58,a,suffix='°C')
        rule(230,10,1,108,'#b0b3aa')
        txt('FEELS LIKE',244,11,125,17,12,b);val('Weather feels like',245,30,124,40,29,a,suffix='°');txt('HUMIDITY',374,11,98,17,12,b);val('Weather humidity',374,30,100,40,27,a,suffix='%')
        txt('WIND',244,78,72,20,13,b);val('Weather wind',318,74,148,35,23,a,suffix=' km/h')
        txt('OPEN-METEO',26,103,194,17,11,b)
    else:
        txt('SYSTEM LEDGER',12,6,225,21,14);rule(12,29,454,1,'#7382a3')
        for x,label,sensor,sz in [(12,'MEMORY','RAM usage',30),(132,'PROCESSES','Processes',30),(252,'UPTIME','System uptime hours',27),(372,'CPU','CPU load',30)]:
            txt(label,x,40,106,16,12);val(sensor,x,57,106,40,sz,a,decimals=1 if sensor.endswith('hours') else 0,suffix=' h' if sensor.endswith('hours') else 'Auto')
            if sensor in ('RAM usage','CPU load'):graph('Bar',sensor,x,104,96,8,'#96aeef',radius=2)
        for x in (124,244,364):rule(x,43,1,75,'#384455')
    return bg,ls
