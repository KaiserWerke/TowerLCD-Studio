"""Convergence acceptance: portable assets, real FFT math, rules, native media encode."""
import sys,os,tempfile,copy,zipfile,json,math,time
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
import spectrum as sp
from designer_render import layer,compose
from velocity_render import FrameRenderer,needs_sensors
from adaptive_rules import choose,new_rule
from profile_rules import effective
from tower_workflow import nest,unnest,path,selection,clone_groups,transform,export_pack,import_pack
from forge import make_copy,probe
from spectrum_presets import NAMES,MUSIC_STYLES,preset_design,design
from display_orientation import projected,ORIENTATIONS,canvas_size
from nexus_music import SAMPLE

rate=48000;t=np.arange(8192)/rate
# Left 1kHz; right 250Hz. Real spectral frequencies and independent levels.
a=sp.analyzer(np.column_stack((.65*np.sin(2*np.pi*1000*t),.25*np.sin(2*np.pi*250*t))),rate)
assert a['active'] and a['rms'][0]>a['rms'][1] and .6<a['peak'][0]<.7
i=max(range(80),key=lambda i:a['bands'][i]);assert 850<sp.FREQS[i]<1150
silence=sp.analyzer(np.zeros((8192,2)),rate,a);assert not silence['active'] and max(silence['bands'])==0
for k in sp.KINDS:
    l=layer(k,x=0,y=0,w=100,h=80,thickness=2,audio_idle='Hide');c=dict(mode='Dashboard',layers=[l]);r=FrameRenderer()
    first,_=r.update(None,c,audio=a);second,changed=r.update(None,c,audio=silence);assert changed and first.tobytes()!=second.tobytes(),k
    assert not needs_sensors(c);assert not r.update(None,c,audio=silence)[1]
for p in (False,True):
    o=ORIENTATIONS[1] if p else ORIENTATIONS[0]
    for n in NAMES:
        cfg=projected(dict(preset_design(n),lcd_orientation=o));W,H=canvas_size(cfg);assert all(q['x']>=0 and q['y']>=0 and q['x']+q['w']<=W and q['y']+q['h']<=H for q in cfg['layers'])
        r=FrameRenderer();im,_=r.update(None,cfg,audio=a);assert im.size==(W,H) and im.tobytes()==compose(Image.new('RGB',(W,H)),cfg,{},audio=a).tobytes()
    for n in MUSIC_STYLES:
        cfg=dict(design(n,p,True),lcd_orientation=o);W,H=canvas_size(cfg);assert all(q['x']+q['w']<=W and q['y']+q['h']<=H for q in cfg['layers'])
        r=FrameRenderer();im,_=r.update(None,cfg,music=SAMPLE,audio=a);assert im.size==(W,H)
        assert r.update(None,cfg,music=SAMPLE,audio=silence)[1]
