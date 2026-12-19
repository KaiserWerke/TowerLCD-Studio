"""Native JPEG fidelity, bounded repeated-loop caching and connection recovery."""
import io,os,sys,time,tempfile,types
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from display_orientation import ORIENTATIONS,canvas_size,projected
from velocity_render import FrameRenderer,NativeJpegCache,NATIVE_JPEG_CACHE_BYTES
from media_pipeline import DecodedLoop
from test_velocity import FakeTime,FakeProcess
from display_devices import PHYSICAL,VIRTUAL,make_device,write_target
from sentinel_runtime import HealthReporter,atomic_json,read_json
from velocity_runtime import PerformanceStats
from home_runtime import FrameMirror,request_frame,photo_stamp
from lcd_trial import Trial

# Exact old JPEGs, including all orientations and non-neutral adjustments.
for o in ORIENTATIONS:
    for edited in (False,True):
        c=projected(dict(mode='Media',lcd_orientation=o,brightness=72 if edited else 100,contrast=117 if edited else 100,display_brightness=89 if edited else 100,quality=76))
        raws=[]
        for i in range(8):
            im=Image.new('RGB',canvas_size(c),(20*i,110,180));ImageDraw.Draw(im).rectangle((4,4,22+i,47),fill='#FF6B99');raws.append(im.tobytes())
        baseline=FrameRenderer();new=FrameRenderer(native_media_cache=True)
        for raw in raws*4:
            baseline.update(raw,c);new.update(raw,c)
            assert new.to_jpeg(76)==baseline.to_jpeg(76)
            assert new.pixels==baseline.pixels
        assert new.encoded==8 and baseline.encoded==32
        assert new.native_jpegs.hits==24 and new.native_jpegs.bytes<=NATIVE_JPEG_CACHE_BYTES
        for q in (65,90):
            assert new.to_jpeg(q)==baseline.to_jpeg(q)
        changed={**c,'display_brightness':40}
        new.update(raws[0],changed);baseline.update(raws[0],changed)
        assert new.to_jpeg(76)==baseline.to_jpeg(76)
        assert new.native_jpegs.hits==24
cache=NativeJpegCache(400)
cache.put((1,'orientation',b'a'*64),b'x'*64);cache.put((1,'orientation',b'b'*64),b'y'*64)
assert cache.bytes<=400 and len(cache.items)==1
print('Exact JPEG parity across all orientations, image adjustments, quality and live edits; 8 instead of 32 encodes for a repeated 8-frame sequence. LRU bound verified.')

