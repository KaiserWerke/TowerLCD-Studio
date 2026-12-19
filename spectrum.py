"""WASAPI output-loopback analysis. No microphone, audio recording, or network."""
import math,time,threading,os,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageColor

KINDS=('Spectrum bars','Spectrum circle','Audio waveform','Audio VU','Audio peak')
DEFAULTS=dict(audio_gain=100,audio_low=40,audio_high=16000,audio_smoothing=55,audio_bands=32,audio_style='Solid',audio_idle='Track',audio_peak_hold=True,audio_channel='Stereo')
FREQS=tuple(round(30*(20000/30)**((i+.5)/80),1) for i in range(80))
EMPTY=dict(state='Idle',bands=[0.]*80,smooth=[0.]*80,wave=[0.]*96,rms=[0.,0.],peak=[0.,0.],hold=[0.,0.],active=False)
def analyzer(samples,rate,prev=None):
    """Input is a normalized frames × channels ndarray; no FFT dependency on render path."""
    import numpy as np
    prev=prev or EMPTY
    if not len(samples):return dict(EMPTY)
    if samples.ndim==1:samples=samples[:,None]
    samples=samples.astype(np.float32,copy=False)
    rms=np.sqrt(np.mean(samples*samples,axis=0));peak=np.max(np.abs(samples),axis=0)
    stereo=lambda v:[round(float(v[0]),4),round(float(v[min(1,len(v)-1)]),4)]
    # Sum channel powers, avoiding phase-cancelled stereo FFTs.
    n=len(samples);win=np.hanning(n);amp=np.abs(np.fft.rfft(samples*win[:,None],axis=0))*2/max(1,win.sum());amp=np.max(amp,axis=1);ff=np.fft.rfftfreq(n,1/rate)
    edges=np.geomspace(30,min(20000,rate/2),81);bands=[]
    for i in range(80):
        lo,hi=np.searchsorted(ff,edges[i:i+2]);v=float(np.max(amp[lo:hi])) if hi>lo else float(amp[min(len(amp)-1,lo)])
        # Map -60 dBFS..0 dBFS to [0,1] and reject near-silence.
        bands.append(round(max(0,min(1,(20*math.log10(max(v,1e-8))+60)/60)),4))
    smooth=[round(.82*p+.18*v,4) for p,v in zip(prev.get('smooth',EMPTY['smooth']),bands)]
    mono=samples[:,0] if samples.shape[1]==1 else samples.mean(axis=1)
    wave=[round(float(v),4) for v in mono[np.linspace(0,n-1,96).astype(int)]]
    hold=[round(max(float(v),p*.88),4) for v,p in zip(stereo(peak),prev.get('hold',EMPTY['hold']))]
    active=bool(np.max(peak)>.001)
    if not active:bands=[0.]*80;wave=[0.]*96
    return dict(state='Live' if active else 'Silent',bands=bands,smooth=smooth,wave=wave,rms=stereo(rms),peak=stereo(peak),hold=hold,active=active)

def needs_audio(c):
    return any(l.get('visible',True) and l.get('kind') in KINDS for l in c.get('layers',[])) and c.get('mode')!='Media'
def read_status(root):
    from sentinel_runtime import read_json
    q=read_json(Path(root)/'audio-status.json',{}) or {}
    if abs(time.time()-q.get('updated',0))>3:return dict(EMPTY,state='Waiting for engine')
    return q
_last_request=0.
def preview_request(root):
    global _last_request
    if time.monotonic()-_last_request<.65:return
    _last_request=time.monotonic()
    try:Path(root,'audio-preview.request').touch()
    except OSError:pass

