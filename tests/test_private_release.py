"""Exercise pipe-only readings, no hidden HTTP fallback, frozen role handling and offline staging."""
import json,os,sys,tempfile,subprocess,shutil,time
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import sensor_provider as sp
from sensor_data import parse_lhm
from app_launch import app_command,entrypoint
import offline_runtime as off
from install_runtime import Options,SetupError
from sentinel_runtime import atomic_json,read_json,VERSION

tree={'Text':'Computer','Children':[{'Text':'AMD Ryzen','HardwareId':'/amdcpu/0','Children':[{'Text':'CPU Package','Value':'52 °C','SensorId':'/amdcpu/0/temperature/0'}]},{'Text':'AMD Radeon RX 7600','HardwareId':'/gpu-amd/0','Children':[{'Text':'GPU Core','Value':'57 °C','SensorId':'/gpu-amd/0/temperature/0'}]}]}
with tempfile.TemporaryDirectory() as d:
    root=Path(d);fake=root/'reader.py'
    fake.write_text('import sys,json\nfor line in sys.stdin:\n if line.strip()=="sample":print('+repr(json.dumps({'ok':True,'protocol':1,'elevated':False,'tree':tree})) + ',flush=True)\n')
    called=[]
    def spawn(args,**kwargs):
        called.append(args)
        return subprocess.Popen([sys.executable,str(fake)],**kwargs)
    reader=sp.PrivateReader(path=fake,popen=spawn)
    with patch.object(sp,'legacy_tree',side_effect=AssertionError('No HTTP permitted')):
        provider=sp.SensorProvider(root,reader)
        for i in range(3):
            data,meta=provider.read();vals,_,_=parse_lhm(data)
            assert vals['CPU temperature']==52 and vals['GPU temperature']==57 and meta['source']=='Integrated (private)'
        assert len(called)==1
        child=reader.proc
        provider.close();assert child.poll() is not None
        atomic_json(root/'sensor-provider.json',{'mode':'off'})
        try:provider.read();raise AssertionError('off read')
        except RuntimeError:pass
        atomic_json(root/'sensor-provider.json',{'mode':'private'})
        bad=root/'bad.py';bad.write_text('import sys,time\nfor line in sys.stdin: time.sleep(20)\n')
        reader=sp.PrivateReader(path=bad,popen=lambda args,**kw:subprocess.Popen([sys.executable,str(bad)],**kw),timeout=.2,startup_timeout=.2)
        provider=sp.SensorProvider(root,reader)
        try:provider.read();raise AssertionError('timeout not enforced')
        except TimeoutError:assert reader.proc is None
        assert len(called)==1
    atomic_json(root/'sensor-provider.json',{'mode':'legacy'})
    with patch.object(sp,'legacy_tree',return_value=tree) as web:
        assert sp.SensorProvider(root).read()[1]['source']=='Legacy localhost HTTP'
        web.assert_called_once()
print('Private provider: real child pipes, reused session, no HTTP fallback, child exit on inactivity, bounded timeout, explicit legacy and off modes.')

with patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable',str(Path('/tmp/TowerLCDStudio.exe'))):
    assert app_command('tower.py','--engine')==['/tmp/TowerLCDStudio.exe','--engine']
    assert entrypoint('tower.py').endswith('TowerLCDStudio.exe')
assert app_command('tower.py','--worker')[1].endswith('tower.py')

# No installed Python is needed by this transaction, even if previous version used one.
with tempfile.TemporaryDirectory() as d:
    local=Path(d);root=local/'TowerLCD';root.mkdir();app=root/'app';app.mkdir()
    (app/'tower.py').write_text('OLD')
    (root/'settings.json').write_bytes(b'{"preset":"personal","fps":7}\n')
    old=(root/'settings.json').read_bytes();(root/'library').mkdir();(root/'library'/'mine.gif').write_bytes(b'GIF')
    source=local/'payload';source.mkdir()
    names=('TowerLCDStudio.exe','Startup.ps1','TowerLCD.ico','tools/ffmpeg.exe','tools/ffprobe.exe','SensorBridge.ps1','_internal/sensor-helper/TowerLCD.BridgeLauncher.exe','_internal/sensor-helper/TowerLCD.Sensors.exe','_internal/sensor-helper/LibreHardwareMonitorLib.dll')
    for n in names:
        p=source/n;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(n.encode())
    atomic_json(source/off.MANIFEST,off.make_bundle_manifest(source))
    setup=local/'TowerLCDSetup.exe';setup.write_bytes(b'SETUP')
    calls=[]
    def run(args,timeout=300,cwd=None):
        a=[str(x) for x in args];calls.append(a)
        if '-version' in a:return 0,'version ok'
        if 'powershell.exe' in a:return 0,json.dumps({'ok':True,'state':'valid'})
        raise AssertionError(a)
    with patch.object(off,'_stop',lambda *a:None):
        r=off.install(source,root,setup,Options(),run=run)
        assert r.python==app/'TowerLCDStudio.exe'
        assert (r.backup/'app'/'tower.py').read_text()=='OLD'
        assert (root/'settings.json').read_bytes()==old
        assert (root/'TowerLCDSetup.exe').read_bytes()==b'SETUP'
        assert read_json(root/'sensor-provider.json')['mode']=='private'
        assert read_json(root/'install-state.json')['runtime']=='bundled'
        assert all(Path(v).is_file() for v in read_json(root/'runtime-tools.json').values())
        assert any('-AppExe' in a for a in calls)
        assert not any('winget' in ' '.join(a) or 'pip' in a for a in calls)
        # Tampered payload must never replace the current one.
        (source/'TowerLCDStudio.exe').write_bytes(b'tampered')
        try:off.install(source,root,setup,Options(),run=run);raise AssertionError('tamper accepted')
        except SetupError:pass
        assert (app/'TowerLCDStudio.exe').read_bytes()==b'TowerLCDStudio.exe'
        assert (root/'settings.json').read_bytes()==old
        result=off.uninstall(source,root,setup,run=run)
        assert not app.exists() and (result.backup/'app'/'TowerLCDStudio.exe').is_file()
        assert (root/'library'/'mine.gif').read_bytes()==b'GIF' and (root/'settings.json').read_bytes()==old
print('Offline transaction: verified package, migrated source install, no package manager, preserved data, rejected tampering, archived uninstall.')
