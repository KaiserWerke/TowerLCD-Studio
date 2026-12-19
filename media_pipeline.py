"""Shared FFmpeg framing for preview and USB playback. All offsets are LCD pixels."""
import os, re, shutil, subprocess, threading, time
import external_process as external
from pathlib import Path
from startup_runtime import resolve_tool
from collections import OrderedDict
from display_orientation import canvas_size

DEFAULTS=dict(fit='Fill',rotation=0,media_zoom=100,media_x=0,media_y=0,media_mirror_x=False,media_mirror_y=False,media_resample='Pixel',media_matte='#000000',media_speed=100,brightness=100,contrast=100,saturation=100)
MEDIA_KEYS=tuple(DEFAULTS)
SIZE=(480,128)
FRAME_BYTES=480*128*3

def bounded(c,k,low,high):
    try:return max(low,min(high,int(c.get(k,DEFAULTS[k]))))
    except (ValueError,TypeError):return DEFAULTS[k]

def settings(c):return {k:c.get(k,v) for k,v in DEFAULTS.items()}

def window_size(c):
    window=next((l for l in c.get('layers',[]) if l.get('kind')=='Media window' and l.get('visible',True)),None) if c.get('mode')=='Media + stats' else None
    W,H=canvas_size(c)
    return (max(1,min(W,int(window['w']))),max(1,min(H,int(window['h'])))) if window else (W,H)

def filters(c,still=False):
    f=[];rotation=bounded(c,'rotation',0,270)
    if rotation==90:f.append('transpose=1')
    elif rotation==270:f.append('transpose=2')
    elif rotation==180:f.extend(['hflip','vflip'])
    if c.get('media_mirror_x'):f.append('hflip')
    if c.get('media_mirror_y'):f.append('vflip')
    speed=bounded(c,'media_speed',25,200);fps=max(2,min(12,int(c.get('fps',5))))
    # Keep legacy timing for 100%; setpts changes animation/video speed, not LCD refresh rate.
    if not still:
        if speed!=100:f.append(f'setpts=PTS*100/{speed}')
        f.append(f'fps={fps}')
    W,H=canvas_size(c);w,h=window_size(c);window=(w,h)!=(W,H)
    fit='Fill' if window else c.get('fit','Fill')
    flags='lanczos' if c.get('media_resample')=='Smooth' else 'neighbor'
    # Preserve the old default centered-media scaling behavior.
    if window and 'media_resample' not in c:flags='bicubic'
    fit='Fill' if fit not in ('Fill','Contain','Stretch') else fit
    # Convert first to RGB so odd dimensions and offsets are not rounded to chroma boundaries.
    f += ['format=rgb24',f'scale={w}:{h}:flags={flags}'+('' if fit=='Stretch' else ':force_original_aspect_ratio='+('increase' if fit=='Fill' else 'decrease'))]
    zoom=bounded(c,'media_zoom',25,300)
    if zoom!=100:f.append(f'scale=max(1\\,round(iw*{zoom}/100)):max(1\\,round(ih*{zoom}/100)):flags={flags}')
    # Offsets are positive right/down, in physical LCD coordinates (converted for media windows).
    x=round(bounded(c,'media_x',-W,W)*w/W);y=round(bounded(c,'media_y',-H,H)*h/H)
    matte=str(c.get('media_matte','#000000'));matte=matte if re.fullmatch(r'#[0-9a-fA-F]{6}',matte) else '#000000'
    f += [f'pad=max(iw\\,{w})+{2*abs(x)}:max(ih\\,{h})+{2*abs(y)}:(ow-iw)/2:(oh-ih)/2:color=0x{matte[1:]}',f'crop={w}:{h}:(iw-ow)/2-{x}:(ih-oh)/2-{y}']
    if (w,h)!=(W,H):f.append(f'scale={W}:{H}:flags={flags}')
    return ','.join(f)

def media_identity(path):
    try:
        st=Path(path).stat();return (st.st_mtime_ns,st.st_size,st.st_ino)
    except OSError:return None

def signature(c):
    path=c.get('media','')
    return (path,media_identity(path),c.get('mode'),c.get('fps',5),c.get('performance_mode','Adaptive'),filters(c))

def decoded_signature(c):
    path=c.get('media','')
    return (path,media_identity(path),filters(c))

