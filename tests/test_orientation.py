import sys,copy,io,tempfile,shutil,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from display_orientation import *
from designer_render import compose,layer,SENSORS
from presets import CATALOG,OVERLAYS,build
from velocity_render import FrameRenderer
from profile_rules import default_config,effective,capture
from media_pipeline import open_decoder,close_decoder,FRAME_BYTES,filters
from designer_geometry import snap_move,resize_items
from datetime import datetime,timezone
T=datetime(2026,12,17,10,28,42,tzinfo=timezone.utc)
vals=dict(zip(SENSORS,[48,12,56,64]))
from nexus_presets import SAMPLES
vals.update(SAMPLES)
history={k:[v]*60 for k,v in vals.items()}
for o in ORIENTATIONS:
    c={'lcd_orientation':o};im=Image.new('RGB',canvas_size(c));d=ImageDraw.Draw(im);d.rectangle((0,0,20,20),fill='red');d.rectangle((im.width-21,im.height-21,im.width-1,im.height-1),fill='green')
    usb=usb_image(im,c);assert usb.size==LANDSCAPE
    turns={ORIENTATIONS[0]:None,ORIENTATIONS[1]:Image.Transpose.ROTATE_270,ORIENTATIONS[2]:Image.Transpose.ROTATE_180,ORIENTATIONS[3]:Image.Transpose.ROTATE_90}
    assert (usb if turns[o] is None else usb.transpose(turns[o])).tobytes()==im.tobytes()
for name,*_ in CATALOG:
    bg,ls=build(name);mode='Media + stats' if name in OVERLAYS else 'Dashboard'
    original=dict(background=bg,layers=ls,mode=mode,layout_axis='Landscape')
    c=projected({**original,'lcd_orientation':ORIENTATIONS[1]})
    assert c['layout_axis']=='Portrait' and original['layers']==ls
    assert len(c['layers'])>=len(ls)
    assert all(0<=l['x']<128 and 0<=l['y']<480 and l['x']+l['w']<=128 and l['y']+l['h']<=480 for l in c['layers'])
    r=FrameRenderer();raw=Image.new('RGB',PORTRAIT,'#405060').tobytes()
    im,changed=r.update(raw,c,vals,history,now=T);assert changed and im.size==PORTRAIT
    assert Image.open(io.BytesIO(r.to_jpeg(75))).size==LANDSCAPE
    c['lcd_orientation']=ORIENTATIONS[3];_,changed=r.update(raw,c,vals,history,now=T);assert changed
    assert Image.open(io.BytesIO(r.to_jpeg(75))).size==LANDSCAPE
print('345 portrait layouts rendered and native JPEG transport verified for both directions.')
bg,ls=build('Performance');c={'layers':copy.deepcopy(ls),'background':bg,'mode':'Dashboard','media_x':44,'media_y':12,'layout_axis':'Landscape'}
layer_list=c['layers'];switch(c,ORIENTATIONS[1]);assert c['layers'] is layer_list
c['layers'][0]['x']=7;c['media_y']=123;port=variant(c)
switch(c,ORIENTATIONS[0]);assert c['layers']==ls and c['media_x']==44 and c['media_y']==12
switch(c,ORIENTATIONS[3]);assert variant(c)==port
design=capture(c);assert 'lcd_orientation' not in design
p=default_config();p['designs']['Gaming']=design
base={'lcd_orientation':ORIENTATIONS[0],'layout_axis':'Landscape','layers':[]}
assert projected(effective(base,p,'Gaming'))['layers']==ls
base['lcd_orientation']=ORIENTATIONS[1]
assert projected(effective(base,p,'Gaming'))['layers']==port['layers']
install_design(c,{'layers':ls,'background':bg,'mode':'Dashboard'});assert c['layers'] is layer_list and c['layout_axis']=='Portrait'
assert snap_move((10,10,30,50),24,205,[],canvas=PORTRAIT)[3]==240
l=layer('Value');resize_items([(l,0,0,100,100,24)],(0,0,100,100),128,400,canvas=PORTRAIT);assert l['h']==400 and l['w']==128
if shutil.which('ffmpeg'):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'test.png';Image.new('RGB',(50,200),'#ac3213').save(p)
        for o in ORIENTATIONS:
            c={'media':str(p),'mode':'Media','lcd_orientation':o,'fit':'Contain'};dec=open_decoder(c)
            try:raw=dec.stdout.read(FRAME_BYTES);assert len(raw)==FRAME_BYTES;assert Image.frombytes('RGB',canvas_size(c),raw).getpixel((canvas_size(c)[0]//2,canvas_size(c)[1]//2))[0]>150
            finally:close_decoder(dec)
    print('FFmpeg native and portrait media decode passed.')
print('Exact rotation, independent variant restoration, profile switching and portrait geometry passed.')
