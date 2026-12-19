"""Editable music design, album data dependencies, framing, palette and player policy."""
import asyncio,io,sys,json,tempfile,types,copy,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from music_design import STYLES,design_for,build,filtered,SAMPLE_VALUES
from music_widgets import palette,art_key,active_track
from nexus_music import SAMPLE,MusicMonitor,allowed,scene_for,player_name
from designer_render import layer,compose
from velocity_render import FrameRenderer,needs_sensors
from display_orientation import ORIENTATIONS,canvas_size,usb_image,axis
from sensor_data import infer_unit
units={k:infer_unit(k) for k in SAMPLE_VALUES}
test=copy.deepcopy(SAMPLE);test['frozen']=True
for o in ORIENTATIONS:
    seen=set()
    for name in STYLES:
        c=dict(music_style=name,lcd_orientation=o,music_editable=True,music_progress=True)
        design=filtered(design_for(c),c);W,H=canvas_size(c)
        assert all(0<=l['x']<W and 0<=l['y']<H and l['x']+l['w']<=W and l['y']+l['h']<=H for l in design['layers']),name
        f=FrameRenderer();im,dirty=f.update(None,design,SAMPLE_VALUES,units=units,music=test)
        assert dirty and im.size==(W,H) and usb_image(im,c).size==(480,128)
        uncached=compose(Image.new('RGB',(W,H)),design,SAMPLE_VALUES,units=units,music=test)
        assert uncached.tobytes()==im.tobytes()
        assert not f.update(None,design,SAMPLE_VALUES,units=units,music=test)[1]
        assert f.composed==1 and f.reused==1
        assert f.update(None,design,SAMPLE_VALUES,units=units,music={**test,'title':'A different piece of music with a much longer title and 漢字'})[1]
        seen.add(im.tobytes())
        # Verify that long fields do not overflow allocated rectangles or crash.
        long=dict(test,title='A Symphony for the End of the World'+' very long'*30,artist='Artist Name'*40,album='Album'*50)
        assert f.update(None,design,SAMPLE_VALUES,units=units,music=long)[0].size==(W,H)
    assert len(seen)==len(STYLES)
c={'music_style':'Telemetry Split','music_editable':True};scene=scene_for(c,test,'Desktop')
assert scene['mode']=='Music' and needs_sensors(scene)
c={'music_style':'Editorial','music_editable':True};scene=scene_for(c,test,'Desktop');assert not needs_sensors(scene)
# Independent orientation edits and immutability of built-in templates.
land=build('Editorial',{});land['layers'][0]['x']=18
c={'music_style':'Editorial','music_designs':{'Editorial':{'Landscape':land}}}
assert design_for(c)['layers'][0]['x']==18
assert design_for({**c,'lcd_orientation':ORIENTATIONS[1]})['layers'][0]['x']!=18
assert build('Editorial',{})['layers'][0]['x']==8
assert len({tuple(palette(art_key({**test,'sample_art':s})).values()) for s in ('','Crimson','Jade')})==3
# Normal dashboard music widgets update without a scene restart or a decoder.
c=dict(mode='Dashboard',layers=[layer('Music text',music_field='Title',x=0,y=0,w=240,h=64),layer('Album artwork',x=260,y=0,w=110,h=110,blur=0,radius=0),layer('Value',sensor='CPU load',x=0,y=70,w=120,h=40)])
f=FrameRenderer();im,_=f.update(None,c,SAMPLE_VALUES,music=test)
assert f.update(None,c,SAMPLE_VALUES,music={**test,'artist':'Changed artist'})[1] is False
assert f.update(None,c,SAMPLE_VALUES,music={**test,'title':'Second track'})[1]
assert f.surfaces.hits>=2
assert f.update(None,c,SAMPLE_VALUES,music={'state':'Paused'})[1]
# Progress dependency changes once per second, never on unchanging title-only layouts.
c=dict(mode='Dashboard',layers=[layer('Music progress',x=0,y=0,w=100,h=5),layer('Music text',music_field='Elapsed',x=0,y=8,w=80,h=25)])
f=FrameRenderer();f.update(None,c,music={**test,'position':12.1});assert not f.update(None,c,music={**test,'position':12.4})[1]
assert f.update(None,c,music={**test,'position':17.1})[1]
# Multi-player source priority and default browser exclusion.
assert allowed('Spotify.exe','Spotify only') and not allowed('AppleMusic.exe','Spotify only')
assert allowed('AppleMusic.exe','Music players') and not allowed('chrome.exe','Music players')
assert allowed('chrome.exe','All media sessions')
class Session:
    def __init__(self,app,playing=True):self.source_app_user_model_id=app;self.playing=playing
    def get_playback_info(self):return types.SimpleNamespace(playback_status=int(self.playing))
    async def try_get_media_properties_async(self):return types.SimpleNamespace(title='Song',artist='Artist',album_title='Album')
with tempfile.TemporaryDirectory() as td:
    p=Path(td);m=MusicMonitor.__new__(MusicMonitor);m.root=p;m.snapshot={};status=types.SimpleNamespace(PLAYING=1)
    async def no_art(_):return ''
    m.artwork=no_art
    spotify=Session('Spotify.exe');apple=Session('AppleMusic.exe');browser=Session('chrome.exe')
    manager=types.SimpleNamespace(get_sessions=lambda:[browser,apple,spotify],get_current_session=lambda:apple)
    assert asyncio.run(m.poll(manager,status))['player']=='Spotify'
    (p/'settings.json').write_text(json.dumps({'music_players':'Music players'}))
    assert asyncio.run(m.poll(manager,status))['player']=='Apple Music / iTunes'
    manager.get_current_session=lambda:browser
    assert asyncio.run(m.poll(manager,status))['player']=='Spotify'
    (p/'settings.json').write_text(json.dumps({'music_players':'All media sessions'}))
    assert asyncio.run(m.poll(manager,status))['app']=='chrome.exe'
    assert scene_for({'music_players':'Spotify only'},m.snapshot,'Manual') is None
print('Audio Atelier: 20 × four orientations, cached/native pixel parity, immutable orientation edits, live metadata dependency, sensor policy, palette, and multi-player selection passed.')
