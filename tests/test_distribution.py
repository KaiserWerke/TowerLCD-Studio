"""Online setup regressions: persist media paths, pinned dependencies, protected reader reuse."""
from pathlib import Path
import json,os,sys,tempfile,subprocess
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import install_runtime as ir
import bridge_runtime as br
from sentinel_runtime import atomic_json,read_json,VERSION
SRC=Path(__file__).resolve().parents[1]
# Never touch the real Windows Installed apps registration during these simulations.
registration=patch.object(ir,'register_uninstall');registration.start()

def versions(file):
    return {line.strip() for line in (SRC/file).read_text().splitlines() if line.strip() and not line.startswith('#')}
assert set(ir.CORE_PACKAGES)==versions('requirements.txt')
assert set(p for _,_,group in ir.OPTIONAL for p in group)==versions('requirements-optional.txt')
assert any(p.startswith('PySide6-Essentials==') for p in ir.CORE_PACKAGES)
assert not any(p.startswith('PySide6==') for p in ir.CORE_PACKAGES)

class Sim:
    def __init__(self,local,fail=False):
        self.local=local;self.calls=[];self.fail=fail
    def __call__(self,args,timeout=300,cwd=None):
        a=[str(x) for x in args];self.calls.append(a)
        if '-version' in a:
            return 0,Path(a[0]).stem+' version 9.1'
        if 'Gyan.FFmpeg' in a:
            assert '--exact' in a and '--source' in a and '--ignore-security-hash' not in a
            if self.fail:return 1,'simulated unavailable download'
            base=self.local/'Microsoft'/'WinGet'/'Links';base.mkdir(parents=True,exist_ok=True)
            for n in ('ffmpeg','ffprobe'):(base/(n+'.exe')).write_text('external dependency')
            return 0,'installed'
        if '-c' in a:return 0,'imports ok'
        if 'powershell.exe' in a:return 0,json.dumps({'ok':True,'state':'ready'})
        raise AssertionError(a)

for fail in (True,False):
    with tempfile.TemporaryDirectory() as td:
        local=Path(td);root=local/'TowerLCD';app=root/'app';tools=app/'tools';tools.mkdir(parents=True)
        base=local/'python.exe';base.write_text('Python')
        (app/'TowerLCDStudio.exe').write_text('previous private standalone')
        old={n:str(tools/(n+'.exe')) for n in ('ffmpeg','ffprobe')}
        for n in old.values():Path(n).write_text('embedded')
        atomic_json(root/'runtime-tools.json',old)
        atomic_json(root/'install-state.json',{'runtime':'bundled','version':'0.28.0 Open Source','startup':True})
        (root/'settings.json').write_bytes(b'{"mode":"Media","media":"personal.gif"}')
        (root/'personal.gif').write_bytes(b'GIF89a')
        sim=Sim(local,fail)
        # Also force app-local matches through PATH, testing both saved and PATH candidates.
        def which(name):return str(local/'winget.exe') if name=='winget.exe' else old.get(name)
        with patch.dict(os.environ,{'LOCALAPPDATA':str(local)}),patch.object(ir.shutil,'which',which):
            assert ir.find_tools(root,sim)==old
            assert ir.find_tools(root,sim,external_only=True)=={}
            if fail:
                try:ir.install(SRC,root,base,ir.Options(integrated=False),run=sim);raise AssertionError('unavailable download accepted')
                except ir.SetupError:pass
                assert (app/'TowerLCDStudio.exe').is_file()
                assert read_json(root/'runtime-tools.json')==old
            else:
                r=ir.install(SRC,root,base,ir.Options(integrated=False),run=sim)
                assert (app/'tower.py').is_file()
                assert (r.backup/'app'/'TowerLCDStudio.exe').is_file()
                assert all(Path(p).is_file() and ir.persistent_tool(p,root) for p in r.tools.values())
                assert read_json(root/'runtime-tools.json')==r.tools
                assert read_json(root/'install-state.json')['version']==VERSION
            assert (root/'personal.gif').read_bytes()==b'GIF89a'
            assert read_json(root/'settings.json')['media']=='personal.gif'
            assert any('Gyan.FFmpeg' in a for a in sim.calls)
        assert not list(root.glob('.setup-stage-*'))

