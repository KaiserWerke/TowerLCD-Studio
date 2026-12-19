"""Demand-driven USB mirror, orientation and bounded recent designs."""
import sys,tempfile,time,os,io,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from home_runtime import FrameMirror,request_frame,upright_image,record_recent
from display_orientation import ORIENTATIONS,canvas_size,usb_image
from sentinel_runtime import read_json
from PIL import Image
class Clock:
    def __init__(self):self.t=0.;self.wall=time.time()
    def mono(self):return self.t
    def now(self):return self.wall+self.t
    def advance(self,n):self.t+=n
with tempfile.TemporaryDirectory() as d:
 root=Path(d);clock=Clock();m=FrameMirror(root,'test',clock.mono,clock.now)
 c=dict(mode='Dashboard',background='#ffffff',layers=[],fps=8,preset_name='Actual name',display_brightness=40)
 im=Image.new('RGB',(480,128),'red');b=io.BytesIO();im.save(b,'JPEG');payload=b.getvalue();m.frame(payload,c,'Gaming')
 assert not (root/'home-preview.json').exists()
 request_frame(root);os.utime(root/'home-preview.request',(clock.now(),clock.now()));clock.advance(.6);m.publish()
 q=read_json(root/'home-preview.json');assert q['token']=='test' and q['profile']=='Gaming' and q['fps']==8 and q['brightness']==40 and q['preset']=='Actual name'
 assert base64.b64decode(q['jpeg'])==payload
 clock.advance(.1);m.frame(payload,c,'Desktop');assert read_json(root/'home-preview.json')['profile']=='Gaming'
 clock.advance(.3);m.publish();assert read_json(root/'home-preview.json')['profile']=='Desktop'
 clock.advance(5);m.frame(payload,c,'Manual');assert read_json(root/'home-preview.json')['profile']=='Desktop'
 for o in ORIENTATIONS:
  a=Image.new('RGB',canvas_size({'lcd_orientation':o}),'#000000');a.putpixel((0,0),(255,10,20));b=usb_image(a,{'lcd_orientation':o});assert upright_image(b,o).tobytes()==a.tobytes()
 for i in range(12):assert record_recent(root,dict(c,preset_name='Design '+str(i)))
 items=read_json(root/'home-recents.json')['items'];assert len(items)==8 and items[0]['name']=='Design 11'
 record_recent(root,dict(c,preset_name='Design 11'));assert len(read_json(root/'home-recents.json')['items'])==8
 print('Demand gating and throttling, exact sent JPEG, orientation in 4 directions, recents dedupe and bounded history passed.')
