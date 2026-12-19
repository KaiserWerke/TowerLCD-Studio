"""Regression coverage for static music rendering, takeover, preview and optional sources."""
import asyncio, io, os, tempfile, types, sys, time, json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from nexus_music import STYLES, MusicMonitor, SAMPLE, render, is_spotify, scene_for
from nexus_sources import FrameTail,frame_values,weather,readings_from_sources
from PIL import Image
from display_orientation import ORIENTATIONS,canvas_size,usb_image
from lcd_trial import Trial,request,cancel
from sentinel_runtime import read_json
from profile_rules import Runtime,default_config
from velocity_render import FrameRenderer

for style in STYLES:
    for o in ORIENTATIONS:
        c={'lcd_orientation':o,'music_style':style,'music_progress':True}
        im=render(SAMPLE,c,(102,285));assert im.size==canvas_size(c)
        assert usb_image(im,c).size==(480,128)
        im2=render(dict(title='Very long song title that should be clipped and wrapped properly',artist='An exceptionally long artist',album='Long album name that is even longer'),c)
        assert im2.size==im.size
assert len({render(SAMPLE,{'music_style':s}).tobytes() for s in STYLES})==4
assert is_spotify('SpotifyAB.SpotifyMusic_xyz!Spotify') and is_spotify(r'C:\Program Files\Spotify\Spotify.exe') and not is_spotify('chrome.exe')
playing={**SAMPLE,'art':'','state':'Playing'}
assert scene_for({'enabled':False},playing,'Manual') is None
assert scene_for({'music_enabled':False},playing,'Manual') is None
assert scene_for({'music_priority':'Desktop / idle only'},playing,'Gaming') is None
assert scene_for({},playing,'Gaming')['mode']=='Music'
assert scene_for({},dict(state='Paused'),'Manual') is None
# Same track timeline updates do not reset the render loop.
assert scene_for({},playing,'Gaming')==scene_for({},dict(playing,position=104,updated=100),'Gaming')
r=Runtime.__new__(Runtime);r.state=('Manual',default_config());r.music_since=None
base=dict(enabled=True,mode='Dashboard',playlist_enabled=True,playlist=[dict(name='A',seconds=10,design={'mode':'Dashboard','layers':[]}),dict(name='B',seconds=10,design={'mode':'Dashboard','layers':[]})])
with patch('profile_rules.time.monotonic',return_value=0):assert r.resolve(base)[0].startswith('Slide 1')
with patch('profile_rules.time.monotonic',return_value=3):assert r.resolve(base,playing)[0]=='Spotify'
with patch('profile_rules.time.monotonic',return_value=38):assert r.resolve(base,playing)[0]=='Spotify'
with patch('profile_rules.time.monotonic',return_value=40):assert r.resolve(base,{'state':'Paused'})[0].startswith('Slide 1')
with patch('profile_rules.time.monotonic',return_value=48):assert r.resolve(base)[0].startswith('Slide 2')
class Clock:
    t=0.
    def __call__(self):return self.t
    def sleep(self,n):self.t+=max(.0001,n)
class LCD:
    def __init__(self,t):self.command=self;self.t=t;self.sent=[]
    def _padded(self,*a):return b'x'
    def send(self,*a):pass
    def send_jpeg(self,p,log_frame=False):self.sent.append((self.t(),p))
class Monitor:
    active=False; snapshot=({}, {}, {})
    def set_active(self,x):self.active=x