# The offline builder can still use embedded FFmpeg. A source update with the
# optional media box unchecked does not retain soon-to-be-invalid paths.
with tempfile.TemporaryDirectory() as td:
    root=Path(td);tool=root/'app'/'tools'/'ffmpeg.exe';tool.parent.mkdir(parents=True);tool.touch()
    atomic_json(root/'runtime-tools.json',{'ffmpeg':str(tool)})
    sim=Sim(root)
    with patch.dict(os.environ,{'LOCALAPPDATA':str(root)}),patch.object(ir.shutil,'which',return_value=None):
        warnings=[]
        assert ir.prepare_media(root,ir.Options(media=False),sim,lambda *_:None,warnings,external_only=True)=={}
        assert warnings and not sim.calls
    # A symlink into app must not be treated as independent.
    alias=root/'external.exe'
    try:alias.symlink_to(tool)
    except OSError:pass
    else:assert not ir.persistent_tool(alias,root)

# Reuse only an identical, responding protected reader; version and permission
# checks still belong to the original bridge implementation.
class Reader:
    def __init__(self,result=None,error=None):self.result=result;self.error=error;self.closed=False
    def read(self):
        if self.error:raise self.error
        return self.result
    def close(self):self.closed=True
for info,reader,expected in [
    (None,Reader(),False),
    ({'version':'0.27.0'},Reader(),False),
    ({'version':br.SENSOR_BRIDGE_VERSION},Reader(({}, {'elevated':True})),True),
    ({'version':br.SENSOR_BRIDGE_VERSION},Reader(({}, {'elevated':False})),False),
    ({'version':br.SENSOR_BRIDGE_VERSION},Reader(error=TimeoutError('simulated stale reader')),False),
]:
    with patch.object(br,'bridge_info',return_value=info),patch.object(br,'BridgeReader',return_value=reader) as factory:
        assert br.compatible_reader_available()==expected
        if info and info['version']==br.SENSOR_BRIDGE_VERSION:assert factory.called and reader.closed
        else:assert not factory.called

# With a verified current reader the setup transaction skips building a new
# helper and any elevation request; user may still choose no advanced sensors.
with tempfile.TemporaryDirectory() as td:
    local=Path(td);root=local/'TowerLCD';app=root/'app';app.mkdir(parents=True)
    (app/'tower.py').write_text('old')
    base=local/'python.exe';base.touch()
    sim=Sim(local)
    with patch.object(br,'compatible_reader_available',return_value=True),patch.object(br,'prepare_bridge',side_effect=AssertionError('unnecessary permission')),patch.object(ir,'prepare_media',return_value={}):
        r=ir.install(SRC,root,base,ir.Options(),run=sim)
    assert read_json(root/'sensor-provider.json')['mode']=='private'
    assert not (app/'sensor-helper').exists()

# The explicit provider route does not inherit a configured extra index.
with tempfile.TemporaryDirectory() as td:
    log=Path(td)/'setup.log'
    proc=subprocess.CompletedProcess([],0,'ok')
    with patch.dict(os.environ,{'PIP_EXTRA_INDEX_URL':'https://example.invalid/simple','PIP_CONFIG_FILE':'other.ini'}),patch.object(ir.external,'run',return_value=proc) as run:
        ir.pip_install(ir.Runner(log),Path(sys.executable),ir.CORE_PACKAGES,'error')
        args=run.call_args.args[0];env=run.call_args.kwargs['env']
        assert args[args.index('--index-url')+1]=='https://pypi.org/simple'
        assert 'PIP_EXTRA_INDEX_URL' not in env and env['PIP_CONFIG_FILE']==os.devnull

registration.stop()
print('Distribution: version pins, source-only media migration, failed-download preservation, protected reader reuse, and isolated package-index configuration passed.')
