"""Temporary preset override, owned by the existing LCD worker."""
import io,time,uuid,logging
from pathlib import Path
from PIL import Image,ImageDraw
from sentinel_runtime import atomic_json,safe_json,read_json
from media_pipeline import Preview,settings
from display_orientation import canvas_size,orientation,install_design
from velocity_render import FrameRenderer,needs_sensors
from music_widgets import KINDS,active_track
import spectrum as sp
from display_devices import heartbeat,delivered,read_target,output_scene,target_size,PHYSICAL
SECONDS=5.0

def request(root,design,current,name):
    # A copy is essential: install_design normally edits the live layer list.
    c=dict(settings(current),lcd_orientation=orientation(current),media=current.get('media',''),
           fps=current.get('fps',5),quality=current.get('quality',65),layers=[],display_size=list(target_size(read_target(root))),layout_policy=current.get('layout_policy','Responsive'))
    install_design(c,design)
    c.pop('axis_variants',None)
    item=dict(token=uuid.uuid4().hex,created=time.time(),name=name,scene=c)
    atomic_json(Path(root)/'try-lcd.json',item)
    return item['token']

def cancel(root):
    atomic_json(Path(root)/'try-lcd.json',dict(token=uuid.uuid4().hex,created=time.time(),cancel=True))

def placeholder(c):
    w,h=canvas_size(c);im=Image.new('RGB',(w,h));d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/h;d.line((0,y,w,y),fill=(int(36+113*t),int(42+42*t),int(110+45*t)))
    r=min(w,h)//6
    d.ellipse((w//2-r,h//2-r,w//2+r,h//2+r),fill='#ffdaa6')
    d.polygon([(0,h),(0,h*.68),(w*.26,h*.43),(w*.59,h*.8),(w*.84,h*.56),(w,h*.7),(w,h)],fill='#263552')
    return im.tobytes()

class Trial:
    def __init__(self,root,clock=time.monotonic,wall=time.time,sleep=time.sleep,observer=None):
        self.path=Path(root)/'try-lcd.json';self.status=Path(root)/'try-status.json'
        self.clock=clock;self.wall=wall;self.sleep=sleep;self.last_check=-1;self.stamp=None
        self.observer=observer;self.last_payload=None;self.last_scene={};self.last_name='';self.last_token=(read_json(self.status,{}) or {}).get('token')
    def poll(self):
        now=self.clock()
        if now-self.last_check<.08:return None
        self.last_check=now
        try:
            st=self.path.stat();stamp=(st.st_mtime_ns,st.st_size,st.st_ino)
        except OSError:return None
        if stamp==self.stamp:return None
        q=read_json(self.path)
        if not q:return None
        self.stamp=stamp
        if q.get('token')==self.last_token or not -1<=self.wall()-q.get('created',0)<10:return None
        self.last_token=q['token'];return q
    def report(self,q,state,**extra):
        safe_json(self.status,dict(token=q['token'],state=state,updated=self.wall(),**extra))
    def show(self,q,lcd,monitor,health=None,base=None,changed=lambda:False):
        """Borrow the current HID handle. Leave the original decoder and scene intact."""
        if q.get('cancel'):return 0
        start=self.clock();prior=getattr(monitor,'active',True);original=self.last_payload
        touched=False;transport_failed=False;decoder=Preview();lastbeat=getattr(lcd,'last_heartbeat',start) if self.clock is time.monotonic else start;end=None
        try:
            while True:
                if q.get('cancel'):break
                self.report(q,'Preparing')
                c=output_scene(q['scene'],getattr(lcd,'output_target',PHYSICAL));renderer=FrameRenderer();deadline=None;lastsend=None
                ctx=c.get('music_context') or (base or {}).get('music_track')
                if not ctx and any(l.get('kind') in KINDS for l in c.get('layers',[])):
                    ctx=read_json(self.path.parent/'music-status.json',{}) or {}
                    if self.wall()-ctx.get('updated',0)>12 or not active_track(ctx):
                        from nexus_music import SAMPLE
                        ctx=SAMPLE
                monitor.set_active(prior or needs_sensors(c))
                fallback=False;raw=None;ready=self.clock()
                if c['mode']!='Dashboard':
                    if not Path(c.get('media','')).is_file() and base:
                        candidate=base.get('media') or base.get('music_track',{}).get('art','')
                        if Path(candidate).is_file():c={**c,'media':candidate}
                    if Path(c.get('media','')).is_file():decoder.update(c)
                    else:fallback=True;raw=placeholder(c)
                next_frame=ready;replacement=None
                while True:
                    now=self.clock()
                    if deadline is not None and now>=deadline:break
                    replacement=self.poll()
                    if replacement or changed():break
                    if health:health.pulse('Trying preset')
                    if now-lastbeat>=1.5:
                        if health:health.pulse('Output heartbeat' if getattr(lcd,'output_target',PHYSICAL)!=PHYSICAL else 'USB heartbeat')
                        try:heartbeat(lcd);lastbeat=now
                        except Exception:transport_failed=True;raise
                    if now>=next_frame:
                        if decoder.worker:
                            raw=decoder.raw
                            if raw is None and (decoder.error or now-ready>1.2):
                                decoder.close();raw=placeholder(c);fallback=True
                            if raw is None:
                                self.sleep(.03);continue
                        readings,history,units=monitor.snapshot
                        if sp.needs_audio(c):sp.preview_request(self.path.parent)
                        _,dirty=renderer.update(raw,c,readings,history,units,music=ctx,audio=sp.read_status(self.path.parent) if sp.needs_audio(c) else None)
                        if dirty or lastsend is None or now-lastsend>=1:
                            payload=renderer.to_jpeg(c.get('quality',65))
                            if deadline is not None and self.clock()>=deadline:break
                            if health:health.pulse('Sending frame')
                            try:touched=True;lcd.send_jpeg(payload,log_frame=False);lastsend=self.clock()
                            except Exception:transport_failed=True;raise
                            if self.observer:self.observer(payload,c,'Try · '+q.get('name','Preset'))
                            if health:delivered(health,lcd)
                            if deadline is None:
                                deadline=lastsend+SECONDS
                                self.report(q,'Showing',until=self.wall()+SECONDS,fallback=fallback)
                        next_frame=now+1/max(2,min(12,c.get('fps',5)))
                    self.sleep(max(.001,min(.05,next_frame-self.clock(),deadline-self.clock() if deadline else .05)))
                decoder.close()
                if not replacement:break
                q=replacement
        except Exception as exc:
            self.report(q,'Failed',error=str(exc)[:180]);raise
        finally:
            decoder.close();monitor.set_active(prior)
            if touched and not transport_failed:
                # Paused with no previous frame (e.g. a fresh sign-in) clears to black.
                if original is None:
                    out=io.BytesIO();Image.new('RGB',target_size(getattr(lcd,'output_target',PHYSICAL))).save(out,'JPEG');original=out.getvalue()
                try:
                    if health:health.pulse('Sending frame')
                    lcd.send_jpeg(original,log_frame=False)
                    if self.observer:self.observer(original,self.last_scene,self.last_name or 'Restored display',force=True)
                    if health:delivered(health,lcd)
                except Exception as exc:
                    self.report(q,'Failed',error=str(exc)[:180]);raise
        self.report(q,'Finished')
        return self.clock()-start
