"""Test actual profile runtime thread, failure isolation and profile precedence."""
import sys,time,tempfile,types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import profile_rules as pr
import adaptive_rules as ar
from sentinel_runtime import safe_json,read_json
from nexus_music import SAMPLE
from velocity_render import FrameRenderer
def wait(fn):
    for i in range(60):
        if fn():return True
        time.sleep(.1)
    return False
def rule(kind,target,priority,**kw):
    return dict(ar.new_rule(),kind=kind,target=target,priority=priority,**kw)
def config(*rules):
    return dict(pr.default_config(),enabled=True,hold_seconds=0,rules=list(rules),designs={n:{'mode':'Dashboard','background':'#ffffff','layers':[]} for n in ('Warcraft','Photoshop','Thermal','Night')},overrides={'Warcraft':{'fps':9,'brightness':40}})
base=dict(enabled=True,mode='Dashboard',fps=5,layers=[],background='#202020')
game=rule('Foreground application','Warcraft',70,match=r'C:\Games\World of Warcraft\Wow.exe',interrupt_music=True)
creative=rule('Running application','Photoshop',50,match='Photoshop.exe')
thermal=rule('CPU temperature','Thermal',100,threshold=50,hysteresis=4)
schedule=rule('Time range','Night',20,start='00:00',end='00:00')
broken=rule('Time range','Bad','invalid',start='00:00',end='00:00')
c=config(game,creative,thermal,schedule,broken)
with tempfile.TemporaryDirectory() as td:
    root=Path(td);safe_json(root/'profiles.json',c)
    fg=['Wow.exe'];running=['photoshop.exe']
    fake=types.SimpleNamespace(process_iter=lambda *a,**k:[types.SimpleNamespace(info=dict(name=n)) for n in running])
    def activity(_):
        if fg[0]=='FAIL':raise OSError('Simulated foreground failure')
        return fg[0],0,''
    with patch('profile_rules.windows_activity',side_effect=activity):
        rt=pr.Runtime(root,fake)
        try:
            assert wait(lambda:rt.state[0]=='Warcraft'),rt.state
            name,scene=rt.resolve(base,dict(SAMPLE,state='Playing'));assert name=='Warcraft' and scene['fps']==9 and scene['display_brightness']==40
            # actual software dim output, not just a config value
            frame,_=FrameRenderer().update(None,scene);assert frame.getpixel((0,0))==(102,102,102)
            rt.resolve(base,readings={'CPU temperature':52});assert wait(lambda:rt.state[0]=='Thermal')
            rt.resolve(base,readings={'CPU temperature':48});time.sleep(.65);assert rt.state[0]=='Thermal'
            rt.resolve(base,readings={'CPU temperature':45});assert wait(lambda:rt.state[0]=='Warcraft')
            fg[0]='FAIL';assert wait(lambda:rt.state[0]=='Photoshop'),rt.state
            running.clear();assert wait(lambda:rt.state[0]=='Night')
            assert wait(lambda:(read_json(root/'profile-status.json',{}) or {}).get('profile')=='Night')
            status=read_json(root/'profile-status.json',{})
            assert status['enabled'] and any('Foreground detection' in q for q in status['errors'])
            assert any('Invalid rule' in q['reason'] for q in status['rule_checks'])
            # Windows file-lock or status reporting failure may not change matching.
            with patch('sentinel_runtime.safe_json',return_value=False):
                fg[0]='Wow.exe';assert wait(lambda:rt.state[0]=='Warcraft')
            c['enabled']=False;safe_json(root/'profiles.json',c);assert wait(lambda:rt.state[0]=='Manual')
        finally:rt.close()
print('Threaded profiles: exact executable/path, running app, schedule, thermal hysteresis, music priority, dim/FPS, malformed rule isolation, foreground failure and status-write failure passed.')
