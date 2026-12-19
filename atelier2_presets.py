"""Ten authored design compositions for Atelier II, using editable native layers."""
from designer_render import layer
SPECS=[
('Chromatic Current','Modern','#101521',False),
('Bauhaus Signal','Editorial','#e7e3d5',False),
('Obsidian Instrument','Luxury','#10151c',False),
('Liquid Crystal 1987','Retro','#b6bf9a',False),
('Solar Observatory','Sci-fi','#19101b',False),
('Nordic Daybook','Minimal','#e6e8e4',False),
('Prismatic Cinema','Glass','#121423',True),
('Midnight Shutters','Sci-fi','#07121d',True),
('Celestial Aperture','Luxury','#151321',True),
('Artwork Margins','Editorial','#181b1f',True)]
CATEGORIES={n:g for n,g,b,o in SPECS}
NAMES=set(CATEGORIES);OVERLAYS={n for n,g,b,o in SPECS if o};FULL=NAMES-OVERLAYS
CATALOG=[(n,'atelier2',b,'#ffffff','#84d9e9','segoeui.ttf') for n,g,b,o in SPECS]
def build(name):
    bg=next(b for n,g,b,o in SPECS if n==name);ls=[]
    def l(k,x,y,w,h,**kw):ls.append(layer(k,x=x,y=y,w=w,h=h,**kw))
    def shape(x,y,w,h,fill,**kw):l('Shape',x,y,w,h,fill=fill,**kw)
    def txt(text,x,y,w,h,size=13,color='#ffffff',font='segoeui.ttf',**kw):l('Text',x,y,w,h,text=text,name=text,size=size,color=color,font=font,**kw)
    def val(sensor,x,y,w,h,size=28,color='#ffffff',font='bahnschrift.ttf',**kw):l('Value',x,y,w,h,sensor=sensor,name=sensor,size=size,color=color,font=font,**kw)
    def clock(x,y,w,h,size=38,color='#ffffff',font='segoeuil.ttf',**kw):l('Clock text',x,y,w,h,size=size,color=color,font=font,clock_format='%H:%M',**kw)
    def graph(k,sensor,x,y,w,h,color,track,**kw):l(k,x,y,w,h,sensor=sensor,color=color,track=track,**kw)
    def window(x,y,w,h,**kw):l('Media window',x,y,w,h,**dict({'radius':0},**kw))
    if name=='Chromatic Current':
        # Dark, full-width spectral chart with a high-contrast left anchor.
        shape(0,0,480,128,'#15152c',radius=0,gradient_mode='Linear',gradient_stops='0:#101827;46:#292345;100:#10292f',gradient_angle=20)
        txt('SYSTEM / LIVE',13,7,153,15,12,'#cbd9ef','consolab.ttf',spacing=1)
        val('GPU temperature',11,25,136,55,56,'#f2fbff',suffix='°',gradient_mode='Linear',gradient_stops='0:#ffffff;100:#66e7dd',gradient_angle=90)
        txt('GPU TEMPERATURE',13,84,145,16,11,'#8adbd7','consola.ttf')
        graph('Area graph','GPU load',171,10,296,101,'#8eeedc','#28414c',thickness=2)
        shape(170,104,298,22,'#0c1625',radius=3,opacity=90)
        txt('GPU LOAD',177,107,80,14,11,'#c5d9e9','consola.ttf')
        val('GPU load',250,103,55,21,18,'#7cead7',align='Right')
        txt('CPU',322,106,34,15,11,'#c5d9e9','consola.ttf')
        val('CPU temperature',354,103,102,21,18,'#f6c5a7',suffix='°',align='Right')
    elif name=='Bauhaus Signal':
        # Asymmetric paper card, primary-color geometry, heavy black editorial type.
        shape(0,0,148,128,'#c84531',radius=0)
        txt('CPU',9,6,122,19,16,'#fff2dc','arialbd.ttf',spacing=3)
        val('CPU temperature',9,24,129,69,62,'#fff2dc','arialbd.ttf',suffix='°')
        graph('Segments','CPU load',13,107,122,9,'#ffefca','#913827',segments=14)
        txt('GPU',160,8,80,20,17,'#1e2326','arialbd.ttf',spacing=2)
        val('GPU temperature',157,28,128,56,52,'#202020','arialbd.ttf',suffix='°')
        shape(291,14,101,101,'#e3b13a',layer_mask='Ellipse',radius=0)
        graph('Ring','GPU load',295,18,93,93,'#191d22','#c99a30',thickness=7)
        val('GPU load',300,53,84,26,25,'#212121','arialbd.ttf',align='Center')
        shape(402,0,78,128,'#224d72',radius=0)
        clock(410,16,60,54,35,'#f5eada','arialbd.ttf',rotation=90,rotation_pivot='Center',align='Center')
        txt('LOAD',164,91,122,15,11,'#3a4144','consolab.ttf');val('CPU load',164,105,119,19,18,'#262829','consolab.ttf')
    elif name=='Obsidian Instrument':
        # Inset black dial with subtle metallic edge, high-gloss etched numbers.
        shape(0,0,480,128,'#121820',radius=0,gradient_mode='Linear',gradient_stops='0:#37404a;12:#151a21;45:#070b10;88:#202932;100:#3c4650',gradient_angle=90)
        l('Glass',8,8,464,112,fill='#11161e',tint=72,blur=4,glass_style='Smoked',glass_highlight=26,glass_rim=65,radius=14,shadow_strength=60)
        for x,s,label in [(21,'CPU','PROCESSOR'),(335,'GPU','GRAPHICS')]:
            txt(label,x,16,124,18,12,'#bdc9cf','consolab.ttf',spacing=1,align='Center')
            val(s+' temperature',x,37,124,42,39,'#e3edf1','bahnschrift.ttf',suffix='°',align='Center',gradient_mode='Linear',gradient_stops='0:#fbffff;45:#bac6d5;100:#8798b0',gradient_angle=90)
            graph('Slanted segments',s+' load',x+5,91,114,10,'#74d2c5','#283b45',segments=12)
        graph('Dual ring','GPU load',194,13,92,92,'#82dfd3','#31404b',thickness=3)
        clock(205,44,70,28,26,'#ffffff','consolab.ttf',align='Center')
        txt('LOCAL',205,74,70,13,10,'#98a9bc','consola.ttf',align='Center')
    elif name=='Liquid Crystal 1987':
        shape(3,3,474,122,'#b8c0a1',radius=10,gradient_mode='Linear',gradient_stops='0:#d7dbb9;50:#b0bc95;100:#8c997d',gradient_angle=90)
        shape(10,10,460,108,'#a4b292',radius=6,border_width=2,border='#344936')
        txt('SYSTEM   MONITOR',18,11,235,17,13,'#263c30','consolab.ttf',spacing=2)
        clock(17,30,214,58,53,'#243a2e','LCD Seven Segment',align='Center',track='#879675')
        txt('LOCAL TIME',22,93,209,17,12,'#354c3b','consolab.ttf',align='Center')
        shape(243,16,2,96,'#566b51',radius=0)
        for i,(s,y) in enumerate([('CPU',19),('GPU',68)]):
            txt(s,253,y,57,20,15,'#2b3c32','consolab.ttf')
            val(s+' temperature',306,y-1,78,28,26,'#273930','LCD Seven Segment',suffix='°',track='#819275')
            val(s+' load',390,y,72,25,21,'#2a3a30','LCD Dot Matrix',track='#829478',align='Right')
            graph('Segments',s+' load',253,y+29,209,9,'#314538','#849575',segments=24)
    elif name=='Solar Observatory':
        shape(0,0,480,128,'#1f1222',gradient_mode='Radial',gradient_stops='0:#783523;34:#321c32;100:#100f20',gradient_center_x=52,gradient_center_y=40,gradient_radius=65,radius=0)
        shape(193,5,94,94,'#ee823d',layer_mask='Ellipse',radius=0,gradient_mode='Linear',gradient_stops='0:#fff0b8;50:#f08347;100:#76324d',gradient_angle=90)
        shape(202,14,76,76,'#25182b',layer_mask='Ellipse',radius=0)
        clock(207,37,66,30,24,'#ffedcf','segoeuib.ttf',align='Center')
        txt('THERMAL ORBIT',153,105,174,15,11,'#e7bc9b','consola.ttf',spacing=1,align='Center')
        for x,s,align in [(9,'CPU','Left'),(329,'GPU','Right')]:
            txt(s+' CORE',x,12,142,18,13,'#ffb778','consolab.ttf',align=align)
            val(s+' temperature',x,30,142,56,51,'#ffdfbd','segoeuil.ttf',suffix='°',align=align)
            graph('History bars',s+' load',x,91,142,24,'#f77e60','#56303c',thickness=2)
    elif name=='Nordic Daybook':
        shape(0,0,480,128,'#ebede8',radius=0,gradient_mode='Linear',gradient_stops='0:#f3f1e9;100:#d7e1dc')
        txt('LOCAL TIME',14,11,210,17,12,'#53665f','segoeuib.ttf',spacing=2)
        clock(8,26,220,72,69,'#263b3a','segoeuil.ttf',align='Left')
        l('Clock text',15,99,213,20,size=14,font='georgia.ttf',clock_format='%A · %d %B',color='#4d635a')
        shape(240,12,1,104,'#b5c4bb',radius=0)
        for x,s in [(255,'CPU'),(364,'GPU')]:
            txt(s,x,12,96,19,14,'#526a64','segoeuib.ttf')
            val(s+' temperature',x,31,103,44,37,'#263c39','segoeuil.ttf',suffix='°')
            val(s+' load',x,74,96,24,19,'#516f63','segoeui.ttf')
            graph('Bar',s+' load',x,107,96,5,'#577b6d','#c5d3cc',radius=2)
    elif name=='Prismatic Cinema':
        # Full artwork, light refracting frosted lower rail.
        l('Glass',8,72,464,48,glass_style='Prism',fill='#18152b',tint=36,blur=10,glass_highlight=25,glass_rim=50,radius=9,shadow_strength=40)
        txt('CPU',19,79,41,14,11,'#eef5ff','consolab.ttf')
        val('CPU temperature',17,93,72,23,23,'#ffffff',suffix='°')
        graph('Bar','CPU load',91,93,61,5,'#82e8ef','#a1a4b1',radius=2)
        val('CPU load',91,100,61,14,13,'#ffffff',align='Right')
        clock(189,78,102,35,35,'#ffffff','segoeuil.ttf',align='Center')
        txt('GPU',326,79,41,14,11,'#eef5ff','consolab.ttf')
        val('GPU temperature',323,93,72,23,23,'#ffffff',suffix='°')
        graph('Bar','GPU load',397,93,61,5,'#ffc9df','#a1a4b1',radius=2)
        val('GPU load',397,100,61,14,13,'#ffffff',align='Right')
    elif name=='Midnight Shutters':
        # Masked artwork centerpiece, angled rail graphics to either side.
        window(118,0,244,128,mask='Rectangle',layer_mask='Polygon',mask_points='10,0;100,0;90,100;0,100')
        shape(0,0,136,128,'#0d202b',radius=0,gradient_mode='Linear',gradient_stops='0:#0e2735;100:#07111c',layer_mask='Polygon',mask_points='0,0;100,0;82,100;0,100')
        shape(344,0,136,128,'#0d202b',radius=0,gradient_mode='Linear',gradient_stops='0:#121a29;100:#213044',layer_mask='Polygon',mask_points='18,0;100,0;100,100;0,100')
        for x,s in [(8,'CPU'),(365,'GPU')]:
            txt(s+' / TEMP',x,10,105,15,12,'#91cce3','consolab.ttf')
            val(s+' temperature',x,26,105,48,42,'#e9f8ff','bahnschrift.ttf',suffix='°',gradient_mode='Linear',gradient_stops='0:#ffffff;100:#70cfe2',gradient_angle=90)
            graph('Slanted segments',s+' load',x,78,104,10,'#70cfe2','#213f50',segments=12)
            val(s+' load',x,94,103,20,18,'#b1e0e9',font='consola.ttf')
    elif name=='Celestial Aperture':
        # Portrait-shaped artwork medallion, hand-etched tracks and fine serif type.
        window(183,3,114,122,mask='Rectangle',layer_mask='Ellipse',mask_feather=2)
        graph('Ring','GPU load',176,0,128,128,'#d7bf94','#513e50',thickness=2,start_angle=135,sweep=270)
        for x,s,a in [(15,'CPU','Left'),(317,'GPU','Right')]:
            txt(s+' TEMPERATURE',x,12,148,17,11,'#c2aa89','georgia.ttf',spacing=1,align=a)
            val(s+' temperature',x,32,148,56,44,'#fff0d9','georgia.ttf',suffix='°',align=a)
            graph('Bar',s+' load',x+3,96,142,4,'#caa67f','#4b3c4d',radius=1)
            val(s+' load',x,103,148,17,15,'#ccb998','georgiai.ttf',align=a)
    else:
        # Gallery print layout: artwork on the left, compact factual caption block.
        window(7,7,271,114,mask='Rectangle',layer_mask='Rounded',radius=4)
        shape(285,7,188,114,'#f1e9d8',radius=2)
        txt('DESKTOP / STUDY',294,11,167,14,11,'#454944','consolab.ttf',spacing=1)
        clock(292,23,170,40,37,'#272c28','georgia.ttf')
        shape(294,66,168,1,'#b2b4a8',radius=0)
        txt('CPU',294,73,45,15,12,'#58675d','consolab.ttf')
        val('CPU temperature',339,70,51,22,20,'#29382e','bahnschrift.ttf',suffix='°')
        txt('GPU',396,73,37,15,12,'#58675d','consolab.ttf')
        val('GPU temperature',430,70,33,22,20,'#29382e','bahnschrift.ttf',suffix='°',align='Right')
        graph('Bar','CPU load',295,103,79,6,'#547f6a','#cad0c3',radius=2)
        graph('Bar','GPU load',380,103,82,6,'#b66b48','#d4c7b8',radius=2)
    return bg,ls