class AudioMonitor:
    """Single producer, capture only with explicit enable + an active LCD or preview use."""
    def __init__(self,root):
        self.root=Path(root);self.stop=threading.Event();self.requested=False;self.snapshot=EMPTY;self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def set_active(self,v):self.requested=bool(v)
    def enabled(self):
        from sentinel_runtime import read_json
        enabled=bool((read_json(self.root/'audio-settings.json',{}) or {}).get('enabled',False))
        try:preview=time.time()-(self.root/'audio-preview.request').stat().st_mtime<3
        except OSError:preview=False
        return enabled and (self.requested or preview)
    def publish(self,q):
        from sentinel_runtime import safe_json
        self.snapshot=q
        safe_json(self.root/'audio-status.json',{**q,'updated':time.time()})
    def run(self):
        last_idle=0
        while not self.stop.is_set():
            if not self.enabled():
                if time.monotonic()-last_idle>1:self.publish(dict(EMPTY,state='Disabled / inactive'));last_idle=time.monotonic()
                self.stop.wait(.5);continue
            p=stream=None
            try:
                import numpy as np
                import pyaudiowpatch as pa
                p=pa.PyAudio()
                info=p.get_default_wasapi_loopback()
                if not info.get('isLoopbackDevice'):raise RuntimeError('No WASAPI output loopback device')
                rate=int(info['defaultSampleRate']);channels=int(info['maxInputChannels'])
                if channels<1:raise RuntimeError('Output loopback has no channels')
                # Callback only stores a few recent buffers; no audio goes to disk.
                from collections import deque
                buffers=deque(maxlen=8);lock=threading.Lock();last_data=time.monotonic()
                def callback(data,count,ti,status):
                    with lock:buffers.append(data)
                    return (None,pa.paContinue)
                stream=p.open(format=pa.paInt16,channels=channels,rate=rate,input=True,input_device_index=int(info['index']),frames_per_buffer=1024,stream_callback=callback)
                last_status=last_check=time.monotonic();prev=EMPTY;device=info['name'];self.publish(dict(EMPTY,state='Listening',device=device))
                while not self.stop.is_set() and stream.is_active():
                    now=time.monotonic()
                    if now-last_check>.6:
                        last_check=now
                        if not self.enabled():break
                    with lock:data=list(buffers);buffers.clear()
                    if data:
                        # Consume latest chunks and retain no unbounded history.
                        a=np.frombuffer(b''.join(data),dtype=np.int16);a=a[:len(a)//channels*channels].reshape(-1,channels).astype(np.float32)/32768
                        if len(a)>256:prev=analyzer(a,rate,prev);last_data=now
                    elif now-last_data>.35:prev=dict(EMPTY,state='Silent')
                    self.snapshot={**prev,'device':device}
                    if now-last_status>.2:self.publish(self.snapshot);last_status=now
                    self.stop.wait(.075)
                # Reopen after changing the default output; limit a failed retry.
                if self.enabled():self.stop.wait(.5)
            except Exception as exc:
                self.publish(dict(EMPTY,state='Unavailable',detail=str(exc)[:220]));self.stop.wait(3)
            finally:
                if stream is not None:
                    try:stream.stop_stream();stream.close()
                    except Exception:pass
                if p is not None:
                    try:p.terminate()
                    except Exception:pass
    def close(self):self.stop.set();self.thread.join(2)

def sample_audio():
    return {**EMPTY,'state':'Sample','active':True,'bands':[round(.78*math.exp(-i/80)*(.64+.36*math.sin(i*.56)**2),3) for i in range(80)],'smooth':[.48]*80,'wave':[.56*math.sin(i*.29)*(.7+.3*math.cos(i*.09)) for i in range(96)],'rms':[.53,.4],'peak':[.79,.66],'hold':[.87,.81]}
def dependency(l,a):
    if not a or not a.get('active'):return ()
    return tuple(tuple(float(v) for v in a.get(k,[])) for k in ('bands','smooth','wave','rms','peak','hold'))
def levels(l,a):
    raw=a.get('bands',EMPTY['bands']);smooth=a.get('smooth',raw);sm=l['audio_smoothing']/100;gain=l['audio_gain']/100
    pairs=[max(0,min(1,(v*(1-sm)+s*sm)*gain)) for i,(v,s) in enumerate(zip(raw,smooth)) if l['audio_low']<=FREQS[i]<=max(l['audio_low']+1,l['audio_high'])]
    if not pairs:pairs=[0.]
    n=max(4,min(l['audio_bands'],96))
    return [max(pairs[min(len(pairs)-1,j*len(pairs)//n):max(min(len(pairs),(j+1)*len(pairs)//n),min(len(pairs)-1,j*len(pairs)//n)+1)],default=0) for j in range(n)]
def draw(l,a,w,h):
    a=a or EMPTY;k=l['kind'];im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im);col=l['color'];track=l['track'];end=l['end_color'];gain=l['audio_gain']/100
    if not a.get('active') and l['audio_idle']=='Hide':return im
    if not a.get('active'):a=EMPTY
    def tint(f):
        if l['audio_style']!='Gradient':return col
        return tuple(round(x+(y-x)*f) for x,y in zip(ImageColor.getrgb(col)[:3],ImageColor.getrgb(end)[:3]))
    if k in ('Spectrum bars','Spectrum circle'):
        vs=levels(l,a);n=len(vs)
        if k=='Spectrum bars':
            step=w/n
            for i,v in enumerate(vs):
                x0=int(i*step);x1=max(x0,int((i+1)*step)-2);d.rectangle((x0,0,x1,h-1),fill=track)
                if v>0:
                    if l['audio_style']=='Segments':
                        for j in range(int(v*max(1,h//4))):d.rectangle((x0,h-(j+1)*4,x1,h-j*4-2),fill=tint(v))
                    else:d.rectangle((x0,max(0,h-round(v*h)),x1,h-1),fill=tint(v))
        else:
            cx,cy=(w-1)/2,(h-1)/2;r=max(1,min(w,h)/2-3);inner=r*.46
            for i,v in enumerate(vs):
                t=i*math.tau/n-math.pi/2;ux,uy=math.cos(t),math.sin(t);d.line((cx+inner*ux,cy+inner*uy,cx+r*ux,cy+r*uy),fill=track,width=max(1,l['thickness']))
                if v:d.line((cx+inner*ux,cy+inner*uy,cx+(inner+(r-inner)*v)*ux,cy+(inner+(r-inner)*v)*uy),fill=tint(v),width=max(1,l['thickness']))
    elif k=='Audio waveform':
        wave=a.get('wave',EMPTY['wave']);d.line((0,h//2,w-1,h//2),fill=track,width=1)
        if len(wave)>1:d.line([(i*(w-1)/(len(wave)-1),(h-1)/2*(1-max(-1,min(1,s*gain)))) for i,s in enumerate(wave)],fill=col,width=max(1,min(5,l['thickness'])))
    else:
        values=a.get('rms' if k=='Audio VU' else 'peak',[0.,0.]);hold=a.get('hold',[0.,0.]);indices=[0,1] if l['audio_channel']=='Stereo' else [0 if l['audio_channel']=='Left' else 1];barh=max(1,h//len(indices))
        for j,i in enumerate(indices):
            # dB mapping emphasizes musical dynamic range rather than raw amplitude.
            v=max(0,min(1,(20*math.log10(max(float(values[i])*gain,1e-8))+48)/48));p=max(0,min(1,(20*math.log10(max(float(hold[i])*gain,1e-8))+48)/48))
            y=j*barh;bottom=min(h-1,y+barh-2 if barh>2 else y+barh-1)
            d.rectangle((0,y,w-1,bottom),fill=track)
            for q in range(max(1,min(30,w//3))):
                x=int(q*w/max(1,min(30,w//3)));xx=int((q+1)*w/max(1,min(30,w//3)))-2
                if q/max(1,min(30,w//3))<v:d.rectangle((x,y,max(x,xx),bottom),fill=tint(q/max(1,min(30,w//3))))
            if l['audio_peak_hold'] and p:d.line((min(w-1,round(p*(w-1))),y,min(w-1,round(p*(w-1))),bottom),fill=end,width=1)
    return im
