"""Native-size frames, portable geometry, per-output workspaces and multi-rendering."""
import copy,io,os,sys,tempfile,time,json
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from display_devices import *
from display_orientation import *
from display_geometry import scale_layers
from designer_render import layer
from velocity_render import FrameRenderer
from sentinel_runtime import atomic_json,read_json,HealthReporter
from device_workspace import switch_workspace,workspaces,adapted
from auxiliary_runtime import AuxiliaryRenderer
from media_pipeline import DecodedLoop,decoded_signature,SharedMediaCache
from profile_rules import capture,effective,default_config
from nexus_music import SAMPLE,render,scene_for
from forge import make_copy
from presets import CATALOG,build,OVERLAYS
from test_velocity import FakeTime
from velocity_runtime import PerformanceStats
from lcd_trial import Trial,request

scene=dict(mode='Dashboard',fps=5,quality=75,background='#121820',layers=[
    layer('Text',x=8,y=5,w=220,h=34,text='UNIVERSAL',size=25),
    layer('Ring',x=370,y=12,w=96,h=96)])
source=copy.deepcopy(scene)
for target in [VIRTUAL,'virtual-320x320','virtual-640x480','virtual-800x480','virtual-1280x720','virtual-480x800',virtual_target(513,257)]:
    for o in ORIENTATIONS:
        c=output_scene({**scene,'lcd_orientation':o},target)
        w,h=canvas_size(c);renderer=FrameRenderer();im,_=renderer.update(None,c,{'CPU temperature':48})
        assert im.size==(w,h)
        jpeg=renderer.to_jpeg(65);assert Image.open(io.BytesIO(jpeg)).size==target_size(target)
        with make_device(target) as p:p.send_jpeg(jpeg);assert p.last_frame==jpeg
        im2,dirty=renderer.update(None,c,{'CPU temperature':48});assert im2.size==im.size
assert scene==source
assert virtual_target(480,128)==VIRTUAL
for w,h in [(1920,1080),(0,100),(4000,100),(-1,100),(True,400)]:
    try:virtual_target(w,h);raise AssertionError((w,h))
    except ValueError:pass
assert scale_layers([scene['layers'][1]],(480,128),(480,480))[0]['w']==scale_layers([scene['layers'][1]],(480,128),(480,480))[0]['h']
# Every existing preset at one alternate size, including clock, media-window and audio layouts.
for n,*_ in CATALOG:
    bg,ls=build(n);c=output_scene(dict(mode='Media + stats' if n in OVERLAYS else 'Dashboard',background=bg,layers=ls), 'virtual-320x320')
    raw=Image.new('RGB',canvas_size(c),'#3c5564').tobytes() if n in OVERLAYS else None
    im,_=FrameRenderer().update(raw,c,{'CPU temperature':48,'GPU temperature':57,'CPU load':20,'GPU load':35})
    assert im.size==(320,320),n
