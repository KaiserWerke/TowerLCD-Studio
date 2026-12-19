"""Portable regression checks: recovery decisions, configuration safety, privacy, integrity."""
import copy,hashlib,json,os,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assurance_runtime as a
import sentinel_runtime as s
from velocity_runtime import ConfigReader
from release_archive import REQUIRED

w=a.CrashWindow()
assert not w.record(0,'Worker exited')
assert not w.record(1,'Manual reconnect')
assert not w.record(2,'Resume from sleep')
assert not w.record(3,'Playback watchdog timeout')
assert w.record(4,'Worker exited')
w.clear();assert not w.record(0,'Worker launch failed') and not w.record(121,'Worker launch failed') and not w.record(122,'Worker launch failed')
with tempfile.TemporaryDirectory() as td:
    root=Path(td);assert not a.safe_state(root)['active']
    a.set_safe_mode(root,True,'Repeated worker failures');assert a.safe_state(root)['active']
    a.set_safe_mode(root,False);assert not a.safe_state(root)['active']
    (root/a.SAFE_FILE).write_text('{bad');assert a.safe_state(root)['active']
    a.set_safe_mode(root,False)
    for _ in range(55):a.recovery_event(root,'Worker exited')
    assert len(s.read_json(root/'recovery-history.json')['events'])==50
    a.recovery_event(root,'C:/PRIVATE/USER')
    assert 'PRIVATE' not in (root/'recovery-history.json').read_text()
    raw=b'{ "mode":"Dashboard", "fps": 8, "name":"my private design" }\n'
    (root/'settings.json').write_bytes(raw);s.atomic_json(root/'presets-v06.json',{'my':'preset'})
    (root/'media.gif').write_bytes(b'ART');s.atomic_json(root/'workspace-prefs.json',{'scale':115,'theme':'Light'})
    orig=s.backup_configs(root)
    s.atomic_json(root/'settings.json',{'mode':'Dashboard','fps':9})
    damaged=s.backup_configs(root);(damaged/'settings.json').write_text('{"fps":12}')
    assert s.latest_saved(root,'settings.json')['fps']==8
    try:s.restore_snapshot(root,damaged);raise AssertionError('tampered backup accepted')
    except ValueError:pass
    assert s.read_json(root/'settings.json')['fps']==9
    fresh=s.backup_configs(root);assert fresh!=damaged and a.verified_snapshot(root,fresh)['settings.json']['fps']==9
    (root/'settings.json').write_bytes(raw)
    safe=a.reset_section(root,'workspace');assert s.read_json(root/'workspace-prefs.json')=={}
    assert s.read_json(safe/'workspace-prefs.json')['theme']=='Light'
    assert (root/'settings.json').read_bytes()==raw
    s.atomic_json(root/'profiles.json',{'enabled':True,'rules':[{'name':'PRIVATE'}]})
    b=a.reset_section(root,'profiles');assert not s.read_json(root/'profiles.json')['enabled'] and s.read_json(b/'profiles.json')['enabled']
    s.atomic_json(root/'draft-recovery.json',{'design':{'layers':[]}})
    backup=a.reset_section(root,'design')
    assert (backup/'settings.json').read_bytes()==raw and (backup/'draft-recovery.json').is_file()
    assert not (root/'draft-recovery.json').exists() and not s.read_json(root/'settings.json')['enabled']
    assert (root/'media.gif').read_bytes()==b'ART' and s.read_json(root/'presets-v06.json')=={'my':'preset'}
    original=(root/'settings.json').read_bytes()
    with patch.object(a,'atomic_json',side_effect=OSError('failed')):
        try:a.reset_section(root,'design');raise AssertionError('reset write error ignored')
        except OSError:pass
    assert (root/'settings.json').read_bytes()==original
    # A bad file must never return previously cached settings during the poll interval.
    p=root/'settings.json';t=[0.];reader=ConfigReader(p,clock=lambda:t[0]);reader.read()
    p.write_text('{bad');t[0]=1.
    for _ in range(2):
        try:reader.read();raise AssertionError('stale settings returned after corruption')
        except ValueError:pass
    # Report sanitization: source documents can contain arbitrary PII in all text fields.
    now=time.time();secret='C:\\SampleFolder\\PRIVATE\\secret.gif'
    s.atomic_json(root/'performance.json',{'updated':now,'profile':secret,'decode_p95_ms':12,'render_p95_ms':4,'usb_p95_ms':2,'frame_loops':10,'deadline_overruns':2})
    s.atomic_json(root/'process-totals.json',{'updated':now,'cpu_pct':4,'rss_mb':120,'pid':12345,'user':secret})
    s.atomic_json(root/'startup-status.json',{'state':secret,'ok':True,'shortcut':secret})
    d=a.diagnostic_report(root,{'last_recovery':secret,'restarts':3,'pid':12345},{'phase':'Playing','profile':secret,'error':secret,'sensors':{'source':secret,'state':'Connected','sensor_count':25}},True)
    encoded=json.dumps(d);assert 'PRIVATE' not in encoded and '12345' not in encoded and 'secret.gif' not in encoded
    assert d['performance']['slowest_stage']=='decode' and d['performance']['missed_budget_pct']==20 and d['sensor_count']==25
    assert a.performance_summary({'updated':now-50,'render_p95_ms':10},{},now)['render'] is None
    # File verification is non-mutating and recognizes absent/damaged payloads.
    assert a.installed_integrity(root)['state']=='unavailable'
    app=root/'app';app.mkdir()
    names=REQUIRED|{'TowerLCDMaintenance.exe'}
    for n in names:
        dest=app/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(n.encode())
    man={'version':s.VERSION,'files':{n:hashlib.sha256(n.encode()).hexdigest() for n in names}}
    s.atomic_json(app/'bundle-manifest.json',man)
    assert a.installed_integrity(root)['state']=='verified'
    (app/'TowerLCDStudio.exe').write_bytes(b'DAMAGED')
    (app/'tools'/'ffmpeg.exe').unlink()
    result=a.installed_integrity(root);assert result['state']=='damaged' and len(result['issues'])==2
    man['files']['../../private']=hashlib.sha256(b'x').hexdigest();s.atomic_json(app/'bundle-manifest.json',man)
    assert a.installed_integrity(root)['state']=='invalid manifest'
print('Assurance: crash thresholds, persisted safe mode, bounded history, verified backup fallback, selective reset/rollback, invalid settings, private report, stale timings and manifest verification passed.')
