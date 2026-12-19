"""Demand-driven last transmitted LCD frame and bounded recent manual designs.
No screen scraping, no added USB connection, and no extra render/encode."""
import base64,copy,hashlib,json,time,os
from pathlib import Path
from sentinel_runtime import safe_json,read_json
from display_orientation import orientation,ORIENTATIONS,canvas_size
from profile_rules import capture
from PIL import Image

class FrameMirror:
    def __init__(self,root,token='',clock=time.monotonic,wall=time.time):
        self.root=Path(root);self.token=token;self.clock=clock;self.wall=wall;self.last=-10.;self.next_check=-10.;self.demand=False
        self.previous=None;self.target='physical';self.frame_id=None;self.encoded=None;self.published=None
    def set_target(self,target):
        self.target=target;self.invalidate()
    def invalidate(self):
        self.previous=None;self.frame_id=None;self.encoded=None;self.published=None;self.last=-10.
    def requested(self):
        now=self.clock()
        if now>=self.next_check:
            self.next_check=now+.5
            try:self.demand=0<=self.wall()-(self.root/'home-preview.request').stat().st_mtime<3.5
            except OSError:self.demand=False
        return self.demand
    def frame(self,payload,c,name,force=False):
        # Keep only the already encoded payload. No decoding/encoding in engine.
        if c.get('mode')=='Music':preset=c.get('music_style','Music')
        elif name.startswith('Slide '):preset=name
        else:preset=c.get('preset_name') or (Path(c['media']).name if c.get('media') and c.get('mode')!='Dashboard' else 'Custom dashboard')
        if self.previous is None or payload!=self.previous[0]:
            self.frame_id=hashlib.blake2b(payload,digest_size=16).hexdigest();self.encoded=None
        self.previous=(payload,dict(frame_id=self.frame_id,output_target=self.target,logical_size=list(canvas_size(c)),orientation=orientation(c),profile=name,preset=preset,fps=c.get('fps',5),brightness=c.get('display_brightness',100),mode=c.get('mode',''),sent_at=self.wall()))
        self.publish(force)
    def publish(self,force=False):
        if self.previous is None or not self.requested():return
        now=self.clock()
        if not force and now-self.last<.25:return
        payload,meta=self.previous
        # No duplicate write between successful transmissions. The unchanged
        # one-second USB refresh still advances sent_at and preview freshness.
        if not force and self.published is meta:return
        if self.encoded is None:self.encoded=base64.b64encode(payload).decode('ascii')
        if safe_json(self.root/'home-preview.json',dict(**meta,token=self.token,pid=os.getpid(),updated=self.wall(),jpeg=self.encoded)):
            self.last=now;self.published=meta

def photo_stamp(frame):
    # Stable across identical JPEG resends, but orientation changes must redraw.
    # Old worker metadata remains readable during migration.
    return (frame.get('token'),frame.get('output_target'),frame.get('orientation'),frame.get('frame_id',frame.get('updated')))

def request_frame(root):
    try:(Path(root)/'home-preview.request').touch()
    except OSError:pass

def upright_image(im,o):
    # Reverse the existing USB transport orientation.
    r={ORIENTATIONS[1]:Image.Transpose.ROTATE_270,ORIENTATIONS[2]:Image.Transpose.ROTATE_180,ORIENTATIONS[3]:Image.Transpose.ROTATE_90}.get(o)
    return im.transpose(r) if r is not None else im

def record_recent(root,c):
    """Manual applies only. Bounded metadata snapshots, not media files."""
    from preset_index import record_use
    record_use(root,c)
    design=capture(c);design['preset_name']=c.get('preset_name') or (Path(c.get('media','')).name if c.get('mode')!='Dashboard' and c.get('media') else 'Custom dashboard')
    raw=json.dumps(design,sort_keys=True,separators=(',',':'))
    if len(raw)>1_000_000:return False
    ident=hashlib.sha256(raw.encode()).hexdigest();p=Path(root)/'home-recents.json';d=read_json(p,{}) or {};items=d.get('items',[])
    items=[x for x in items if isinstance(x,dict) and x.get('id')!=ident]
    return safe_json(p,dict(items=[dict(id=ident,name=design['preset_name'],saved=time.time(),design=design)]+items[:7]))
