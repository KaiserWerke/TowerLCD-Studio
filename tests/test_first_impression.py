"""Setup transaction, dependency provisioning, preservation and sensor grouping."""
import json,os,sys,tempfile,shutil
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import install_runtime as ir
from sentinel_runtime import atomic_json,read_json,VERSION
from sensor_data import parse_lhm
SRC=Path(__file__).resolve().parents[1]
assert ir.verify_source(SRC)['version']==VERSION

def tool_files(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for n in ('ffmpeg','ffprobe'):(folder/(n+'.exe')).write_text(n)
    return {n:str(folder/(n+'.exe')) for n in ('ffmpeg','ffprobe')}

class Sim:
    def __init__(self,root,local,fresh=False,optional_failure=False,stop_failure=False):
        self.root=root;self.local=local;self.fresh=fresh;self.optional_failure=optional_failure;self.stop_failure=stop_failure;self.core=not fresh;self.music=not fresh;self.audio=not fresh;self.calls=[]
    def __call__(self,args,timeout=300,cwd=None):
        a=[str(x) for x in args];self.calls.append(a)
        if '-version' in a:return 0,Path(a[0]).stem+' version 8.1'
        if 'venv' in a:
            p=Path(a[-1])/'Scripts'/'python.exe';p.parent.mkdir(parents=True,exist_ok=True);p.write_text('managed interpreter');return 0,'venv'
        if 'pip' in a:
            if any(x.startswith('Pillow==') for x in a):self.core=True
            elif any(x.startswith('winrt-Windows.Media.Control==') for x in a):self.music=True
            elif any(x.startswith('PyAudioWPatch==') for x in a):
                if self.optional_failure:return 1,'optional audio unavailable'
                self.audio=True
            return 0,'pip'
        if 'Gyan.FFmpeg' in a:
            assert '--scope' in a and 'user' in a and '--exact' in a and '--ignore-security-hash' not in a
            tool_files(self.local/'Microsoft'/'WinGet'/'Links');return 0,'installed'
        if '-c' in a:
            code=a[a.index('-c')+1]
            if 'stop_installed' in code:return (1,'Studio is still open') if self.stop_failure else (0,'stopped')
            if 'import PIL' in code:return (0,'') if self.core else (1,'PIL missing')
            if 'import winrt.' in code:return (0,'') if self.music else (1,'winrt missing')
            if 'import numpy' in code:return (0,'') if self.audio else (1,'audio missing')
            return 0,''
        if 'powershell.exe' in a:return 0,json.dumps({'ok':True,'state':'shortcuts configured','disabled':False})
        raise AssertionError(a)

with tempfile.TemporaryDirectory() as td:
    local=Path(td);root=local/'TowerLCD';root.mkdir();base=local/'python.exe';base.write_text('python')
    (root/'app').mkdir();(root/'app'/'tower.py').write_text('OLD APP')
    raw=b'{ "mode": "Dashboard", "preset_name": "Personal Test", "fps": 9 }\n'
    (root/'settings.json').write_bytes(raw)
    (root/'draft-recovery.json').write_text('{"design":{"name":"draft"}}')
    (root/'presets-v06.json').write_text('{"custom":{"my design":{}}}')
    (root/'profiles.json').write_text('{"rules":[{"name":"my game"}]}')
    (root/'device-output.json').write_text('{"output":"physical"}')
    (root/'library').mkdir();(root/'library'/'personal.gif').write_bytes(b'personal media')
    atomic_json(root/'runtime-tools.json',tool_files(local/'existing-bin'))
    sim=Sim(root,local)
    result=ir.install(SRC,root,base,ir.Options(startup=False,desktop=False),run=sim)
    assert result.python==base and result.backup
    assert (result.backup/'app'/'tower.py').read_text()=='OLD APP'
    assert (result.backup/'settings'/'settings.json').read_bytes()==raw
    assert (result.backup/'settings'/'draft-recovery.json').exists()
    assert (root/'settings.json').read_bytes()==raw and (root/'library'/'personal.gif').read_bytes()==b'personal media'
    assert read_json(root/'install-state.json')['startup'] is False
    assert not any('pip' in a or 'Gyan.FFmpeg' in a or 'venv' in a for a in sim.calls)
    assert any('-NoStartup' in a and '-NoDesktop' in a and '-StartMenu' in a for a in sim.calls)
    assert ir.verify_source(root/'app')['version']==VERSION
    # A close failure leaves the current program and personal files unmodified.
    prior=(root/'app'/'tower.py').read_bytes();before=(root/'install-state.json').read_bytes()
    try:ir.install(SRC,root,base,ir.Options(),run=Sim(root,local,stop_failure=True));raise AssertionError('should fail')
    except ir.SetupError:pass
    assert (root/'app'/'tower.py').read_bytes()==prior and (root/'install-state.json').read_bytes()==before
    assert not list(root.glob('.setup-stage-*'))
    # Inject metadata failure after the program directory has been switched.
    stage=ir.stage_app(SRC,root)
    (stage/'tower.py').write_text('SIMULATED NEW')
    real=ir.atomic_json
    def fail_on_tools(p,data):
        if p.name=='runtime-tools.json':raise OSError('simulated disk error')
        real(p,data)
    with patch.object(ir,'atomic_json',fail_on_tools):
        try:ir.swap_app(root,stage,{'install-state.json':{'version':'new'},'runtime-tools.json':{}});raise AssertionError('expected failure')
        except OSError:pass
    assert (root/'app'/'tower.py').read_bytes()==prior and (root/'install-state.json').read_bytes()==before
    assert (root/'settings.json').read_bytes()==raw
    # Uninstall archives the active program and never deletes personal data.
    removed=ir.uninstall(root/'app',root,base,run=sim)
    assert not (root/'app').exists() and (removed.backup/'app'/'tower.py').exists()
    assert (root/'settings.json').read_bytes()==raw and (root/'library'/'personal.gif').exists()
    assert any('-Remove' in a for a in sim.calls) and not (root/'install-state.json').exists()
    print('Upgrade: exact prior files, user-config bytes and media retained; no downloads; startup choice honored; stop failure and swap rollback; safe uninstall.')

with tempfile.TemporaryDirectory() as td:
    local=Path(td);root=local/'TowerLCD';root.mkdir();base=local/'python.exe';base.write_text('python')
    sim=Sim(root,local,fresh=True,optional_failure=True)
    with patch.dict(os.environ,{'LOCALAPPDATA':str(local)}),patch.object(ir.shutil,'which',lambda name: str(local/'winget.exe') if name=='winget.exe' else None):
        result=ir.install(SRC,root,base,ir.Options(),run=sim)
    assert result.python==root/'runtime'/'Scripts'/'python.exe' and len(result.tools)==2
    assert any('Gyan.FFmpeg' in a for a in sim.calls) and any('venv' in a for a in sim.calls)
    assert any('audio' in w.lower() for w in result.warnings)
    assert not (root/'settings.json').exists(),'installer should not initialize designs'
    assert read_json(root/'install-state.json')['python']==str(result.python)
    print('Fresh install simulation: private runtime, required and optional package checks, WinGet media provisioning, optional failure warning, no premature configuration.')
    corrupt=local/'corrupt';shutil.copytree(SRC,corrupt,ignore=shutil.ignore_patterns('__pycache__'))
    (corrupt/'tower.py').write_text('tampered')
    try:ir.stage_app(corrupt,root);raise AssertionError('invalid package accepted')
    except ir.SetupError:pass

def hw(name,kind,items):
    return {'Text':name,'HardwareId':kind,'Children':[{'Text':n,'Value':v,'SensorId':kind+'/'+str(i)} for i,(n,v) in enumerate(items)]}
intel=hw('Intel Core i7-14700K','/intelcpu/0',[('CPU Package','53 °C'),('CPU Total','17 %')])
nvidia=hw('NVIDIA GeForce RTX 4070','/gpu-nvidia/0',[('GPU Core','60 °C'),('GPU Core','40 %')])
intel_gpu=hw('Intel UHD Graphics','/gpu-intel/0',[('GPU Core','32 °C'),('GPU Core','1 %')])
vals,_,meta=parse_lhm({'Text':'Computer','Children':[intel,nvidia,intel_gpu]})
assert vals['CPU temperature']==53 and vals['GPU temperature']==60 and vals['GPU load']==40
assert 'RTX 4070' in meta['GPU temperature'] and '/gpu-intel/0/0 | GPU Core' in vals
amd=hw('AMD Radeon RX 7600','/gpu-amd/0',[('GPU Core','57 °C'),('GPU Core','25 %')])
vals,_,meta=parse_lhm({'Text':'Computer','Children':[intel,nvidia,amd]})
assert vals['GPU temperature']==57 and vals['GPU load']==25 and '7600' in meta['GPU temperature']
print('Intel CPU, NVIDIA/AMD/Intel GPU discovery, RX 7600 preference, raw sensor keys and matched-device aliases verified.')
