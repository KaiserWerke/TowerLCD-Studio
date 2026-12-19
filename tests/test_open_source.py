"""Source-gate, original graphic, portable share and private-data regression."""
import copy,hashlib,importlib.util,json,stat,sys,tempfile,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from install_runtime import verify_source,SetupError
from release_audit import audit_tree,audit_archive,ART
from release_provenance import source_archive
from tower_workflow import export_pack,import_pack
from presets import CATALOG

SRC=Path(__file__).resolve().parents[1]
report=audit_tree(SRC)
assert report['source_manifest_verified'] and report['embedded_executables']==0 and not report['public_binary_approved']
assert len(CATALOG)==345
for kind in ('prism','tube'):
    frames=[]
    for level in range(21):
        with Image.open(SRC/'assets'/kind/f'{level:02}.png') as im:
            assert im.size==(92,120) and im.mode=='RGBA'
            frames.append(im.tobytes())
    # Tube changes every two steps; the original level list remains 21 states.
    assert len(set(frames))>=11
with Image.open(SRC/'TowerLCD.ico') as im:assert im.size==(256,256)
with tempfile.TemporaryDirectory() as td:
    root=Path(td);manifest=verify_source(SRC);archive=root/'src.zip'
    source_archive(SRC,archive,manifest)
    assert audit_archive(archive)==report
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist())=={'TowerLCD/'+n for n in set(manifest['files'])|{'package-manifest.json'}}
    # Adding even a plausible private file cannot silently enter the release archive.
    with zipfile.ZipFile(archive,'a') as z:z.writestr('TowerLCD/settings.json','{}')
    try:audit_archive(archive);raise AssertionError('Unverified source member accepted')
    except SetupError:pass

    source=root/'my artwork.png';Image.new('RGB',(20,20),'#256d70').save(source)
    custom_font=root/'custom-font.ttf';custom_font.write_bytes(b'Dummy test content, not a real font')
    design={'mode':'Media + stats','media':str(source),'layers':[{'kind':'Image','image_path':str(source),'font':str(custom_font)},{'kind':'Image states','images':'asset:assets/prism/00.png|asset:assets/prism/20.png'}]}
    before=copy.deepcopy(design)
    package=root/'valid.towerpack'
    notes=export_pack(package,design)
    assert notes and 'name only' in notes[0]
    with zipfile.ZipFile(package) as z:
        raw=z.read('manifest.json');assert str(root).encode() not in raw
        packed=json.loads(raw)['design'];assert packed['media'].startswith('pack:assets/') and packed['layers'][0]['image_path']==packed['media']
        assert not any(n.endswith('.ttf') for n in z.namelist())
    decoded=import_pack(package,root/'local')
    assert Path(decoded['media']).read_bytes()==source.read_bytes() and decoded['layers'][0]['font']=='custom-font.ttf'
    assert decoded['layers'][1]['images']==design['layers'][1]['images'] and design==before
    assert import_pack(package,root/'local')==decoded # repeat import
    assert not export_pack(package,design,include_fonts=True)
    loaded=import_pack(package,root/'with-font');assert Path(loaded['layers'][0]['font']).read_bytes()==custom_font.read_bytes()
    missing={'mode':'Media','layers':[],'media':str(root/'absent.png')}
    assert export_pack(package,missing)
    with zipfile.ZipFile(package) as z:assert json.loads(z.read('manifest.json'))['design']['media']==''
    # Unknown, remote and absolute asset references must not escape the package.
    def rejected(design,extras=()):
        bad=root/'bad.towerpack';dest=root/'never-import'
        with zipfile.ZipFile(bad,'w') as z:
            z.writestr('manifest.json',json.dumps({'format':'TowerLCD portable','version':1,'design':design}))
            for name,value in extras:z.writestr(name,value)
        try:import_pack(bad,dest);raise AssertionError('Unsafe portable pack accepted')
        except (ValueError,zipfile.BadZipFile):pass
        assert not list((dest/'design-assets'/'packages').glob('*'))
    for value in ('https://example.invalid/image.png','//server/share/image.png','C:'+chr(92)+'temp'+chr(92)+'image.png','../image.png','asset:assets/prism/../../bad.png','pack:assets/../evil.png'):
        rejected({'layers':[],'media':value})
    rejected({'layers':[{'font':'//server/share/font.ttf'}]})
    rejected({'layers':[]},[('unreferenced.exe',b'NOT AN EXE')])
    name='assets/'+hashlib.sha256(b'correct').hexdigest()[:24]+'-photo.png'
    rejected({'layers':[],'media':'pack:'+name},[(name,b'incorrect')])
    name2='assets/'+hashlib.sha256(b'image2').hexdigest()[:24]+'-other.png'
    rejected({'layers':[{'image_path':'pack:'+name2}],'media':'pack:'+name},[(name,b'correct'),(name2,b'bad')])
    rejected({'layers':[],'media':'pack:'+name},[(name,b'correct'),(name.upper(),b'correct')])
    i=zipfile.ZipInfo(name);i.create_system=3;i.external_attr=(stat.S_IFLNK|0o777)<<16
    rejected({'layers':[],'media':'pack:'+name},[(i,b'/somewhere')])
print('Open Source: verified source archive, 345 layouts, reviewed artwork, font opt-in, share-safe references, hash-checked repeat import and malicious package rejection passed.')
