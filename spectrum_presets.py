"""Distinct editable Spectrum dashboards and music layouts in native orientations."""
from designer_render import layer
NAMES={'Studio Monitor','Amber VFD Analyzer','Orbit Spectral','Signal Oscilloscope'}
MUSIC_STYLES=('Reference Deck','Frequency Halo','Tape Monitor','Artwork Spectra')
CATEGORIES={n:'Audio' for n in NAMES}
CATALOG=[(n,'spectrum','#11151b','#ffffff','#91e2d6','consola.ttf') for n in sorted(NAMES)]
def design(name,p=False,music=False):
    W,H=(128,480) if p else (480,128);ls=[];bg='#10151c';role='Fixed'
    def add(k,x,y,w,h,**kw):ls.append(layer(k,x=x,y=y,w=w,h=h,**kw))
    def txt(s,x,y,w,h,size=12,c='#b5c2c9',**kw):add('Text',x,y,w,h,text=s,name=s,size=size,color=c,font='consolab.ttf',**kw)
    def box(x,y,w,h,c,**kw):add('Shape',x,y,w,h,fill=c,radius=kw.pop('radius',0),**kw)
    def aud(k,x,y,w,h,c='#65decc',track='#233b40',**kw):add(k,x,y,w,h,color=c,track=track,end_color=kw.pop('end_color','#f3c36c'),thickness=kw.pop('thickness',1),**kw)
    def art(x,y,w,h=None):add('Album artwork',x,y,w,h or w,music_empty='Placeholder',radius=5)
    def field(f,x,y,w,h,size=22,**kw):add('Music text',x,y,w,h,name=f,music_field=f,size=size,font=kw.pop('font','segoeuib.ttf'),music_lines=kw.pop('music_lines',2),color=kw.pop('color','#f4f5f7'),music_palette=kw.pop('music_palette','Fixed'),**kw)
    if name in ('Studio Monitor','Reference Deck'):
        bg='#171b20';box(4,4,W-8,H-8,'#252d34',radius=8,gradient_mode='Linear',gradient_stops='0:#39434b;18:#1b2329;100:#12191d',gradient_angle=90)
        if p:
            txt('REFERENCE',9,12,110,20,14,'#e8f0f0',align='Center')
            if music:art(14,42,100);field('Title',10,150,108,55,19,align='Center');field('Artist',10,210,108,37,14,align='Center')
            else:txt('SPECTRUM',9,45,110,20,13,align='Center')
            aud('Spectrum bars',12,260 if music else 83,104,120 if music else 230,audio_style='Segments',audio_bands=26)
            txt('L     R',12,393,104,17,11);aud('Audio VU',12,417,104,33,audio_style='Gradient')
        else:
            x=129 if music else 12
            if music:art(12,13,102);field('Title',x,9,333,30,26);field('Artist',x,40,333,19,14)
            else:txt('REFERENCE / SPECTRAL ANALYZER',12,8,446,19,15,'#f0f7f7')
            aud('Spectrum bars',x,65 if music else 34,336 if music else 296,30 if music else 80,audio_style='Segments',audio_bands=38)
            if music:aud('Audio VU',x,103,336,13,audio_style='Gradient')
            else:txt('STEREO / LEVEL',324,33,143,16,11);aud('Audio VU',324,55,143,54,audio_style='Gradient')
    elif name in ('Amber VFD Analyzer','Tape Monitor'):
        bg='#211609';amber='#ffb34c';track='#49331b';box(4,4,W-8,H-8,'#171108',radius=6,border_width=2,border='#704b27')
        if p:
            txt('TAPE / LEVEL',8,13,112,19,13,amber,align='Center')
            if music:art(16,39,96);field('Title',8,150,112,65,21,font='consolab.ttf',color=amber,align='Center');field('Artist',8,218,112,42,14,font='consola.ttf',color=amber,align='Center')
            aud('Spectrum bars',11,277 if music else 47,106,108 if music else 240,amber,track,audio_style='Segments',audio_bands=20)
            txt('0 dB  /  PEAK',9,397 if music else 312,110,18,11,amber);aud('Audio peak',10,420 if music else 338,108,37 if music else 103,amber,track,audio_style='Gradient',end_color='#e76a3c')
        else:
            if music:art(367,14,100);field('Title',11,9,345,34,24,font='consolab.ttf',color=amber);field('Artist',11,44,345,19,15,font='consola.ttf',color=amber);aud('Audio peak',13,77,336,35,amber,track,audio_style='Gradient',end_color='#fc7445')
            else:txt('FREQUENCY ANALYZER   /   VFD',14,10,345,18,14,amber);aud('Spectrum bars',14,35,298,77,amber,track,audio_style='Segments',audio_bands=32);txt('PEAK',324,35,141,20,12,amber);aud('Audio peak',325,58,140,53,amber,track,audio_style='Gradient',end_color='#fc7445')
    elif name in ('Orbit Spectral','Frequency Halo'):
        bg='#101020';role='Dark surface' if music else 'Fixed'
        if p:
            txt('FREQUENCY',8,11,112,19,13,'#d4e2f2',align='Center')
            aud('Spectrum circle',4,39,120,120,'#92ceff','#293245',audio_bands=48,thickness=2,music_palette='Accent' if music else 'Fixed')
            if music:art(12,177,104);field('Title',8,293,112,72,23,align='Center',music_lines=3);field('Artist',9,371,110,54,15,align='Center')
            else:aud('Audio waveform',10,183,108,139,'#a7dbfa','#38465f',thickness=2);txt('STEREO LEVEL',8,344,112,18,12,align='Center')
            aud('Audio VU',10,447 if music else 379,108,20 if music else 63,'#92ceff','#293245',music_palette='Accent' if music else 'Fixed')
        else:
            aud('Spectrum circle',7,4,120,120,'#a7d5ff','#2c3550',audio_bands=48,thickness=2,music_palette='Accent' if music else 'Fixed')
            if music:art(363,12,104);field('Title',137,12,216,48,27,font='segoeuib.ttf');field('Artist',137,66,216,27,17);aud('Audio VU',139,103,212,12,'#a7d5ff','#293245',music_palette='Accent')
            else:txt('ORBIT / AUDIO',141,9,327,22,17,'#dae3ff');aud('Audio waveform',143,34,321,58,'#a7d5ff','#2c3550',thickness=2);aud('Audio VU',143,103,321,13,'#a7d5ff','#2c3550')
    else:
        bg='#0c1d1d';role='Dark surface' if music else 'Fixed';green='#adf8be'
        if p:
            txt('OSCILLOSCOPE',8,11,112,22,12,green,align='Center')
            if music:art(10,43,108);field('Title',8,162,112,62,23,align='Center');field('Artist',8,230,112,42,14,align='Center')
            aud('Audio waveform',8,287 if music else 48,112,110 if music else 242,green,'#244a41',thickness=2,music_palette='Accent' if music else 'Fixed')
            aud('Spectrum bars',8,415 if music else 320,112,49 if music else 139,green,'#244a41',audio_bands=30,music_palette='Accent' if music else 'Fixed')
        else:
            if music:art(10,10,108);field('Title',129,8,340,28,25);field('Artist',129,37,340,19,14);aud('Audio waveform',129,64,340,54,green,'#244a41',thickness=2,music_palette='Accent')
            else:txt('SIGNAL / OSCILLOSCOPE',12,7,456,18,14,green);aud('Audio waveform',12,32,456,60,green,'#244a41',thickness=2);aud('Spectrum bars',12,100,456,18,green,'#244a41',audio_bands=64)
    return dict(background=bg,layers=ls,mode='Dashboard',layout_axis='Portrait' if p else 'Landscape',music_background_role=role)
def build(name):
    d=design(name);return d['background'],d['layers']
def preset_design(name):
    d=design(name);p=design(name,True);d['axis_variants']={'Portrait':dict(background=p['background'],layers=p['layers'],framing={})};return d