with tempfile.TemporaryDirectory() as td:
    p=Path(td);t=Clock();wall=lambda:time.time()+t();d=LCD(t);m=Monitor()
    trial=Trial(p,t,wall,t.sleep)
    current={'mode':'Dashboard','layers':[],'background':'#111111','fps':5}
    original=FrameRenderer();original.update(None,current);trial.last_payload=original.to_jpeg(65)
    design={'mode':'Dashboard','background':'#ff0000','layers':[]}
    token=request(p,design,current,'Test')
    q=trial.poll();assert q and q['token']==token
    assert current['background']=='#111111'
    trial.show(q,d,m)
    assert 5<=d.sent[-1][0]-d.sent[0][0]<5.1,d.sent
    assert d.sent[-1][1]==trial.last_payload and not m.active
    assert read_json(p/'try-status.json')['state']=='Finished'
    assert trial.poll() is None
    # mock two possible Windows sessions; non-Spotify must never override
    class Session:
        def __init__(self,app,state):self.source_app_user_model_id=app;self.state=state
        def get_playback_info(self):return types.SimpleNamespace(playback_status=self.state)
        async def try_get_media_properties_async(self):return types.SimpleNamespace(title='Song',artist='Artist',album_title='Album')
    music=MusicMonitor.__new__(MusicMonitor);music.root=p;music.snapshot={}
    async def fake_art(_):return ''
    music.artwork=fake_art;status=types.SimpleNamespace(PLAYING=1)
    manager=types.SimpleNamespace(get_sessions=lambda:[Session('chrome.exe',1),Session('Spotify.exe',1)])
    assert asyncio.run(music.poll(manager,status))['title']=='Song'
    manager.get_sessions=lambda:[Session('chrome.exe',1),Session('Spotify.exe',0)]
    assert asyncio.run(music.poll(manager,status))['state']=='Paused'
    manager.get_sessions=lambda:[Session('chrome.exe',1)]
    assert asyncio.run(music.poll(manager,status))['state']=='Waiting for Spotify'
    f=p/'capture.csv';f.write_text('Application,ProcessID,SwapChainAddress,MsBetweenPresents\nWow.exe,2,1,10\nOther.exe,3,0,100\nWow.exe,2,1,20\n')
    tail=FrameTail();vals,state=tail.sample(str(f),'Wow.exe')
    assert abs(vals['Frame rate']-1000/15)<1e-6 and vals['Frame time P95']==20
    with f.open('a') as out:out.write('Wow.exe,2,1,30\n')
    assert tail.sample(str(f),'Wow.exe')[0]['Frame time']==20
    os.utime(f,(time.time()-10,time.time()-10))
    with patch('nexus_sources.time.time',return_value=time.time()+6):assert not tail.sample(str(f),'Wow.exe')[0]
    with patch('urllib.request.urlopen',return_value=io.BytesIO(json.dumps({'current':{'temperature_2m':25,'relative_humidity_2m':70}}).encode())):
        assert weather(0,0)=={'Weather temperature':25.,'Weather humidity':70.}
    assert readings_from_sources(p)['Weather temperature'] is None
print('Nexus: four unique music layouts, native orientations, Spotify-only detection, stable track updates, pause/resume playlist, 5-second USB audition and exact restore, source parsing and staleness passed.')

# New layered music trial uses the same physical borrow/restore path.
from music_design import design_for,filtered
with tempfile.TemporaryDirectory() as td:
    p=Path(td);t=Clock();d=LCD(t);m=Monitor()
    trial=Trial(p,t,lambda:time.time()+t(),t.sleep)
    cfg={'music_style':'Vinyl Index','music_editable':True,'mode':'Dashboard','layers':[],'background':'#121212','fps':5}
    a=FrameRenderer();a.update(None,cfg);trial.last_payload=a.to_jpeg(65)
    original=trial.last_payload;layout=filtered(design_for(cfg),cfg);layout['music_context']=dict(SAMPLE,frozen=True)
    request(p,layout,cfg,'Vinyl Index');q=trial.poll();trial.show(q,d,m)
    assert d.sent[0][1]!=original and d.sent[-1][1]==original
    assert 5<=d.sent[-1][0]-d.sent[0][0]<5.1 and not m.active
    assert cfg['layers']==[] and read_json(p/'try-status.json')['state']=='Finished'
print('Music Designer audition: rendered sample track and restored prior native JPEG after five seconds.')
