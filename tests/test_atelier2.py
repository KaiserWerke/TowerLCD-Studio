import sys,tempfile,os,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from designer_render import layer,compose
import designer_effects as fx
from velocity_render import FrameRenderer
from designer_geometry import snap_move
from atelier2_presets import SPECS,build
from music_widgets import active_track
from nexus_music import SAMPLE

# Exact gradient endpoints, angle and alpha, plus cache identity.
g=fx.gradient((9,5),'Linear','0:#ff0000;100:#0000ff80',0,50,50,70)
assert g.getpixel((0,2))==(255,0,0,255) and g.getpixel((8,2))==(0,0,255,128)
assert fx.gradient((9,5),'Linear','0:#ff0000;100:#0000ff80',0,50,50,70) is g
a=Image.new('RGBA',(30,30),'white')
masked=fx.apply_mask(a.copy(),layer(layer_mask='Ellipse'))
assert masked.getpixel((0,0))[3]==0 and masked.getpixel((15,15))[3]==255
rev=fx.apply_mask(a.copy(),layer(layer_mask='Ellipse',mask_invert=True))
assert rev.getpixel((0,0))[3]==255 and rev.getpixel((15,15))[3]==0
im=Image.new('RGBA',(5,5),(100,150,200,255));fx.composite(im,Image.new('RGBA',(4,4),(200,100,50,255)),layer(blend_mode='Multiply'),-1,-1)
assert im.getpixel((0,0))[:3]==(78,58,39) and im.getpixel((4,4))[:3]==(100,150,200)
with tempfile.TemporaryDirectory() as t:
    f=Path(t)/'mask.png';m=Image.new('L',(20,20));m.paste(255,(10,0,20,20));m.save(f)
    a=fx.apply_mask(Image.new('RGBA',(20,20),'red'),layer(layer_mask='Image',mask_image=str(f)));assert a.getpixel((1,1))[3]==0 and a.getpixel((18,1))[3]==255
    c=dict(mode='Dashboard',layers=[layer('Image',x=0,y=0,w=20,h=20,image_path=str(f))]);r=FrameRenderer();first,_=r.update(None,c);Image.new('RGB',(20,20),'red').save(f);second,changed=r.update(None,c);assert changed and first.tobytes()!=second.tobytes()
    c=dict(mode='Dashboard',media=str(f),layers=[layer('Shape',x=0,y=0,w=30,h=30,artwork_role='Accent')]);first,_=r.update(None,c);Image.new('RGB',(20,20),'blue').save(f);second,changed=r.update(None,c);assert changed and first.tobytes()!=second.tobytes()
raw=Image.new('RGB',(480,128),'#345678')
base=dict(mode='Media + stats',layers=[layer('Shape',x=10,y=5,w=200,h=100,fill='#d0a070',blend_mode='Screen',layer_mask='Rounded',shadow_strength=50),layer('Glass',x=20,y=10,w=100,h=70,glass_style='Prism',blur=12),layer('Text',x=8,y=8,w=160,h=100,text='Text wraps\nsecond line',text_layout='Wrap',size=28,gradient_mode='Linear',rotation=12,rotation_pivot='Center')])
r=FrameRenderer()
for value in ('#345678','#902334','#345678'):
    raw=Image.new('RGB',(480,128),value);expected=compose(raw,base,{})
    got,_=r.update(raw.tobytes(),base)
    assert expected.tobytes()==got.tobytes()
assert r.surfaces.hits>0
assert snap_move((5,5,16,16),1,1,[],canvas=(480,128),grid=8)[0]==3
for n,g,b,o in SPECS:
    bg,ls=build(n);assert len(ls)>=4
    assert compose(raw,dict(mode='Media + stats' if o else 'Dashboard',background=bg,layers=ls),{},music=SAMPLE).size==(480,128)
print('Atelier II effects, image invalidation, color extraction, cached blending, typography and ten designs passed.')
from atelier2_presets import design
from display_orientation import projected,ORIENTATIONS
for n,g,b,o in SPECS:
    c=projected(dict(design(n),mode='Media + stats' if o else 'Dashboard',lcd_orientation=ORIENTATIONS[1]))
    assert c['layout_axis']=='Portrait' and all(0<=q['x'] and 0<=q['y'] and q['x']+q['w']<=128 and q['y']+q['h']<=480 for q in c['layers'])
    r=FrameRenderer();pic=Image.new('RGB',(128,480),'#506070');expected=compose(pic,c,{})
    got,_=r.update(pic.tobytes(),c,{});assert expected.tobytes()==got.tobytes()
print('All ten authored portrait variants verified.')
