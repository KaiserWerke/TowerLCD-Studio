"""Render original LCD examples using the actual Studio renderer and synthetic data."""
from pathlib import Path
import sys,math
from datetime import datetime,timezone
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from designer_render import compose,font,SENSORS
from preset_index import design_for
from nexus_presets import SAMPLES
from nexus_music import SAMPLE
from spectrum import sample_audio
from sensor_data import infer_unit
from display_orientation import projected,ORIENTATIONS

LANDSCAPES=(
    'Obsidian Instrument','GT / Twin Cockpit',
    'Quartz / Worldtimer','Swiss / Exhibition',
    'Prism / Arcane Capacitors','Vacuum / Cinema Amplifier',
    'Chronos / Cameo Watch','Liquid Crystal 1987',
    'Orbit Spectral','Prismatic Cinema',
)
PORTRAITS=('Obsidian Instrument','Swiss / Exhibition','Chronos / Cameo Watch','Orbit Spectral','Prismatic Cinema')
NOW=datetime(2026,12,18,10,28,42,tzinfo=timezone.utc)

def sample_art(size):
    """An original geometric dusk illustration; no external media or assets."""
    w,h=size;im=Image.new('RGB',size);d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/max(1,h-1)
        d.line((0,y,w,y),fill=(int(24+140*t),int(31+45*t),int(67+41*t)))
    sun=min(w,h)*.40;cx=w*.58;cy=h*.34
    d.ellipse((int(cx-sun/2),int(cy-sun/2),int(cx+sun/2),int(cy+sun/2)),fill='#ffc587')
    for pts,color in [([(0,.74),(.25,.32),(.48,.73),(.74,.45),(1,.71),(1,1),(0,1)],'#3c395e'),
                      ([(0,.96),(.20,.69),(.44,.83),(.64,.56),(1,.85),(1,1),(0,1)],'#242c44'),
                      ([(0,1),(.14,.88),(.39,.94),(.72,.78),(1,.91),(1,1)],'#151c2b')]:
        d.polygon([(round(x*w),round(y*h)) for x,y in pts],fill=color)
    return im

def render(name,portrait=False):
    cfg=design_for('built:'+name,{})
    if cfg is None:raise ValueError('Unknown preset '+name)
    cfg['lcd_orientation']=ORIENTATIONS[1 if portrait else 0]
    cfg=projected(cfg)
    size=(128,480) if portrait else (480,128)
    reads=dict(SAMPLES)
    reads.update({'CPU temperature':48,'CPU load':31,'GPU temperature':56,'GPU load':64})
    units={k:infer_unit(k) for k in reads}
    hist={k:[max(0,v*(.75+.25*math.sin(t*.24+j))) for t in range(60)] for j,(k,v) in enumerate(reads.items())}
    frame=compose(sample_art(size),cfg,reads,hist,units,now=NOW,music=SAMPLE,audio=sample_audio())
    if frame.size!=size:raise RuntimeError('Renderer returned unexpected dimensions')
    return frame

def wrapfits(d,text,max_width,f):
    lines=[]
    line=''
    for word in text.split():
        candidate=f'{line} {word}'.strip()
        if line and d.textlength(candidate,font=f)>max_width:
            lines.append(line);line=word
        else:line=candidate
    if line:lines.append(line)
    return lines

def generate(path):
    # 1:1 LCD pixels, consistent framing, high-contrast captions.
    W=1024;g=18;mx=23;cardw=498;start=76;rh=176
    H=start+5*rh+12
    out=Image.new('RGB',(W,H),'#10141c');d=ImageDraw.Draw(out)
    d.text((mx,15),'TowerLCD Studio',font=font('segoeuib.ttf',30),fill='#f3f5f9')
    d.text((mx,49),'Landscape · actual 480 × 128 preset renders',font=font('segoeui.ttf',15),fill='#b8c4d7')
    for i,name in enumerate(LANDSCAPES):
        x=mx+(i%2)*(480+g);y=start+(i//2)*rh
        d.text((x,y),name,font=font('segoeuib.ttf',16),fill='#e8edf7')
        frame=render(name);out.paste(frame,(x,y+25))
        d.rectangle((x-1,y+24,x+480,y+153),outline='#465268',width=1)
    out.save(path,optimize=True)

def generate_portrait(path):
    W=820;H=625;out=Image.new('RGB',(W,H),'#10141c');d=ImageDraw.Draw(out)
    d.text((20,15),'Portrait orientation',font=font('segoeuib.ttf',26),fill='#f3f5f9')
    d.text((20,45),'Actual 128 × 480 responsive layouts',font=font('segoeui.ttf',15),fill='#b8c4d7')
    f=font('segoeuib.ttf',14)
    for i,name in enumerate(PORTRAITS):
        x=20+i*160;y=76
        for j,line in enumerate(wrapfits(d,name,145,f)):d.text((x,y+j*18),line,font=f,fill='#e8edf7')
        frame=render(name,True);out.paste(frame,(x,122))
        d.rectangle((x-1,121,x+128,602),outline='#465268',width=1)
    out.save(path,optimize=True)

def generate_music(path):
    from music_design import build
    W,H=1024,416;out=Image.new('RGB',(W,H),'#10141c');d=ImageDraw.Draw(out)
    d.text((23,15),'Now playing',font=font('segoeuib.ttf',26),fill='#f3f5f9')
    d.text((23,45),'Live music layouts shown with fictional track metadata and original sample album art',font=font('segoeui.ttf',15),fill='#b8c4d7')
    for i,(style,art) in enumerate((('Editorial',''),('Record sleeve','Jade'),('Reference Deck','Crimson'),('Concert Programme',''))):
        x=23+(i%2)*498;y=76+(i//2)*166
        d.text((x,y),style,font=font('segoeuib.ttf',16),fill='#e8edf7')
        cfg=build(style,{'lcd_orientation':ORIENTATIONS[0]})
        track=dict(SAMPLE,sample_art=art)
        frame=compose(Image.new('RGB',(480,128)),cfg,{'CPU temperature':48,'GPU temperature':56},now=NOW,music=track,audio=sample_audio())
        assert frame.size==(480,128)
        out.paste(frame,(x,y+25));d.rectangle((x-1,y+24,x+480,y+153),outline='#465268',width=1)
    out.save(path,optimize=True)

if __name__=='__main__':
    directory=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'docs'
    directory.mkdir(exist_ok=True,parents=True)
    generate(directory/'preset-preview.png')
    generate_portrait(directory/'portrait-preview.png')
    generate_music(directory/'music-preview.png')
