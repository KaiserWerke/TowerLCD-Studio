"""Playback policy, settings polling, and lightweight local performance telemetry."""
import json
import time
from pathlib import Path

MODES=('Adaptive','Gaming saver','Compatibility')
def effective_playback(c,name):
    cfg=dict(c);fps=max(2,min(12,int(cfg.get('fps',5))))
    policy=cfg.get('performance_mode','Adaptive')
    if policy not in MODES:policy='Adaptive'
    cfg['performance_mode']=policy
    cfg['fps']=min(fps,5) if name=='Gaming' and policy=='Gaming saver' and not cfg.get('profile_fps_override') else fps
    return cfg

class ConfigReader:
    """Parse only on a file identity change; limit metadata polling to 4 Hz."""
    def __init__(self,path,interval=.25,clock=time.monotonic):
        self.path=Path(path);self.interval=interval;self.clock=clock;self.next=-float('inf')
        self.stamp=object();self.value={};self.reads=0
    def read(self):
        now=self.clock()
        if now<self.next:return self.value
        self.next=now+self.interval
        try:
            st=self.path.stat();stamp=(st.st_mtime_ns,st.st_size,st.st_ino)
        except FileNotFoundError:stamp=None
        if stamp!=self.stamp:
            try:
                val=json.loads(self.path.read_text(encoding='utf-8')) if stamp is not None else {}
                if not isinstance(val,dict):raise ValueError('Settings must be a JSON object')
            except (OSError,ValueError):
                self.next=-float('inf');raise
            self.stamp=stamp;self.value=val;self.reads+=1
        return self.value

class PerformanceStats:
    """A small atomic local file, sampled at most every two seconds."""
    def __init__(self,root,process=None,clock=time.monotonic):
        self.path=Path(root)/'performance.json';self.process=process;self.clock=clock
        self.last=clock();self.previous=(0,0,0,0,0);self.last_status=None;self.timings=None
        if process:
            try:process.cpu_percent(None)
            except Exception:pass
    def report(self,name,c,renderer,sent,decoder=None,status='Playing',force=False):
        now=self.clock();dt=now-self.last
        if not force and dt<2:return
        if dt<=0:dt=.001
        totals=(renderer.composed,renderer.reused,renderer.encoded,sent,decoder.decoded if decoder else 0) if renderer else (0,0,0,0,0)
        rates=[round(max(0,a-b)/dt,2) for a,b in zip(totals,self.previous)]
        data=dict(updated=time.time(),status=status,profile=name,mode=c.get('mode',''),policy=c.get('performance_mode','Adaptive'),
                  target_fps=c.get('fps',0),render_fps=rates[0],reused_fps=rates[1],jpeg_fps=rates[2],usb_fps=rates[3],decoded_fps=rates[4],
                  composed=totals[0],reused=totals[1],encoded=totals[2],sent=totals[3],
                  cached_media_mb=round((decoder.cache_bytes if decoder else 0)/2**20,2),
                  layer_cache_mb=round((renderer.surfaces.bytes if renderer else 0)/2**20,2),
                  layer_cache_hits=(renderer.layer_hits+renderer.surfaces.hits if renderer else 0),
                  decoder_starts=decoder.opens if decoder else 0)
        cache=getattr(renderer,'native_jpegs',None)
        data.update(native_jpeg_cache_mb=round(cache.bytes/2**20,2) if cache else 0,
                    native_jpeg_cache_hits=cache.hits if cache else 0)
        if renderer and self.timings:data.update(self.timings.metrics())
        if self.process:
            try:data.update(engine_cpu=round(self.process.cpu_percent(None),2),engine_rss_mb=round(self.process.memory_info().rss/2**20,1))
            except Exception:pass
        try:
            from sentinel_runtime import atomic_json
            atomic_json(self.path,data)
        except OSError:pass
        self.last=now;self.previous=totals;self.last_status=status

def should_send(changed,adaptive,last_send,now):
    # Retain the existing proven-v0.9.6 one-second still-image resend behavior,
    # plus the normal separate hardware heartbeat. Never skip changed content.
    return not adaptive or changed or last_send is None or now-last_send>=1.0-1e-6
