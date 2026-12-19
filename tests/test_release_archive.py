"""Private packaging preview checks, with no Windows or hardware dependency."""
import sys,json,tempfile,zipfile,stat,shutil
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import release_archive as ra,offline_runtime as off
from install_runtime import SetupError,Options
from sentinel_runtime import atomic_json,read_json
from bridge_runtime import prepare_bridge
import installer
from release_provenance import source_archive
import install_runtime as ir

def reject(fn):
    try:fn()
    except SetupError:return
    raise AssertionError('Unsafe/corrupt package accepted')

with tempfile.TemporaryDirectory() as d:
    p=Path(d);payload=p/'payload';payload.mkdir();root=p/'TowerLCD';root.mkdir()
    for name in ra.REQUIRED|{'TowerLCDMaintenance.exe','_internal/sub/resources/file.txt'}:
        f=payload/name;f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(name.encode())
    atomic_json(payload/ra.MANIFEST,off.make_bundle_manifest(payload))
    archive=p/'payload.zip';ra.create_archive(payload,archive)
    staged=off.stage_bundle(archive,root)
    assert off.verify_bundle(staged)==ra.verify_archive(archive)
    shutil.rmtree(staged)
    with patch.object(sys,'frozen',True,create=True),patch.object(sys,'_MEIPASS',str(p),create=True):
        assert installer.package_source()==archive
        assert installer.verify_setup_package(archive)
    # Source updates preserve personal files even when the hardware permission is declined.
    app=root/'app';app.mkdir();(app/'tower.py').write_text('previous source')
    (root/'settings.json').write_bytes(b'{"theme":"Mine","fps":9}')
    (root/'library').mkdir();(root/'library'/'hero.gif').write_bytes(b'MINE')
    calls=[]
    def run(args,timeout=300,cwd=None):
        a=[str(x) for x in args];calls.append(a)
        if '-version' in a:return 0,'ok'
        if 'powershell.exe' in a:return 0,json.dumps({'ok':True,'state':'valid'})
        raise AssertionError(a)
    base=p/'TowerLCDSetup.exe';base.write_bytes(b'BIG INSTALLER')
    with patch.object(off,'_stop',lambda *x:None),patch('bridge_runtime.prepare_bridge',side_effect=AssertionError('Opt-out must not elevate')):
        result=off.install(archive,root,base,Options(integrated=False),run=run)
    assert (root/'TowerLCDSetup.exe').read_bytes()==b'TowerLCDMaintenance.exe'
    assert read_json(root/'sensor-provider.json')['mode']=='off'
    assert read_json(root/'install-state.json')['integrated'] is False
    assert (result.backup/'app'/'tower.py').read_text()=='previous source'
    assert (root/'settings.json').read_bytes()==b'{"theme":"Mine","fps":9}'
    assert (root/'library'/'hero.gif').read_bytes()==b'MINE'
    assert not any('winget' in ' '.join(a) or 'pip' in a for a in calls)
    with zipfile.ZipFile(archive) as z:members={i.filename:z.read(i) for i in z.infolist()}
    # Reject case collisions, traversal, Windows device names and directory/file collisions.
    def bad_archive(name,value=b'BAD'):
        bad=p/'bad.zip'
        with zipfile.ZipFile(bad,'w') as z:
            for n,v in members.items():z.writestr(n,v)
            z.writestr(name,value)
        reject(lambda:off.stage_bundle(bad,root))
        assert not list(root.glob('.setup-stage-*'))
    for name in ['../escaped.exe','/absolute','C:/outside','a\\b','TOOLS/FFMPEG.EXE','NUL.txt','bad.','bad ','tools','stream:bad']:
        bad_archive(name)
    bad=p/'altered.zip'
    with zipfile.ZipFile(bad,'w') as z:
        for n,v in members.items():z.writestr(n,b'ALTERED' if n=='TowerLCDStudio.exe' else v)
    with patch.object(off,'_stop',side_effect=AssertionError('Do not stop installed app before verification')):
        reject(lambda:off.install(bad,root,base,Options(),run=run))
    assert (app/'TowerLCDStudio.exe').read_bytes()==b'TowerLCDStudio.exe'
    assert (root/'settings.json').read_bytes()==b'{"theme":"Mine","fps":9}'
    assert not list(root.glob('.setup-stage-*'))
    # Wrong version is refused.
    wrong=json.loads(members[ra.MANIFEST]);wrong['version']='0.00.0'
    with zipfile.ZipFile(bad,'w') as z:
        for n,v in members.items():z.writestr(n,json.dumps(wrong) if n==ra.MANIFEST else v)
    reject(lambda:ra.verify_archive(bad))
    # Symlink entry is refused before copying.
    with zipfile.ZipFile(bad,'w') as z:
        for n,v in members.items():
            if n=='TowerLCDStudio.exe':
                i=zipfile.ZipInfo(n);i.create_system=3;i.external_attr=(stat.S_IFLNK|0o777)<<16;z.writestr(i,'../escape.exe')
            else:z.writestr(n,v)
    reject(lambda:ra.verify_archive(bad))
    assert not (p/'escaped.exe').exists()
    with patch.object(off,'_stop',lambda *x:None):
        r=off.uninstall(payload,root,base,run=run)
    assert not app.exists() and (r.backup/'app'/'TowerLCDStudio.exe').is_file()
    assert (root/'library'/'hero.gif').read_bytes()==b'MINE'
print('One-file payload: embedded source detected, verified staging, standard-user opt-out adds no elevation, small maintenance, settings/media preservation, tampering and 10 unsafe path cases rejected, wrong versions & symlinks rejected, uninstall works.')
