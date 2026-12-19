import sys,tempfile,copy,subprocess,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from presets import CATALOG,LEGACY_NAMES,OVERLAYS,build
from curated_presets import CURATED_CATALOG,RETIRED,visible_builtins
import preset_index as pi
import refine_runtime as rr
from media_audit import audit,import_asset
from sentinel_runtime import safe_json,stop_installed
from tower_workflow import transform
def sig(n):return (n in OVERLAYS,tuple(tuple(l.get(k) for k in ('kind','x','y','w','h','sensor')) for l in build(n)[1]))
assert len(CATALOG)==345 and len(RETIRED)==83 and len(CURATED_CATALOG)==262
assert all(n in LEGACY_NAMES and r in LEGACY_NAMES and sig(n)==sig(r) for n,r in RETIRED.items())
old={n for n,*_ in CURATED_CATALOG if n in LEGACY_NAMES};assert len(old)==79 and len({sig(n) for n in old})==79
n=next(iter(RETIRED));key='built:'+n
assert n not in {x[0] for x in visible_builtins([key])}
assert n in {x[0] for x in visible_builtins([key],True)}
assert pi.design_for(key,{})['preset_name']==n
data={};pi.organize(data,[key],'Retro','Watch',True);assert pi.matches(n,key,data,'retro watch');pi.organize(data,[key],'Retro','Watch',False,True);assert not pi.matches(n,key,data,'watch')
with tempfile.TemporaryDirectory(prefix='towerlcd-99-') as tmp:
    root=Path(tmp);library=root/'library';library.mkdir()
    a=library/'a.gif';b=library/'b.gif';a.write_bytes(b'abc');b.write_bytes(b'abc');external=root/'outside.gif';external.write_bytes(b'abc');assert import_asset(library,external) in (a,b)
    cfg=dict(mode='Media + stats',media=str(a),layers=[dict(kind='Text',x=10,y=10,w=30,h=20,size=12)],fps=5,preset_key=key)
    safe_json(root/'settings.json',cfg);saved_settings=(root/'settings.json').read_bytes();j=rr.DraftJournal(root);j.start(cfg);cfg['layers'][0]['x']=99;assert j.poll(cfg)
    assert j.pending()['layers'][0]['x']==99
    ls=cfg['layers'];rr.restore_editor(cfg,j.pending());assert cfg['layers'] is ls
    assert (root/'settings.json').read_bytes()==saved_settings;j.commit(cfg);assert j.pending() is None
    pi.record_use(root,cfg);pi.record_use(root,cfg);assert pi.usage(root)[key]['count']==2
    result=audit(root,dict(media=str(library/'missing.gif')));assert len(result['duplicates'])==1 and str(b) in result['unreferenced'] and str(library/'missing.gif') in result['missing'];assert a.exists() and b.exists()
    layer=dict(cfg['layers'][0],lock_position=True,lock_size=True,lock_appearance=True);before=copy.deepcopy(layer);transform([layer],0,0,100,100,30);rr.update(layer,color='#ff0000',x=1,size=50);assert layer==before
    script=root/'tower.py';script.write_text('import time;time.sleep(90)')
    proc=subprocess.Popen([sys.executable,str(script)])
    try:
        time.sleep(.2)
        assert stop_installed(script,True,lambda:True,lambda p:(p.terminate() or True))
        assert proc.poll() is not None
    finally:
        if proc.poll() is None:proc.terminate();proc.wait()
print('Refine: curation, legacy compatibility, organization, draft, property locks, exact file audit and graceful-close path passed.')
