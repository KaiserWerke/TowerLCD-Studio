"""Hand-composed, editable music layouts with independently authored portrait versions."""
import copy
from functools import lru_cache
from display_orientation import axis,canvas_size,orientation,projected,LANDSCAPE,PORTRAIT
from designer_render import layer
from spectrum_presets import MUSIC_STYLES,design as spectrum_design
STYLES=('Editorial','Record sleeve','Gallery','Cinema','Vinyl Index','Marquee','Pocket Player','Mixtape','Noir Type','Signal Deck','Gilded Folio','Prism','Cover Wall','Concert Programme','Telemetry Split','Arcade Cartridge')+MUSIC_STYLES
SAMPLE_VALUES={'CPU temperature':48,'GPU temperature':57,'CPU load':15,'GPU load':42,'RAM usage':38,'Frame rate':144}
class D:
    def __init__(self,portrait,bg='#10141d',role='Fixed'):
        self.p=portrait;self.bg=bg;self.role=role;self.l=[]
    def add(self,k,x,y,w,h,**kw):self.l.append(layer(k,x=x,y=y,w=w,h=h,**kw));return self
    def art(self,x,y,w,h=None,**kw):
        return self.add('Album artwork',x,y,w,h or w,name=kw.pop('name','Album cover'),music_empty='Placeholder',radius=kw.pop('radius',0),blur=kw.pop('blur',0),zoom=kw.pop('zoom',100),**kw)
    def field(self,f,x,y,w,h,size=20,face='segoeuib.ttf',col='#f3f4f7',role='Fixed',align='Left',lines=2,**kw):
        return self.add('Music text',x,y,w,h,name=f,music_field=f,font=face,size=size,color=col,music_palette=role,align=align,music_lines=lines,music_min_size=kw.pop('music_min_size',10),**kw)
    def text(self,s,x,y,w,h,size=12,col='#b7c6d9',face='consola.ttf',role='Fixed',**kw):
        return self.add('Text',x,y,w,h,text=s,name=s,size=size,color=col,font=face,music_palette=role,**kw)
    def box(self,x,y,w,h,col,r=0,**kw):return self.add('Shape',x,y,w,h,fill=col,radius=r,name=kw.pop('name','Panel'),**kw)
    def rule(self,x,y,w,h,col,role='Fixed'):return self.box(x,y,w,h,col,music_palette=role,name='Rule')
    def progress(self,x,y,w,h,color='#a9d0fd',**kw):return self.add('Music progress',x,y,w,h,name='Playback progress',color=color,track=kw.pop('track','#424b5c'),music_palette=kw.pop('role','Accent'),radius=kw.pop('radius',2),**kw)
    def metric(self,s,x,y,w,h,col='#bde8ec',size=23,**kw):return self.add('Value',x,y,w,h,name=s,sensor=s,size=size,color=col,font='consolab.ttf',**kw)
    def graph(self,s,x,y,w,h,col='#bde8ec',**kw):return self.add('Segments',x,y,w,h,name=s+' graph',sensor=s,color=col,track='#2c3e4a',radius=0,segments=20,**kw)
    def result(self):return dict(mode='Dashboard',background=self.bg,music_background_role=self.role,layers=self.l,layout_axis='Portrait' if self.p else 'Landscape')
