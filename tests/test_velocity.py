"""Deterministic regression and scheduling tests. Run from TowerLCD with python tests/test_velocity.py."""
import sys,os,math,tempfile,time,itertools,json
from pathlib import Path
from datetime import datetime,timezone,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageChops
from designer_render import compose,layer,SENSORS,SIZE
from presets import CATALOG,OVERLAYS,build
from velocity_render import FrameRenderer,needs_sensors
from velocity_runtime import ConfigReader,should_send,effective_playback
from media_pipeline import DecodedLoop,FramePacer,FRAME_BYTES

T0=datetime(2026,12,17,15,28,42,tzinfo=timezone.utc)
A=Image.new('RGB',SIZE,'#234568').tobytes()
B=Image.new('RGB',SIZE,'#9a4637').tobytes()
S1=dict(zip(SENSORS,[43,12,56,64]));S2=dict(zip(SENSORS,[48,64,65,99]))
from nexus_presets import SAMPLES
from sensor_data import infer_unit
S1.update(SAMPLES);S2.update({k:v*.8 for k,v in SAMPLES.items()})
H1={k:[max(0,v*(.75+.25*math.sin(i*.3+j))) for i in range(60)] for j,(k,v) in enumerate(S1.items())}
H2={k:v[1:]+[S2[k]] for k,v in H1.items()}
U={k:infer_unit(k) for k in S1}
def check_catalog():
    assert len(CATALOG)==345
    for name,*_ in CATALOG:
        bg,ls=build(name);mode='Media + stats' if name in OVERLAYS else 'Dashboard'
        c=dict(mode=mode,background=bg,layers=ls);r=FrameRenderer()
        for raw,vals,hist,now in [(A,S1,H1,T0),(A,S1,H1,T0),(B,S1,H1,T0),(B,S2,H2,T0+timedelta(seconds=31,microseconds=213000)),(B,S2,H2,T0+timedelta(seconds=31,microseconds=213000))]:
            source=Image.frombytes('RGB',SIZE,raw)
            expected=compose(source,c,vals,hist,U,now)
            got,_=r.update(raw,c,vals,hist,U,now)
            assert expected.tobytes()==got.tobytes(),name
        assert r.reused>=2
        assert r.surfaces.bytes<=r.surfaces.max_bytes
    print('345 catalog designs: cached and uncached pixels match across five scenarios each.')

def check_edits():
    c=dict(mode='Dashboard',background='#101010',layers=[layer('Clock text',clock_format='%H:%M',size=22)])
    r=FrameRenderer()
    for i in range(10):
        r.update(None,c,S1,H1,U,T0+timedelta(seconds=i/10))
        r.to_jpeg(65)
    assert r.composed==1 and r.encoded==1 and r.reused==9
    c['layers'][0]['color']='#fa1414'
    _,changed=r.update(None,c,S1,H1,U,T0);assert changed;r.to_jpeg(65)
    r.to_jpeg(85);assert r.encoded==3
    r.update(None,c,S1,H1,U,T0+timedelta(minutes=1));assert r.composed==3
    assert not needs_sensors(c)
    c['layers'].append(layer('Value',sensor=SENSORS[0]));assert needs_sensors(c)
    r.update(None,c,S1,H1,U,T0);before=r.composed;r.update(None,c,S2,H2,U,T0);assert r.composed==before+1
    c['mode']='Media';r.update(A,c,S1,H1,U,T0);before=r.composed;r.update(A,c,S2,H2,U,T0+timedelta(minutes=1));assert r.composed==before
    r.update(B,c,S2,H2,U,T0);assert r.composed==before+1
    c['brightness']=55;r.update(B,c,S2,H2,U,T0);assert r.composed==before+2
    print('Live edits, image changes, sensor updates, minute boundary and JPEG quality invalidation passed.')

class FakeTime:
    def __init__(self):self.t=0
    def __call__(self):return self.t
    def sleep(self,n):self.t+=n

def check_policy():
    t=FakeTime();p=FramePacer(5,t,t.sleep)
    stamps=[]
    for _ in range(10):stamps.append(t());t.sleep(.03);p.wait()
    assert abs(t()-2)<1e-8
    t.sleep(1);p.wait();after=t();p.wait();assert abs(t()-after-.2)<1e-8
    assert should_send(True,True,0,.2)
    assert should_send(False,True,None,0)
    assert not should_send(False,True,0,.8)
    assert should_send(False,True,0,1)
    assert should_send(False,False,0,.2)
    assert effective_playback({'fps':12,'performance_mode':'Gaming saver'},'Gaming')['fps']==5
    assert effective_playback({'fps':12,'performance_mode':'Gaming saver'},'Cinema')['fps']==12
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'settings.json';p.write_text('{"fps":5}')
        clock=FakeTime();r=ConfigReader(p,clock=clock);x=r.read()
        for i in range(100):clock.sleep(.01);assert r.read() is x
        assert r.reads==1
        p.write_text('{"fps":12}');clock.sleep(.3);assert r.read()['fps']==12 and r.reads==2
    print('Deadline pacing, resend policy, profile FPS cap, cached config invalidation passed.')

class FakeProcess:
    def __init__(self,frames):
        import io
        self.stdout=io.BytesIO(b''.join(frames));self.killed=False
    def wait(self,timeout=None):return 0
    def kill(self):self.killed=True
    def poll(self):return 0

def check_loop():
    def opener(c):return FakeProcess([A,B])
    for budget,count,opens in [(FRAME_BYTES*2,10,1),(FRAME_BYTES,10,5),(0,10,5)]:
        loop=DecodedLoop({},budget,opener,lambda p:p.stdout.close());gen=loop.frames()
        assert list(itertools.islice(gen,count))==[A,B]*5
        assert loop.opens==opens and loop.cache_bytes<=max(budget,FRAME_BYTES);gen.close()
    loop=DecodedLoop({},0,lambda c:FakeProcess([A]),lambda p:p.stdout.close());gen=loop.frames()
    assert list(itertools.islice(gen,10))==[A]*10 and loop.static and loop.opens==1;gen.close()
    loop=DecodedLoop({},FRAME_BYTES,lambda c:FakeProcess([]),lambda p:p.stdout.close());gen=loop.frames()
    try:next(gen);raise AssertionError('expected empty media error')
    except RuntimeError:pass
    print('Short loops, long streamed loops, compatibility, still image and empty-media behavior passed.')

def check_ffmpeg():
    import shutil
    if not shutil.which('ffmpeg'):print('FFmpeg test skipped: not installed');return
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'two.gif';Image.new('RGB',(100,60),'red').save(p,save_all=True,append_images=[Image.new('RGB',(100,60),'blue')],duration=200,loop=0)
        c=dict(media=str(p),mode='Media',fps=5,fit='Contain')
        loop=DecodedLoop(c);gen=loop.frames();frames=list(itertools.islice(gen,8));gen.close()
        assert len(set(frames))==2 and frames[:2]*4==frames and loop.opens==1 and loop.decoded==2
        p=Path(td)/'still.png';Image.new('RGB',(100,60),'green').save(p)
        loop=DecodedLoop(dict(c,media=str(p)));gen=loop.frames();frames=list(itertools.islice(gen,4));gen.close()
        assert len(set(frames))==1 and loop.static and loop.opens==1
    print('Real FFmpeg: two-frame GIF loops and still PNG decode once and replay correctly.')

if __name__=='__main__':
    check_catalog();check_edits();check_policy();check_loop();check_ffmpeg()