# Hand-arranged portrait variants (native 128 × 480), not rotated screenshots.
# Same widget identities, colors and bindings; new layout positions only.
PORTRAIT_GEOMETRY={
'Chromatic Current':[(0,0,128,480),(8,12,112,18),(7,36,114,67),(8,104,112,15),(8,135,112,179),(7,330,114,141),(12,342,104,18),(12,365,104,38),(12,408,104,18),(12,428,104,35)],
'Bauhaus Signal':[(0,0,128,145),(10,11,108,20),(7,37,114,74),(10,123,108,10),(10,154,108,24),(8,180,112,70),(14,258,100,100),(18,262,92,92),(22,294,84,28),(0,411,128,69),(7,422,114,48),(9,369,53,16),(63,365,57,27)],
'Obsidian Instrument':[(0,0,128,480),(6,6,116,468),(12,25,104,20),(12,49,104,58),(15,117,98,12),(12,333,104,20),(12,359,104,58),(15,430,98,12),(13,184,102,102),(19,219,90,30),(19,250,90,17)],
'Liquid Crystal 1987':[(3,3,122,474),(9,9,110,462),(13,15,102,20),(12,50,104,64),(13,119,102,18),(13,148,102,2),(15,171,98,22),(12,201,104,50),(14,255,100,29),(15,291,98,12),(15,322,98,22),(12,352,104,50),(14,406,100,29),(15,445,98,12)],
'Solar Observatory':[(0,0,128,480),(12,179,104,104),(22,189,84,84),(25,218,78,28),(8,290,112,19),(9,10,110,20),(8,32,112,64),(9,105,110,42),(9,325,110,20),(8,347,112,64),(9,425,110,42)],
'Nordic Daybook':[(0,0,128,480),(10,11,108,19),(7,38,114,75),(9,122,110,30),(10,165,108,1),(10,186,108,19),(9,209,110,51),(10,265,108,27),(10,300,108,6),(10,329,108,19),(9,351,110,51),(10,407,108,27),(10,458,108,6)],
'Prismatic Cinema':[(6,287,116,186),(15,337,98,16),(15,355,55,31),(72,360,44,5),(73,369,43,17),(12,296,104,35),(15,406,98,16),(15,425,55,31),(72,430,44,5),(73,439,43,17)],
'Midnight Shutters':[(7,133,114,219),(0,0,128,128),(0,352,128,128),(10,8,108,19),(9,29,110,44),(10,80,108,10),(10,98,108,22),(10,360,108,19),(9,381,110,44),(10,432,108,10),(10,450,108,22)],
'Celestial Aperture':[(8,166,112,148),(3,178,122,122),(8,12,112,22),(8,36,112,59),(10,112,108,5),(10,122,108,20),(8,337,112,22),(8,361,112,59),(10,437,108,5),(10,447,108,20)],
'Artwork Margins':[(7,7,114,287),(7,303,114,170),(13,310,102,20),(12,333,104,44),(13,384,102,1),(13,394,47,15),(13,413,47,28),(68,394,47,15),(68,413,47,28),(13,450,47,7),(68,450,47,7)]
}
def portrait(name):
    bg,ls=build(name)
    for q,rect in zip(ls,PORTRAIT_GEOMETRY[name]):
        q.update(dict(zip(('x','y','w','h'),rect)))
        if q.get('rotation'):q['rotation']=0
        if q['kind'] in ('Text','Value','Clock text'):
            q['size']=min(q['size'],q['h']+8)
            if name in ('Liquid Crystal 1987','Bauhaus Signal','Solar Observatory','Obsidian Instrument','Celestial Aperture'):q['align']='Center'
        if name=='Midnight Shutters' and q['kind']=='Shape':q['layer_mask']='None'
        if name=='Midnight Shutters' and q['kind']=='Media window':q['mask_points']='0,7;100,0;100,93;0,100'
    if name=='Celestial Aperture':
        ls[0].update(y=183,h=112);ls[1]['y']=178
    if name=='Chromatic Current':ls[0]['gradient_angle']=90
    if name=='Liquid Crystal 1987':
        ls[3]['size']=45
    if name=='Nordic Daybook':ls[2]['size']=51
    if name=='Bauhaus Signal':ls[10]['size']=37
    return bg,ls

def design(name):
    bg,ls=build(name);pbg,pls=portrait(name)
    return dict(background=bg,layers=ls,layout_axis='Landscape',axis_variants={'Portrait':dict(background=pbg,layers=pls,framing={})})