S='segoeuib.ttf';L='segoeuil.ttf';T='consola.ttf';B='bahnschrift.ttf';G='georgia.ttf';I='georgiai.ttf';J='palab.ttf';H='arialbd.ttf';IT='arialbi.ttf'
def construct(style,p):
    # Every branch has independent layout decisions, not just a different palette.
    if style=='Editorial':
        d=D(p,'#131721','Dark surface')
        if p:d.rule(10,18,108,2,'#9dc2e9','Accent').field('Player',8,30,112,22,13,T,role='Accent',align='Center',music_case='Uppercase').art(8,68,112).field('Title',8,206,112,95,27,S,align='Center',lines=3).field('Artist',8,312,112,66,18,L,align='Center',lines=3).field('Album',8,390,112,46,14,L,role='Muted light',align='Center')
        else:d.art(8,8,112).rule(132,8,3,112,'#9dc2e9','Accent').field('Player',146,6,322,20,13,T,role='Accent',music_case='Uppercase',suffix='  /  NOW PLAYING').field('Title',146,28,322,44,34,S,lines=2).field('Artist',146,74,322,24,19,L,lines=1).field('Album',146,98,322,20,14,L,role='Muted light',lines=1)
    elif style=='Record sleeve':
        d=D(p,'#0b1019','Dark surface')
        if p:d.art(6,10,116).rule(10,143,108,2,'#abc7e2','Accent').text('SIDE A',9,151,110,25,14,align='Center').field('Title',9,183,110,92,25,B,lines=3,align='Center').field('Artist',9,280,110,64,17,S,lines=3,align='Center').field('Album',9,351,110,76,14,T,role='Muted light',align='Center')
        else:d.text('SIDE A  /  TRACK',12,9,150,18,12,role='Accent').field('Title',12,33,153,80,25,B,lines=3).rule(174,8,1,112,'#475567').art(184,8,112).rule(305,8,1,112,'#475567').text('ARTIST',315,9,153,18,12,role='Accent').field('Artist',315,27,153,46,18,S).rule(315,77,153,1,'#475567').field('Album',315,84,153,35,14,T,role='Muted light')
    elif style=='Gallery':
        d=D(p,'#e6dfd0','Light surface')
        if p:d.box(0,0,128,32,'#1b1e25').field('Player',6,5,116,23,12,T,col='#e6dfd0',align='Center',music_case='Uppercase').art(4,45,120).rule(10,186,108,2,'#222a34').field('Title',9,208,110,95,24,G,col='#19212a',role='Dark ink',align='Center',lines=3).field('Artist',9,313,110,58,16,S,col='#353b42',role='Muted dark',align='Center',lines=3).field('Album',9,382,110,64,15,I,col='#4a5360',role='Muted dark',align='Center',lines=3)
        else:d.rule(10,9,460,2,'#232b32').art(373,15,103).field('Title',14,19,347,47,32,G,col='#15171c',role='Dark ink').field('Artist',14,67,348,27,19,L,col='#39404a',role='Muted dark').field('Album',14,96,348,22,15,I,col='#47596b',role='Accent on light')
    elif style=='Cinema':
        d=D(p,'#111821')
        W,Hh=canvas_size({'lcd_orientation':'Portrait (clockwise)' if p else 'Landscape (0°)'})
        d.art(0,0,W,Hh,name='Blurred artwork backdrop',music_fit='Fill',blur=24,music_dim=76)
        if p:d.field('Player',9,25,110,22,13,T,role='Accent',align='Center',music_case='Uppercase').field('Title',8,67,112,100,25,G,align='Center',lines=3).field('Artist',9,171,110,55,16,L,align='Center',lines=2).art(5,238,118,border_width=1,border='#a6bbd2').field('Album',9,376,110,66,14,I,role='Muted light',align='Center',lines=3)
        else:d.art(9,9,110,border_width=1,border='#a6bbd2').field('Status',135,7,332,19,12,T,role='Accent').field('Title',135,25,333,46,34,G).field('Artist',135,73,333,25,19,L).field('Album',135,99,333,20,15,I,role='Muted light')
    elif style=='Vinyl Index':
        d=D(p,'#161413');cream='#f3e9d7';red='#dc7358'
        if p:d.box(4,7,120,120,'#303033',60).art(22,25,84,radius=42,mask='Circle').box(60,63,8,8,'#111219',4).text('33⅓ RPM',9,143,110,22,13,red,T,align='Center').field('Title',8,183,112,90,29,J,cream,align='Center',lines=3).field('Artist',8,282,112,61,18,I,cream,align='Center',lines=3).field('Album',8,353,112,76,15,T,'#c7ad96',align='Center',lines=3)
        else:d.box(5,3,122,122,'#2d2c2d',61).art(23,21,86,radius=43,mask='Circle').box(62,60,8,8,'#111219',4).rule(145,7,1,114,red).text('33⅓ RPM  /  RECORD INDEX',159,7,309,18,12,red,T).field('Title',158,27,309,48,32,J,cream).field('Artist',159,77,309,23,20,I,cream).field('Album',159,101,309,19,14,T,'#c7ad96')
    elif style=='Marquee':
        d=D(p,'#141415');ink='#f6eada';red='#e35142'
        if p:d.box(0,0,128,33,red).field('Player',5,4,118,23,14,H,ink,align='Center',music_case='Uppercase').art(9,47,110).field('Title',4,174,120,140,36,H,ink,align='Center',lines=4,music_case='Uppercase').rule(10,324,108,5,red).field('Artist',6,344,116,49,18,H,ink,align='Center').field('Album',6,398,116,46,13,T,ink,align='Center')
        else:d.box(0,0,48,128,red).text('ON',1,36,46,28,19,ink,H,align='Center').text('AIR',1,64,46,28,19,ink,H,align='Center').field('Title',58,6,304,68,45,H,ink,lines=2,music_case='Uppercase').field('Artist',59,77,302,26,21,H,ink).field('Album',59,104,302,17,13,T,ink).art(368,12,104)
    elif style=='Pocket Player':
        d=D(p,'#a9b39a');ink='#243b2c';panel='#c8d0b0';edge='#637b62'
        W,Hh=(128,480) if p else (480,128);d.box(3,3,W-6,Hh-6,panel,8,border_width=2,border=edge)
        if p:d.text('DIGITAL AUDIO',8,14,112,20,13,ink,T,align='Center').art(12,49,104,radius=5,border_width=2,border=edge).field('Title',9,177,110,80,24,'consolab.ttf',ink,align='Center',lines=3,music_case='Uppercase').field('Artist',9,264,110,58,18,T,ink,align='Center',lines=3).field('Album',9,330,110,54,14,T,ink,align='Center').box(23,400,82,34,'#a6b69a',8,border_width=1,border=edge).field('Player',25,407,78,20,12,T,ink,align='Center')
        else:d.art(13,14,100,radius=5,border_width=2,border=edge).text('DIGITAL AUDIO',125,11,335,19,13,ink,T).field('Title',125,31,336,45,32,'consolab.ttf',ink,music_case='Uppercase').field('Artist',125,78,182,24,18,T,ink).field('Album',311,78,150,24,15,T,ink,align='Right').rule(125,107,336,1,edge)
    elif style=='Mixtape':
        d=D(p,'#292321');paper='#e7ba88';ink='#281b18';a='#e9755d'
        if p:d.box(8,10,112,44,paper,5).text('MIX / 01',12,17,104,29,20,ink,IT,align='Center').art(8,67,112).box(10,194,108,200,paper,6).field('Title',15,206,98,78,24,IT,ink,align='Center',lines=3).field('Artist',15,291,98,49,17,S,ink,align='Center').field('Album',15,347,98,39,13,T,ink,align='Center').box(20,416,34,34,'#51403a',17).box(74,416,34,34,'#51403a',17)
        else:d.art(9,9,110,radius=6).box(131,8,340,112,paper,7).box(139,15,324,12,a,1).text('MIX / 01',144,15,110,12,10,ink,IT).field('Title',140,31,323,39,29,IT,ink).field('Artist',141,72,206,22,17,S,ink).field('Album',141,94,208,20,14,T,ink).box(365,81,31,31,'#6f5042',15).box(423,81,31,31,'#6f5042',15).rule(395,95,28,3,'#6f5042')
    elif style=='Noir Type':
        d=D(p,'#07090c')
        if p:d.field('Title',4,15,120,180,39,L,'#f5f3ec',align='Center',lines=5).rule(16,206,96,1,'#8496a8','Accent').field('Artist',7,217,114,72,19,G,'#c6c8cd',align='Center',lines=3).art(25,306,78,radius=2).field('Album',9,400,110,44,13,I,role='Muted light',align='Center')
        else:d.field('Title',7,3,390,75,52,L,'#f5f3ec',lines=2,music_min_size=14).rule(12,80,383,1,'#8496a8','Accent').field('Artist',10,85,210,31,23,G,'#d5d8de').field('Album',224,87,168,27,14,I,role='Muted light',align='Right').art(406,26,67,radius=2)
    elif style=='Signal Deck':
        d=D(p,'#041919');accent='#65f3cd';muted='#a8c9be'
        if p:d.text('AUDIO INPUT',6,7,116,21,13,accent,T,align='Center').art(9,40,110,border_width=1,border=accent).field('Title',7,163,114,92,25,'consolab.ttf',accent,align='Center',lines=3).field('Artist',7,266,114,55,17,T,muted,align='Center').field('Album',7,326,114,42,13,T,muted,align='Center').text('CPU / GPU',7,381,114,18,12,accent,T,align='Center').metric('CPU load',7,402,54,32,accent,18,align='Center').metric('GPU load',66,402,55,32,accent,18,align='Center').graph('GPU load',10,442,108,9,accent)
        else:d.art(8,8,112,border_width=1,border=accent).rule(130,7,1,114,accent).field('Player',139,6,202,20,12,T,accent,music_case='Uppercase').field('Title',139,26,201,51,27,'consolab.ttf',accent).field('Artist',139,80,201,21,16,T,muted).field('Album',139,102,201,19,12,T,muted).rule(350,8,1,112,accent).text('CPU LOAD',360,12,110,15,11,muted,T).metric('CPU load',360,28,110,27,accent,22).text('GPU LOAD',360,63,110,15,11,muted,T).metric('GPU load',360,79,110,28,accent,22).graph('GPU load',360,111,108,7,accent)
    elif style=='Gilded Folio':
        d=D(p,'#1e1613');gold='#ddbd82';cream='#f4e7cf'
        if p:d.box(4,4,120,472,'#241d18',5,border_width=1,border=gold).art(12,23,104,border_width=1,border=gold).text('MUSICA',9,144,110,25,15,gold,G,align='Center',spacing=2).field('Title',11,185,106,95,24,J,cream,align='Center',lines=3).field('Artist',11,287,106,67,17,I,cream,align='Center',lines=3).field('Album',11,365,106,66,15,G,gold,align='Center',lines=3)
        else:d.box(4,4,472,120,'#241d18',5,border_width=1,border=gold).art(177,9,110,border_width=1,border=gold).text('MUSICA',11,10,155,18,13,gold,G,align='Center',spacing=3).field('Title',12,32,153,78,26,J,cream,align='Center',lines=3).field('Artist',299,16,166,44,22,I,cream,align='Center').rule(309,65,146,1,gold).field('Album',298,76,168,35,15,G,gold,align='Center')
    elif style=='Prism':
        d=D(p,'#151525','Dark surface');pink='#f28bb9';blue='#91bcff'
        if p:d.box(0,0,128,142,'#302f51',0,music_palette='Dark surface').art(6,7,116,mask='Hexagon').rule(9,144,110,3,blue,'Accent').field('Title',5,175,118,109,28,B,'#ffffff',role='Light ink',align='Center',lines=4).field('Artist',7,293,114,56,19,S,blue,role='Accent',align='Center',lines=3).field('Album',8,358,112,57,14,T,pink,role='Muted light',align='Center',lines=3)
        else:d.add('Polygon',0,0,480,128,fill='#25243d',color=blue,points='0,0;34,0;19,100;0,100',name='Slanted panel').art(7,6,116,mask='Hexagon').rule(140,13,326,2,blue,'Accent').field('Title',137,19,329,53,36,B,lines=2).field('Artist',138,75,214,36,21,S,blue,role='Accent').field('Album',357,77,108,33,14,T,pink,role='Muted light',align='Right')
    elif style=='Cover Wall':
        d=D(p,'#080b10')
        W,Hh=(128,480) if p else (480,128);d.art(0,0,W,Hh,name='Full bleed artwork',music_fit='Fill',music_dim=10)
        if p:d.box(0,304,128,176,'#05070b',opacity=88).field('Title',8,312,112,66,24,S,align='Center',lines=3).field('Artist',8,383,112,36,16,L,align='Center').field('Album',8,424,112,29,12,T,role='Muted light',align='Center')
        else:d.box(0,76,480,52,'#05070b',opacity=84).field('Title',10,78,290,46,26,S,lines=2).rule(306,83,1,38,'#9ab5de','Accent').field('Artist',315,80,156,23,17,L,align='Right').field('Album',315,102,156,20,12,T,role='Muted light',align='Right')
    elif style=='Concert Programme':
        d=D(p,'#f3eee2','Light surface');ink='#262c33';red='#994941'
        if p:d.text('PROGRAMME',7,12,114,25,14,red,G,align='Center',spacing=1).rule(10,42,108,1,red).field('Title',7,61,114,137,26,G,ink,align='Center',lines=5).field('Artist',8,211,112,71,19,I,ink,align='Center',lines=4).art(13,302,102).field('Album',8,417,112,35,13,I,ink,align='Center')
        else:d.box(0,0,7,128,red).text('PROGRAMME',18,7,304,20,12,red,G,spacing=3).field('Title',16,27,318,51,30,G,ink,lines=2).field('Artist',17,80,316,24,19,I,ink).field('Album',17,104,315,17,12,G,'#555760').rule(344,12,1,104,red).art(360,11,105)
    elif style=='Telemetry Split':
        d=D(p,'#0c1520');blue='#80cfff';gold='#f6d399'
        if p:d.art(9,9,110).field('Title',7,128,114,77,24,B,lines=3,align='Center').field('Artist',7,211,114,51,16,L,align='Center').field('Album',7,264,114,37,13,T,role='Muted light',align='Center').box(7,310,114,141,'#1a2635',7).text('CPU TEMP',12,318,104,18,11,blue,T,align='Center').metric('CPU temperature',12,336,104,39,blue,30,align='Center').text('GPU TEMP',12,381,104,18,11,gold,T,align='Center').metric('GPU temperature',12,397,104,39,gold,30,align='Center')
        else:d.art(8,8,112).field('Title',130,8,199,55,30,B).field('Artist',130,65,199,27,17,L).field('Album',130,94,199,23,14,T,role='Muted light').box(342,6,130,116,'#1a2635',7).text('CPU TEMP',351,12,112,14,11,blue,T).metric('CPU temperature',350,25,113,32,blue,27).text('GPU TEMP',351,64,112,14,11,gold,T).metric('GPU temperature',350,77,113,34,gold,27)
    else:
        d=D(p,'#1d1435');pink='#ff84c7';mint='#82f4df'
        if p:d.box(4,4,120,472,'#201a3f',8,border_width=2,border=pink).text('AUDIO / SLOT',8,12,112,18,12,mint,T,align='Center').art(10,42,108,radius=6,border_width=2,border=mint).box(13,167,102,8,pink,1).field('Title',8,187,112,107,27,'consolab.ttf',mint,lines=4,align='Center',music_case='Uppercase').field('Artist',8,299,112,55,16,T,'#ffffff',align='Center').field('Album',8,361,112,52,13,T,pink,align='Center')
        else:d.box(4,4,472,120,'#201a3f',8,border_width=2,border=pink).text('AUDIO / SLOT',14,10,320,16,12,mint,T).field('Title',12,29,332,50,29,'consolab.ttf',mint,music_case='Uppercase').field('Artist',13,81,190,27,17,T,'#ffffff').field('Album',205,83,137,24,13,T,pink,align='Right').art(353,12,110,radius=6,border_width=2,border=mint)
    # All designs ship with an optional simple playback bar; disabled by the legacy setting.
    role='Accent on light' if d.role=='Light surface' or style=='Pocket Player' else 'Accent'
    if p:d.progress(10,462,108,4,color='#b5c6de',role=role)
    else:d.progress(8,124,464,3,color='#b5c6de',role=role)
    return d.result()