def open_decoder(c):
    ff=resolve_tool('ffmpeg')
    if not ff:raise RuntimeError('FFmpeg not found on PATH')
    from PIL import Image
    try:
        with Image.open(c['media']) as im:still=getattr(im,'n_frames',1)==1
    except (OSError,ValueError):still=False
    args=[ff,'-nostdin','-v','error','-threads','1','-i',str(c['media']),'-an','-filter_threads','1','-vf',filters(c,still),'-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    flags=(0x08000000 | (0x00004000 if c.get('performance_mode')=='Gaming saver' else 0)) if os.name=='nt' else 0
    return external.popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=flags)

def close_decoder(p):
    if p is None:return
    try:
        if p.poll() is None:p.kill()
        p.wait(timeout=2)
    except (OSError,subprocess.TimeoutExpired):pass
    if p.stdout:p.stdout.close()

# Raw RGB cache, deliberately bounded. 24 MiB represents about 136 LCD-size frames.
ENGINE_CACHE_BYTES=24*1024*1024
PREVIEW_CACHE_BYTES=12*1024*1024

class FramePacer:
    """Monotonic deadlines include decode/render/send time; no catch-up bursts."""
    def __init__(self,fps,clock=time.monotonic,sleep=time.sleep):
        self.interval=1/max(1,float(fps));self.clock=clock;self.sleep=sleep;self.deadline=clock()
    def wait(self,stop=None):
        self.deadline+=self.interval;now=self.clock()
        if now>self.deadline:
            self.deadline=now
            return False if stop is None else stop.is_set()
        delay=self.deadline-now
        if stop is None:self.sleep(delay);return False
        return stop.wait(delay)

class SharedMediaCache:
    """Completed loops from previous profile sessions. Immutable frames, LRU, bounded."""
    def __init__(self,max_bytes=ENGINE_CACHE_BYTES):
        self.max_bytes=max_bytes;self.items=OrderedDict();self.size=0;self.hits=0;self.lock=threading.Lock()
    def get(self,key):
        with self.lock:
            item=self.items.pop(key,None)
            if item is not None:self.items[key]=item;self.hits+=1;return item
            return None
    def put(self,key,frames):
        size=sum(map(len,frames))
        if size>self.max_bytes:return
        with self.lock:
            old=self.items.pop(key,None)
            if old:self.size-=sum(map(len,old))
            while self.items and self.size+size>self.max_bytes:
                _,old=self.items.popitem(last=False);self.size-=sum(map(len,old))
            self.items[key]=frames;self.size+=size

class _ReadGuard:
    """One lightweight watchdog per live FFmpeg subprocess, not per frame."""
    def __init__(self,process,timeout):
        self.process=process;self.timeout=timeout;self.deadline=None;self.expired=False;self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True,name='ffmpeg-read-guard');self.thread.start()
    def run(self):
        while not self.stop.wait(min(.5,max(.02,self.timeout/4))):
            deadline=self.deadline
            if deadline is not None and time.monotonic()>=deadline:
                self.expired=True
                try:self.process.kill()
                except OSError:pass
                return
    def read(self,n):
        self.deadline=time.monotonic()+self.timeout
        try:
            result=self.process.stdout.read(n)
            if self.expired:raise RuntimeError('FFmpeg stalled while decoding a frame')
            return result
        finally:self.deadline=None
    def close(self):self.stop.set()

