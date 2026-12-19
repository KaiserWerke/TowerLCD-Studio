"""Exercise real engine output switching with fake Windows runtime and HID."""
import os,sys,tempfile,time,types
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from display_devices import PHYSICAL,VIRTUAL,write_target
class Finished(BaseException):pass
class Component:
    snapshot=({}, {}, {})
    def __init__(self,*a,**kw):pass
    def close(self):pass
    def set_active(self,*a):pass
    def requested(self):return False
    def needs_thermal(self):return False
    def resolve(self,*a):return 'Slide 1',dict(mode='Dashboard',fps=5,quality=65,background='#111111',layers=[])
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    import tower,profile_rules,nexus_music,nexus_sources,spectrum,core_runtime
    from sentinel_runtime import atomic_json
    root=tower.ROOT;atomic_json(tower.CONFIG,{'enabled':True,'fps':5,'mode':'Dashboard'})
    calls=[];opened=[];played=[];wide='virtual-800x480'
    class Panel:
        def __init__(self,target):self.output_target=target
        def __enter__(self):
            assert not opened,'overlapping sessions'
            calls.append(('open',self.output_target));opened.append(self.output_target);return self
        def __exit__(self,*_):
            assert opened.pop()==self.output_target;calls.append(('close',self.output_target))
    def play(scene,monitor,unchanged,name,lcd_factory=None,**kw):
        with lcd_factory() as output:
            target=output.output_target;played.append(target)
            assert unchanged()
            from display_devices import target_size
            from display_orientation import canvas_size
            assert canvas_size(scene)==target_size(target)
            if len(played)==3:raise Finished
            write_target(root,wide if target==PHYSICAL else PHYSICAL)
            time.sleep(.29)
            assert not unchanged(),'target change failed to interrupt playback'
    kernel=types.SimpleNamespace(CreateMutexW=Mock(return_value=1),GetLastError=Mock(return_value=0),CloseHandle=Mock())
    with patch.object(tower.ctypes,'windll',types.SimpleNamespace(kernel32=kernel),create=True),patch.object(tower,'Monitor',Component),patch.object(profile_rules,'Runtime',Component),patch.object(nexus_music,'MusicMonitor',Component),patch.object(nexus_sources,'Sources',Component),patch.object(spectrum,'AudioMonitor',Component),patch.object(core_runtime,'SensorChannel',Component),patch.object(tower,'make_device',Panel),patch.object(tower,'play',play):
        try:tower.engine('test-switch')
        except Finished:pass
    assert played==[PHYSICAL,wide,PHYSICAL],played
    assert calls==[('open',PHYSICAL),('close',PHYSICAL),('open',wide),('close',wide),('open',PHYSICAL),('close',PHYSICAL)],calls
    assert not opened
    print('Real engine switches persistent slideshow session physical → virtual → physical, with no overlapping output connections.')