with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td
    import tower
    root=tower.ROOT
    c=dict(mode='Media',media='test.gif',fps=12,quality=65)
    frames=[Image.new('RGB',(480,128),(i*20,20,100)).tobytes() for i in range(8)]
    class Panel:
        output_target=PHYSICAL
        def __init__(self):self.payloads=[]
        def __enter__(self):return self
        def __exit__(self,*_):pass
        def heartbeat(self):pass
        def send_jpeg(self,p,**_):self.payloads.append(p)
    monitor=types.SimpleNamespace(snapshot=({}, {}, {}),active=False,set_active=lambda _:None)
    def run(mode):
        t=FakeTime();panel=Panel();stats=PerformanceStats(root,clock=t)
        tower.play(dict(c,performance_mode=mode),monitor,lambda:t()<4-1e-8,'Desktop',lambda:panel,t,t.sleep,stats,decoder_factory=lambda c,n:DecodedLoop(c,n,lambda _:FakeProcess(frames),lambda p:p.stdout.close()))
        return panel.payloads,read_json(root/'performance.json')
    a,stats=run('Adaptive');b,_=run('Compatibility')
    assert a==b and len(a)==48
    assert stats['native_jpeg_cache_hits']>=8 and stats['encoded']==16,stats
    print('Actual playback loop: 48 identical transmitted frames, no FPS change; 16 encodings versus 48, short-loop reuse after proof of complete decode.')
    # Native adapter rejects wrong native geometry before any frame writes.
    calls=[]
    class Driver:
        def __enter__(self):return self
        def __exit__(self,*_):pass
        def send_jpeg(self,p,**_):calls.append(p)
    with patch.dict(sys.modules,{'thermaltake_lcd':types.SimpleNamespace(ThermaltakeLcd=Driver)}):
        with make_device(PHYSICAL) as d:
            d.send_jpeg(a[0])
            wrong=io.BytesIO();Image.new('RGB',(128,480)).save(wrong,'JPEG')
            try:d.send_jpeg(wrong.getvalue());raise AssertionError('invalid geometry accepted')
            except ValueError:pass
        assert calls==[a[0]]
    # Mirror avoids identical writes, preserves on-screen orientation identity.
    t=FakeTime();m=FrameMirror(root,'mirror',clock=t);request_frame(root);m.frame(a[0],c,'Manual')
    first=read_json(root/'home-preview.json');t.sleep(.4);m.publish()
    assert read_json(root/'home-preview.json')==first
    t.sleep(.6);m.frame(a[0],c,'Manual');second=read_json(root/'home-preview.json')
    assert photo_stamp(first)==photo_stamp(second)
    t.sleep(.5);m.frame(a[0],dict(c,lcd_orientation=ORIENTATIONS[2]),'Manual');assert photo_stamp(second)!=photo_stamp(read_json(root/'home-preview.json'))
    m.invalidate();assert m.previous is None
    # Failed transport during audition must not attempt restoration on dead handle.
    trial=Trial(root,clock=t,sleep=t.sleep);trial.last_payload=a[0]
    class Broken(Panel):
        def send_jpeg(self,p,**_):self.payloads.append(p);raise OSError('simulated USB lost')
    panel=Broken()
    try:trial.show(dict(token='failed',name='Test',scene=dict(mode='Dashboard',layers=[],fps=8)),panel,monitor);raise AssertionError('failure swallowed')
    except OSError:pass
    assert len(panel.payloads)==1 and read_json(root/'try-status.json')['state']=='Failed'

    # Actual worker engine lifecycle, simulated Windows mutex + output transport.
    import profile_rules,nexus_music,nexus_sources,spectrum,core_runtime
    class Done(BaseException):pass
    phase=[0];events=[];opened=[];runtimes=[]
    class Component:
        snapshot=({}, {}, {})
        def __init__(self,*a,**kw):pass
        def close(self):pass
        def set_active(self,*_):pass
        def requested(self):return False
        def needs_thermal(self):return False
    class Runtime(Component):
        def resolve(self,base,*_):
            return base.get('test_name','Manual'),dict(base)
    def scene(name,enabled=True,policy='Adaptive'):
        atomic_json(tower.CONFIG,dict(mode='Dashboard',fps=8,background='#242424',layers=[],enabled=enabled,test_name=name,performance_mode=policy))
    class Device:
        def __init__(self,target):self.output_target=target
        def __enter__(self):
            assert not opened
            opened.append(self);events.append(('open',self.output_target));return self
        def __exit__(self,*_):
            assert opened.pop() is self;events.append(('close',self.output_target))
    def play(scene_cfg,monitor,unchanged,name,lcd_factory=None,health=None,**kw):
        with lcd_factory() as panel:
            assert panel is opened[0]
            events.append(('play',name));assert unchanged()
            if name=='First':scene('Game')
            elif name=='Game':scene('Music')
            elif name=='Music':
                health.pulse('Sending frame',True);scene('Recover');raise OSError('simulated disconnected mid-frame')
            elif name=='Recover':
                assert health.last_failure['type']=='USB communication'
                health.ack();scene('Resume',False)
            elif name=='Resume':
                assert health.connection_open;scene('Compatibility',policy='Compatibility')
            elif name=='Compatibility':scene('Compat next',policy='Compatibility')
            elif name=='Compat next':raise Done
            time.sleep(.28)
            assert not unchanged()
    real_sleep=time.sleep
    def wake_pause(seconds):
        # The actual pause branch must release its held session.
        if seconds==.5 and read_json(tower.CONFIG,{}).get('enabled') is False:
            assert not opened,'pause failed to release the output'
            scene('Resume')
        real_sleep(seconds)
    scene('First');write_target(root,PHYSICAL)
    kernel=types.SimpleNamespace(CreateMutexW=Mock(return_value=1),GetLastError=Mock(return_value=0),CloseHandle=Mock())
    with patch.object(tower.ctypes,'windll',types.SimpleNamespace(kernel32=kernel),create=True),patch.object(tower,'Monitor',Component),patch.object(profile_rules,'Runtime',Runtime),patch.object(nexus_music,'MusicMonitor',Component),patch.object(nexus_sources,'Sources',Component),patch.object(spectrum,'AudioMonitor',Component),patch.object(core_runtime,'SensorChannel',Component),patch.object(tower,'make_device',Device),patch.object(tower,'play',play),patch.object(tower.time,'sleep',wake_pause):
        try:tower.engine('native-session-test')
        except Done:pass
    assert events==[('open',PHYSICAL),('play','First'),('play','Game'),('play','Music'),('close',PHYSICAL),('open',PHYSICAL),('play','Recover'),('close',PHYSICAL),('open',PHYSICAL),('play','Resume'),('close',PHYSICAL),('open',PHYSICAL),('play','Compatibility'),('close',PHYSICAL),('open',PHYSICAL),('play','Compat next'),('close',PHYSICAL)],events
    assert not opened
    print('Engine: one handle across three adaptive scenes; failure reopens, pause releases, resume reopens, Compatibility uses per-scene handles. No overlapping sessions.')