print(f'{len(CATALOG)} preset designs rendered natively at 320 × 320. Seven geometries × four orientations verified.')
with tempfile.TemporaryDirectory() as td:
    root=Path(td);atomic_json(root/'settings.json',scene)
    saved,draft=switch_workspace(root,'virtual-800x480',{**scene,'background':'#334455'})
    assert saved['background']==scene['background'] and read_target(root)=='virtual-800x480'
    assert workspaces(root)[PHYSICAL]['draft']['background']=='#334455'
    saved['background']='#224466';saved['layers'][0]['text']='WIDE';atomic_json(root/'settings.json',saved)
    # Save a distinct unsaved wide draft, then restore the original applied and draft layouts.
    a,b=switch_workspace(root,PHYSICAL,{**saved,'background':'#eeeeee'})
    assert a['background']==scene['background'] and b['background']=='#334455'
    assert a['layers']==json.loads(json.dumps(scene['layers'])) and a['display_size']==[480,128]
    # Independently render both saved workspaces, even with one active.
    A=AuxiliaryRenderer(root,PHYSICAL);B=AuxiliaryRenderer(root,'virtual-800x480')
    try:
        fa=A.update(({}, {}, {}));fb=B.update(({}, {}, {}))
        assert fa[0]==(480,128) and fb[0]==(800,480)
        assert Image.frombytes('RGB',fa[0],fa[1]).getpixel((0,0))==(18,24,32)
        assert Image.frombytes('RGB',fb[0],fb[1]).getpixel((0,0))==(34,68,102)
    finally:A.close();B.close()
    a,b=switch_workspace(root,'virtual-800x480',a)
    assert a['layers'][0]['text']=='WIDE' and b['background']=='#eeeeee'
    assert a['display_size']==[800,480] and a['layout_resolution']==[800,480]
    # A profile built at a different resolution carries its own geometry, not the base geometry.
    profile=default_config();profile['designs']={'Gaming':capture(scene)}
    effective_scene=output_scene(effective(a,profile,'Gaming'),read_target(root))
    assert effective_scene['layers'][0]['w']>220 and effective_scene['layout_resolution']==[800,480]
    # Legacy and editable music both produce new native sizes.
    for style in ('Editorial','Gallery','Cinema','Record sleeve','Arcade Cartridge'):
        c=output_scene(dict(a,music_style=style,music_editable=False,music_enabled=True),read_target(root))
        im=render(SAMPLE,c)
        assert im.size==(800,480)
        s=scene_for(c,SAMPLE,'Desktop');assert s is not None
        if s.get('music_editable'):
            im,_=FrameRenderer().update(None,{**output_scene(s,read_target(root)),'mode':'Dashboard'},music=SAMPLE);assert im.size==(800,480)
    # Real FFmpeg decoding and Forge output use new frame sizes, including odd dimensions.
    img=root/'source.png';Image.new('RGB',(160,90),'#005599').save(img)
    for size in [(320,320),(513,257)]:
        c=dict(mode='Media',media=str(img),fps=5,display_size=list(size))
        d=DecodedLoop(c);stream=d.frames()
        try:raw=next(stream);assert len(raw)==size[0]*size[1]*3
        finally:stream.close();d.cancel()
        p=root/f'optimized-{size[0]}.png';make_copy(img,p,dict(width=size[0],height=size[1],fit='Fill'))
        assert Image.open(p).size==size
    assert decoded_signature(dict(mode='Media',media=str(img),display_size=[320,320]))!=decoded_signature(dict(mode='Media',media=str(img),display_size=[800,480]))
    # Test real playback with no HID import, native five-second audition and exact restore.
    sys.modules['thermaltake_lcd']=None
    os.environ['LOCALAPPDATA']=td
    import tower
    target='virtual-800x480';write_target(tower.ROOT,target)
    t=FakeTime();health=HealthReporter(tower.ROOT,'wide',clock=t,wall=time.time);health.set_target(target)
    import types
    monitor=types.SimpleNamespace(snapshot=({}, {}, {}),active=False,set_active=lambda _:None)
    trial=Trial(tower.ROOT,clock=t,wall=time.time,sleep=t.sleep)
    c=output_scene(a,target)
    tower.play(c,monitor,lambda:t()<2,'Manual',lambda:make_device(target),t,t.sleep,PerformanceStats(tower.ROOT,clock=t),health=health,trial=trial)
    orig=trial.last_payload;assert Image.open(io.BytesIO(orig)).size==(800,480)
    req=dict(token='native-try',name='Test',scene=scene)
    with make_device(target) as p:
        assert 5<=trial.show(req,p,monitor,health,c)<5.2
        assert p.last_frame==orig
    health.pulse('Playing',True)
    h=read_json(tower.ROOT/'engine-health.json')
    assert h['virtual_frames']>0 and h['acknowledged_frames']==0 and h['last_ack'] is None
print('Saved/unsaved workspace isolation, two independent simultaneous renderers, automatic profile geometry, music, actual FFmpeg/Forge and native audition restoration passed.')