class DecodedLoop:
    """Decode once for short loops and stills; stream longer media with bounded RAM."""
    def __init__(self,c,max_bytes=ENGINE_CACHE_BYTES,opener=None,closer=None,shared_cache=None,read_timeout=15):
        self.c=dict(c);self.frame_bytes=3*canvas_size(c)[0]*canvas_size(c)[1];self.max_bytes=max(0,int(max_bytes));self.opener=opener or open_decoder;self.closer=closer or close_decoder
        self.stop=threading.Event();self.lock=threading.Lock();self.process=None
        self.cache=None;self.cache_bytes=0;self.decoded=0;self.replayed=0;self.opens=0;self.static=False
        self.shared_cache=shared_cache;self.shared_key=decoded_signature(c) if shared_cache is not None and media_identity(c.get('media','')) is not None else None
        self.read_timeout=read_timeout
        if self.shared_key is not None:
            found=shared_cache.get(self.shared_key)
            if found:self.cache=found;self.cache_bytes=sum(map(len,found));self.static=len(found)==1
    def cancel(self):
        self.stop.set()
        with self.lock:
            p=self.process
            if p is not None:
                try:p.kill()
                except OSError:pass
    def frames(self):
        try:
            while not self.stop.is_set():
                if self.cache is not None:
                    for raw in self.cache:
                        if self.stop.is_set():return
                        self.replayed+=1;yield raw
                    continue
                p=self.opener(self.c);self.opens+=1
                with self.lock:
                    self.process=p
                    if self.stop.is_set():
                        try:p.kill()
                        except OSError:pass
                buf=[];first=None;count=0;cached_bytes=0;can_cache=self.max_bytes>=self.frame_bytes;guard=_ReadGuard(p,self.read_timeout)
                try:
                    while not self.stop.is_set():
                        raw=guard.read(self.frame_bytes)
                        if not raw:break
                        if len(raw)!=self.frame_bytes:
                            if self.stop.is_set():return
                            raise RuntimeError('Incomplete media frame')
                        count+=1;self.decoded+=1
                        if count==1:first=raw
                        if can_cache:
                            if cached_bytes+len(raw)<=self.max_bytes:buf.append(raw);cached_bytes+=len(raw);self.cache_bytes=cached_bytes
                            else:buf.clear();cached_bytes=0;self.cache_bytes=0;can_cache=False
                        yield raw
                    if self.stop.is_set():return
                    if p.wait(timeout=3)!=0:raise RuntimeError('FFmpeg media decode failed')
                finally:
                    guard.close()
                    with self.lock:self.process=None
                    self.closer(p)
                if count==0:raise RuntimeError('No decoded frames; check the media file and FFmpeg')
                if count==1:
                    self.static=True;self.cache=(first,);self.cache_bytes=len(first)
                elif can_cache:
                    self.cache=tuple(buf);self.cache_bytes=cached_bytes
                if self.cache and self.shared_key is not None and decoded_signature(self.c)==self.shared_key:self.shared_cache.put(self.shared_key,self.cache)
                # If a long movie exceeded the budget, no prefix is retained;
                # at EOF it restarts streaming instead of using unbounded memory.
        finally:self.cancel()

class Preview:
    """Independent paced decoder; never blocks Qt. Suspended on non-preview pages."""
    def __init__(self):
        self.worker=None;self.key=None;self.retry_after=0;self.shared_cache=SharedMediaCache(PREVIEW_CACHE_BYTES)
    @property
    def raw(self):return self.worker.raw if self.worker else None
    @property
    def error(self):return self.worker.error if self.worker else ''
    def update(self,c,key=None):
        key=(signature(c) if key is None else key) if c.get('mode')!='Dashboard' and c.get('media') else None
        if key==self.key:
            if not self.error or time.monotonic()<self.retry_after:return
        self.close(release_cache=False);self.key=key
        if key is None:return
        worker=_Worker(dict(c),self);self.worker=worker;self.retry_after=time.monotonic()+5;worker.thread.start()
    def close(self,release_cache=True):
        worker=self.worker;self.worker=None;self.key=None
        if worker:worker.cancel()
        if release_cache:self.shared_cache=SharedMediaCache(PREVIEW_CACHE_BYTES)

class _Worker:
    def __init__(self,c,parent):
        self.c=c;self.parent=parent;self.raw=None;self.error=''
        adaptive=c.get('performance_mode','Adaptive')!='Compatibility';self.loop=DecodedLoop(c,PREVIEW_CACHE_BYTES if adaptive else 0,shared_cache=parent.shared_cache if adaptive else None)
        self.thread=threading.Thread(target=self.run,daemon=True)
    def cancel(self):self.loop.cancel()
    def run(self):
        stream=self.loop.frames();pacer=FramePacer(max(2,min(12,int(self.c.get('fps',5)))))
        # Capture and publish only when this worker is still the active decoder.
        try:
            for raw in stream:
                if self.loop.stop.is_set() or self.parent.worker is not self:return
                self.raw=raw
                if self.loop.static:return
                if pacer.wait(self.loop.stop):return
        except Exception as e:
            if self.parent.worker is self:self.error=str(e)
        finally:stream.close()
