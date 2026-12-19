"""Source-only public release archive is repeatable and excludes private files."""
import hashlib,sys,tempfile,zipfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from install_runtime import SOURCE,verify_source,SetupError
from release_audit import audit_archive
from public_release import build,digest

with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    a,s,report=build(output=root/'one')
    b,t,report2=build(output=root/'two')
    assert a.name==b.name and s.name==t.name and report==report2
    assert a.read_bytes()==b.read_bytes() and s.read_bytes()==t.read_bytes()
    assert s.read_text().split()[0]==digest(a)
    assert s.read_text().split()[1]==a.name
    assert not report['public_binary_approved'] and report['embedded_executables']==0
    with zipfile.ZipFile(a) as z:
        names=set(z.namelist())
        assert all(n.startswith('TowerLCD/') for n in names)
        assert not any(n.lower().endswith(('.exe','.dll','.pyd','.pdb','.whl','.log','.towerpack')) for n in names)
        assert not any('/.git/' in n or '/__pycache__/' in n for n in names)
        assert {'TowerLCD/Install.cmd','TowerLCD/LICENSE','TowerLCD/.github/workflows/checks.yml',
                'TowerLCD/docs/portrait-preview.png','TowerLCD/docs/music-preview.png'}<=names
        assert z.testzip() is None
        z.extractall(root/'extracted')
    source=root/'extracted'/'TowerLCD'
    assert verify_source(source)==verify_source(SOURCE)
    assert audit_archive(a)==report
    # A private settings file or log beside the reviewed root must not be packed.
    (source/'settings.json').write_text('{"private-test":true}')
    (source/'setup.log').write_text('private test log')
    c,u,_=build(source,root/'three')
    assert c.read_bytes()==a.read_bytes()
    (source/'tower.py').write_text('tampered')
    try:build(source,root/'bad');raise AssertionError('tampered source was accepted')
    except SetupError:pass
    assert not (root/'bad'/a.name).exists()
    # Avoid silently replacing a different archive of the same version.
    dest=root/'collision';dest.mkdir();(dest/a.name).write_bytes(b'other file')
    try:build(output=dest);raise AssertionError('archive collision accepted')
    except SetupError:pass
    assert (dest/a.name).read_bytes()==b'other file'

print('Public release: byte-identical repeat package, checksum, extraction, manifest, private-file exclusion, tamper and overwrite guards passed.')