@lru_cache(maxsize=40)
def _build(style,p):return spectrum_design(style,p,True) if style in MUSIC_STYLES else construct(style if style in STYLES else STYLES[0],p)
def adapted_music(design,c):
    d=copy.deepcopy(design);d['lcd_orientation']=orientation(c)
    if 'display_size' in c:d.update(display_size=c['display_size'],layout_policy=c.get('layout_policy','Responsive'));d=projected(d)
    return d
def build(style,c):return adapted_music(_build(style,axis(c)=='Portrait'),c)
def design_for(c,editable=False):
    style=c.get('music_style',STYLES[0]);a=axis(c)
    stored=(c.get('music_designs') or {}).get(style,{}).get(a)
    data=stored if isinstance(stored,dict) and isinstance(stored.get('layers'),list) else _build(style,a=='Portrait')
    return adapted_music(data,c) if editable or "display_size" in c else data
def filtered(design,c):
    ls=[]
    for l in design.get('layers',[]):
        if l['kind']=='Music progress' and not c.get('music_progress',False):continue
        if l['kind']=='Music text' and l.get('music_field')=='Album' and not c.get('music_album',True):continue
        ls.append(l)
    d={**design,'layers':ls,'lcd_orientation':orientation(c),'music_accent':c.get('music_accent','Artwork'),'mode':'Dashboard','layout_resolution':design.get('layout_resolution',list(PORTRAIT if design.get('layout_axis')=='Portrait' else LANDSCAPE))}
    return adapted_music(d,c)
