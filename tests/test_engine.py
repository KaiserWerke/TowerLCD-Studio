"""Exercise the actual play loop without attaching or touching a real USB LCD."""
import sys,os,types,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_velocity import FakeTime,A,B
from designer_render import layer
from velocity_runtime import PerformanceStats
from media_pipeline import DecodedLoop
from test_velocity import FakeProcess

with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td
    # Stub only platform-specific import; use the actual application play loop.
    m=types.ModuleType('thermaltake_lcd');m.ThermaltakeLcd=object;sys.modules['thermaltake_lcd']=m
    import tower
    class LCD:
        def __init__(self,t):
            self.t=t;self.command=self;self.payloads=[];self.beats=[];self.closed=False
        def __enter__(self):return self
        def __exit__(self,*_):self.closed=True
        def _padded(self,*_):return b'heartbeat'
        def send(self,x):self.beats.append(self.t())
        def send_jpeg(self,p,log_frame=False):
            assert p.startswith(b'\xff\xd8') and p.endswith(b'\xff\xd9');self.payloads.append((self.t(),p))
    monitor=types.SimpleNamespace(snapshot=({}, {}, {}))
    cfg=dict(mode='Dashboard',fps=5,quality=65,background='#101010',layers=[layer('Text',text='Static')])
    for mode,expected in [('Adaptive',5),('Compatibility',25)]:
        t=FakeTime();d=LCD(t);stats=PerformanceStats(Path(td),clock=t)
        tower.play(dict(cfg,performance_mode=mode),monitor,lambda:t()<5-1e-8,'Desktop',lambda:d,t,t.sleep,stats)
        assert d.closed and len(d.payloads)==expected,(mode,len(d.payloads))
        assert all(p[1]==d.payloads[0][1] for p in d.payloads)
        data=json.loads((Path(td)/'performance.json').read_text())
        assert data['policy']==mode
        assert d.beats
    t=FakeTime();d=LCD(t)
    def maker(c,n):return DecodedLoop(c,n,lambda _:FakeProcess([A,B]),lambda p:p.stdout.close())
    tower.play(dict(mode='Media',media='fake.gif',fps=5,quality=65),monitor,lambda:t()<2-1e-8,'Desktop',lambda:d,t,t.sleep,PerformanceStats(Path(td),clock=t),maker)
    assert len(d.payloads)==10 and len(set(p for _,p in d.payloads))==2
    assert d.closed
    print('Mock HID session: 25 compatibility sends vs 5 adaptive sends in 5 seconds; cached animated media sends all changing frames; heartbeat and close preserved.')

    from PIL import Image
    import io
    for style in ('Crossfade','Wipe right','Wipe down','Cut'):
        t=FakeTime();d=LCD(t)
        slide=dict(mode='Dashboard',background='#ffffff',layers=[],fps=10,slide_transition=style,slide_fade=.5)
        last=tower.play(slide,monitor,lambda:t()<1,'Slide 2',lambda:d,t,t.sleep,PerformanceStats(Path(td),clock=t),blend_from=Image.new('RGB',(480,128),'black'))
        assert last.getpixel((0,0))==(255,255,255)
        assert Image.open(io.BytesIO(d.payloads[-1][1])).getpixel((0,0))[0]>245
        if style!='Cut':
            assert len(d.payloads)>=6 and Image.open(io.BytesIO(d.payloads[0][1])).getpixel((0,0))[0]<10
    print('All four slideshow transitions reached the final native JPEG in the mock USB loop.')

    from nexus_music import SAMPLE,scene_for
    from display_orientation import projected
    t=FakeTime();d=LCD(t)
    cfg=projected(scene_for({'fps':5,'quality':75,'lcd_orientation':'Portrait (clockwise)'},SAMPLE,'Desktop'))
    def forbidden(*_):raise AssertionError('Music mode must not launch FFmpeg')
    tower.play(cfg,monitor,lambda:t()<2,'Spotify',lambda:d,t,t.sleep,PerformanceStats(Path(td),clock=t),forbidden)
    assert d.closed and d.payloads
    assert len(set(p for _,p in d.payloads))==1
    assert all(Image.open(io.BytesIO(p)).size==(480,128) for _,p in d.payloads)
    print('Music mode: native JPEG in portrait, identical still frame reused, no FFmpeg decoder.')

    # Editable automatic music scene must retain the sensor layers, still without a decoder.
    from music_design import SAMPLE_VALUES
    t=FakeTime();d=LCD(t)
    cfg=projected(scene_for({'fps':5,'quality':75,'lcd_orientation':'Portrait (clockwise)','music_style':'Telemetry Split','music_editable':True},SAMPLE,'Desktop'))
    monitor.snapshot=(SAMPLE_VALUES,{}, {'CPU temperature':'°C','GPU temperature':'°C'})
    fake_music=types.SimpleNamespace(snapshot=SAMPLE)
    tower.play(cfg,monitor,lambda:t()<3,'Spotify',lambda:d,t,t.sleep,PerformanceStats(Path(td),clock=t),forbidden,music=fake_music)
    assert d.closed and d.payloads and len(set(p for _,p in d.payloads))==1
    assert all(Image.open(io.BytesIO(p)).size==(480,128) for _,p in d.payloads)
    print('Editable music with live hardware layers: correct native JPEG, no decoder, cached static frame.')
