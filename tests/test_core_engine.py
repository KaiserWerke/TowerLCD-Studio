"""Compare render-loop work, static sends and explicit FPS using real play()."""
import os,sys,tempfile,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_velocity import FakeTime,FakeProcess,A,B
from velocity_runtime import PerformanceStats
from media_pipeline import DecodedLoop,SharedMediaCache,decoded_signature
from designer_render import layer
with tempfile.TemporaryDirectory() as td:
 os.environ['LOCALAPPDATA']=td
 mod=types.ModuleType('thermaltake_lcd');mod.ThermaltakeLcd=object;sys.modules['thermaltake_lcd']=mod
 import tower
 class LCD:
    def __init__(self):self.command=self;self.frames=[];self.beats=0
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def _padded(self,*a):return b'heartbeat'
    def send(self,x):self.beats+=1
    def send_jpeg(self,x,**kw):self.frames.append(x)
 monitor=types.SimpleNamespace(snapshot=({}, {}, {}))
 cfg=dict(mode='Dashboard',fps=12,quality=70,background='#101010',layers=[layer('Text',text='Static')])
 def run(c,frames=None):
    t=FakeTime();panel=LCD();stats=PerformanceStats(td,clock=t)
    maker=None if frames is None else lambda c,n:DecodedLoop(c,n,lambda _:FakeProcess(frames),lambda p:p.stdout.close())
    tower.play(c,monitor,lambda:t()<5-1e-8,'Desktop',lambda:panel,t,t.sleep,stats,decoder_factory=maker)
    return stats.timings.metrics(),panel
 a,p=run(cfg);b,q=run(dict(cfg,profile_fps_override=True));c,r=run(dict(cfg,performance_mode='Compatibility'))
 assert a['frame_loops']==10 and len(p.frames)==5,(a,len(p.frames))
 assert b['frame_loops']==60 and len(q.frames)==5
 assert c['frame_loops']==60 and len(r.frames)==60
 assert p.frames[0]==q.frames[0]==r.frames[0]
 # Static media adapt only once decoded length is proven; changing images do not slow.
 media=dict(mode='Media',media='fake.gif',fps=12,quality=70)
 a,p=run(media,[A]);b,q=run(media,[A,B])
 assert 10<=a['frame_loops']<=12 and len(p.frames)==5,(a,len(p.frames))
 assert b['frame_loops']==60 and len(q.frames)==60
 # Cache across renderer-only policy or media-vs-overlay changes if exact filters match.
 f=Path(td)/'media.gif';f.write_bytes(b'fake')
 c=dict(media=str(f),mode='Media',fps=5)
 cache=SharedMediaCache();cache.put(decoded_signature(c),(A,B))
 d=DecodedLoop(dict(c,mode='Media + stats',layers=[],performance_mode='Gaming saver'),shared_cache=cache)
 assert d.cache==(A,B) and cache.hits==1
 assert DecodedLoop(dict(c,media_mirror_x=True),shared_cache=cache).cache is None
 print('Static 12-FPS target: 10 render checks/5s, 5 unchanged USB sends; explicit override: 60 checks, 5 sends; Compatibility: 60 checks/sends. Animated media: 60 changed sends. Filter-keyed cache reuse verified.')
