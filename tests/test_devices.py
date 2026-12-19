"""Exercise both adapter contracts and the real virtual playback pipeline."""
import io,sys,os,types,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from display_devices import *
from home_runtime import FrameMirror,request_frame
from sentinel_runtime import HealthReporter,read_json
from velocity_runtime import PerformanceStats
from test_velocity import FakeTime,A,B,FakeProcess
from media_pipeline import DecodedLoop
from lcd_trial import Trial
from designer_render import layer

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    assert read_target(root)==PHYSICAL
    write_target(root,VIRTUAL);assert read_target(root)==VIRTUAL
    (root/'device-output.json').write_text('{"output":[]}')
    assert read_target(root)==VIRTUAL
    (root/'device-output.json').write_text('{')
    assert read_target(root)==VIRTUAL
    write_target(root,VIRTUAL)
    # A hostile hardware import is sufficient to prove that virtual mode
    # never touches the HID implementation.
    sys.modules['thermaltake_lcd']=None
    os.environ['LOCALAPPDATA']=tmp
    import tower
    root=tower.ROOT;write_target(root,VIRTUAL)
    t=FakeTime();wall=lambda:time.time()+t()
    # Demand file timestamps are real, so use actual wall for mirror.
    health=HealthReporter(root,'test',clock=t,wall=wall);health.set_target(VIRTUAL)
    mirror=FrameMirror(root,'test',clock=t);mirror.set_target(VIRTUAL);request_frame(root)
    monitor=types.SimpleNamespace(snapshot=({}, {}, {}),active=False,set_active=lambda _:None)
    scene=dict(mode='Dashboard',fps=8,quality=70,background='#151515',layers=[layer('Text',text='Virtual')])
    panel=make_device(VIRTUAL)
    try:panel.send_jpeg(b'not a jpeg');assert False
    except RuntimeError:pass
    trial=Trial(root,clock=t,wall=wall,sleep=t.sleep,observer=mirror.frame)
    tower.play(scene,monitor,lambda:t()<3,'Desktop',lambda:panel,t,t.sleep,PerformanceStats(root,clock=t),health=health,trial=trial,mirror=mirror)
    health.pulse('Playing',True)
    h=read_json(root/'engine-health.json');f=read_json(root/'home-preview.json')
    assert h['output_target']==VIRTUAL and h['acknowledged_frames']==0 and h['last_ack'] is None and h['virtual_frames']>=3
    assert f['output_target']==VIRTUAL and trial.last_payload and not panel.opened
    import base64
    assert Image.open(io.BytesIO(base64.b64decode(f['jpeg']))).size==(480,128)
    # Audition and restore the original virtual frame for five seconds.
    before=trial.last_payload
    req=dict(token='test-trial',name='Try test',scene=dict(scene,background='#ff0000'))
    with make_device(VIRTUAL) as panel:
        duration=trial.show(req,panel,monitor,health,scene)
        assert 5<=duration<5.2 and panel.last_frame==before
        assert read_json(root/'try-status.json')['state']=='Finished'
    # Animated frames and projected portrait still use the native transform.
    t=FakeTime()
    from display_orientation import projected
    mirror.set_target(VIRTUAL)
    scene=projected(dict(mode='Media',media='fake.gif',fps=8,quality=65,lcd_orientation='Portrait (clockwise)'))
    tower.play(scene,monitor,lambda:t()<1,'Media',lambda:make_device(VIRTUAL),t,t.sleep,PerformanceStats(root,clock=t),decoder_factory=lambda c,n:DecodedLoop(c,n,lambda _:FakeProcess([A,B]),lambda p:p.stdout.close()),health=health,mirror=mirror)
    assert mirror.previous[0].startswith(b'\xff\xd8')
    assert Image.open(io.BytesIO(mirror.previous[0])).size==(480,128)
    # Physical routing preserves controller lifecycle and heartbeat.
    calls=[]
    class Driver:
        def __init__(self):self.command=self
        @staticmethod
        def interface_paths():return ['hid#vid_264a&pid_233d&mi_00','hid#vid_264a&pid_233d&mi_01']
        def __enter__(self):calls.append('open');return self
        def __exit__(self,*_):calls.append('close')
        def _padded(self,args,n):assert args==(0x82,1,0,0x80) and n==440;return b'beat'
        def send(self,data):assert data==b'beat';calls.append('beat')
        def send_jpeg(self,data,log_frame=False):calls.append('frame')
    sys.modules['thermaltake_lcd']=types.SimpleNamespace(ThermaltakeLcd=Driver)
    assert detect_physical()[0]=='Detected' and calls==[]
    Driver.interface_paths=lambda:[]
    assert detect_physical()[0]=='Not detected' and calls==[]
    write_target(root,PHYSICAL);assert read_target(root)==PHYSICAL
    health.set_target(PHYSICAL);mirror.set_target(PHYSICAL)
    assert mirror.previous is None
    with make_device(PHYSICAL) as p:
        heartbeat(p);p.send_jpeg(before);delivered(health,p)
    health.pulse('Playing',True)
    h=read_json(root/'engine-health.json')
    assert calls==['open','beat','frame','close']
    assert h['acknowledged_frames']==1 and h['last_ack'] and h['virtual_frames']==0
    print('Physical adapter lifecycle, read-only device detection, virtual rendering/portrait, audition restore, and disjoint USB/virtual health verified.')