print('FFT, stereo RMS/peaks, silence, 5 audio widgets, 8 authored displays, both orientations passed.')
r1=dict(new_rule(),kind='Foreground application',match='game.exe',target='Game',priority=50)
r2=dict(new_rule(),kind='Running application',match='photoshop.exe',target='Creative',priority=40)
r3=dict(new_rule(),kind='GPU temperature',threshold=85,hysteresis=5,target='Thermal',priority=100)
r4=dict(new_rule(),kind='Time range',start='23:00',end='06:00',days=[0],target='Night',priority=10)
c=dict(enabled=True,rules=[r1,r2,r3,r4]);now=datetime(2026,12,15,2,0)
w,l=choose(c,'game.exe',['photoshop.exe'],{'GPU temperature':86},now);assert w['target']=='Thermal'
w,l=choose(c,'game.exe',['photoshop.exe'],{'GPU temperature':82},now,l);assert w['target']=='Thermal'
w,l=choose(c,'game.exe',['photoshop.exe'],{'GPU temperature':78},now,l);assert w['target']=='Game'
w,l=choose(c,'',['photoshop.exe'],{},now,l);assert w['target']=='Creative'
w,l=choose(c,'',[],{},now,l);assert w['target']=='Night'
assert choose(dict(c,enabled=False),'game.exe',[],{},now)[0] is None
base=dict(mode='Dashboard',background='#ffffff',layers=[],fps=5)
cfg=dict(designs={'Game':base},overrides={'Game':{'brightness':40,'fps':10}})
e=effective(base,cfg,'Game');assert e['fps']==10 and e['display_brightness']==40
im,_=FrameRenderer().update(None,e);assert im.getpixel((0,0))==(102,102,102)
print('Foreground/running priority, overnight schedule, hysteresis, missing thermal readings, FPS & final-frame dimming passed.')
ls=[layer('Text',x=0,y=0,w=30,h=20),layer('Value',x=31,y=0,w=30,h=20),layer('Shape',x=62,y=0,w=30,h=20)]
g=nest(ls[:2]);p=nest(ls);assert len(path(ls[0]))==2 and path(ls[0])[:1]==p and path(ls[2])==p
assert len(selection(ls,[ls[0]]))==3 and len(selection(ls,[ls[0]],p))==2
cp=copy.deepcopy(ls);clone_groups(cp);assert path(cp[0])!=path(ls[0]) and path(cp[0])[:1]==path(cp[2])
unnest(ls);assert path(ls[0])==g and not path(ls[2])
transform(ls,10,20,120,60,90);assert all(x['rotation']==90 for x in ls)
with tempfile.TemporaryDirectory() as td:
    root=Path(td);source=root/'photo.png';Image.new('RGB',(80,100),'red').save(source)
    mask=root/'mask.png';Image.new('L',(80,100),128).save(mask)
    d=dict(mode='Media + stats',media=str(source),layers=[layer('Image',image_path=str(source),mask_image=str(mask))],axis_variants={'Portrait':{'layers':[layer('Image',image_path=str(source))]}})
    pack=root/'sample.towerpack';assert not export_pack(pack,d);d2=import_pack(pack,root/'new');assert Path(d2['media']).read_bytes()==source.read_bytes();assert d2['layers'][0]['image_path']==d2['media'];assert Path(d2['layers'][0]['mask_image']).read_bytes()==mask.read_bytes()
    bad=root/'bad.towerpack'
    with zipfile.ZipFile(bad,'w') as z:z.writestr('manifest.json',json.dumps({'format':'TowerLCD portable','version':1,'design':{'layers':[],'media':'pack:assets/../bad'}}))
    try:import_pack(bad,root/'new');raise AssertionError('unsafe pack accepted')
    except ValueError:pass
    # Actual FFmpeg encode, GIF loop direction, trim and native landscape.
    opts=dict(width=480,height=128,left=10,top=5,right=0,bottom=0,fit='Fill',fps=6,speed=100,start=0,end=.9,loop='Reverse',crf=20)
    png=root/'still.png';make_copy(source,png,opts);assert Image.open(png).size==(480,128)
    gif=root/'loop.gif';frames=[Image.new('RGB',(80,100),c) for c in ('red','green','blue')];frames[0].save(gif,save_all=True,append_images=frames[1:],duration=300,loop=0)
    reverse=root/'reverse.mp4';make_copy(gif,reverse,opts);meta=probe(reverse);assert (meta['width'],meta['height'])==(480,128)
    ping=root/'ping.gif';make_copy(gif,ping,dict(opts,width=128,height=480,loop='Ping-pong'));m=probe(ping);assert (m['width'],m['height'])==(128,480) and m['duration']>.9
    from forge import thumb
    final=thumb(reverse);assert final and final.getpixel((final.width//2,final.height//2))[2]>150
print('Nested groups, numeric transform, portable asset roundtrip/security, native image crop, real FFmpeg reverse MP4 and ping-pong GIF passed.')

# Exercise the capture worker with a WASAPI-shaped mock, feeding genuine PCM
# through the callback and checking the worker stops capture on deactivation.
import types,threading
from sentinel_runtime import safe_json
opens=[];closes=[]
pcm=(np.column_stack((.6*np.sin(2*np.pi*1000*t),.2*np.sin(2*np.pi*250*t)))*32767).astype(np.int16).tobytes()
class MockStream:
    def __init__(self,callback):
        self.stop=threading.Event();self.thread=threading.Thread(target=self.run,args=(callback,),daemon=True);self.thread.start()
    def run(self,cb):
        while not self.stop.is_set():cb(pcm,8192,None,0);self.stop.wait(.08)
    def is_active(self):return not self.stop.is_set()
    def stop_stream(self):self.stop.set();self.thread.join(1)
    def close(self):closes.append(True)
class MockPA:
    def get_default_wasapi_loopback(self):return dict(isLoopbackDevice=True,defaultSampleRate=48000,maxInputChannels=2,index=6,name='Test WASAPI output')
    def open(self,**kw):
        assert kw['input_device_index']==6 and kw['input'] and kw['channels']==2
        opens.append(True);return MockStream(kw['stream_callback'])
    def terminate(self):pass
def wait_for(fn):
    for _ in range(70):
        if fn():return True
        time.sleep(.05)
    return False
with tempfile.TemporaryDirectory() as td:
    root=Path(td);sys.modules['pyaudiowpatch']=types.SimpleNamespace(PyAudio=MockPA,paInt16=8,paContinue=0);safe_json(root/'audio-settings.json',{'enabled':False})
    mon=sp.AudioMonitor(root)
    try:
        mon.set_active(True);time.sleep(.3);assert not opens
        safe_json(root/'audio-settings.json',{'enabled':True})
        assert wait_for(lambda:mon.snapshot.get('active')),mon.snapshot
        assert mon.snapshot['device']=='Test WASAPI output' and mon.snapshot['rms'][0]>mon.snapshot['rms'][1]
        assert wait_for(lambda:sp.read_status(root).get('active'))
        mon.set_active(False);assert wait_for(lambda:bool(closes));assert wait_for(lambda:not mon.snapshot.get('active'))
    finally:mon.close();sys.modules.pop('pyaudiowpatch',None)
print('Mock WASAPI PCM callback, opt-in, status publication and release after deactivation passed.')
