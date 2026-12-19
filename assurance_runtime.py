"""Local reliability controls. Never modifies a driver or transmits diagnostics."""
from __future__ import annotations
import hashlib,json,math,os,re,shutil,time,uuid
from pathlib import Path
from collections import deque
from sentinel_runtime import VERSION,read_json,atomic_json,safe_json,CONFIG_FILES

SAFE_FILE='assurance-mode.json'
SAFE_REASONS=('Manual safe mode','Repeated worker failures','Repeated launch failures','Invalid playback configuration','Repeated render failures')
RECOVERY_REASONS=('Startup','Worker exited','Playback watchdog timeout','Manual reconnect','Resume from sleep','Resume / long system pause','Safe mode entered','Safe mode cleared','Worker launch failed')
class CrashWindow:
    """Three failures in two minutes; no penalty for manual reconnect or sleep."""
    def __init__(self,limit=3,seconds=120):
        self.limit=limit;self.seconds=seconds;self.events=deque()
    def clear(self):self.events.clear()
    def record(self,now,cause):
        while self.events and now-self.events[0]>self.seconds:self.events.popleft()
        if cause not in ('Worker exited','Playback watchdog timeout','Worker launch failed'):return False
        self.events.append(now)
        return len(self.events)>=self.limit

def safe_state(root):
    path=Path(root)/SAFE_FILE
    v=read_json(path)
    # Invalid explicit control state is fail-closed, not an unexpected hardware start.
    if v is None:return {'active':path.exists(),'reason':'Invalid playback configuration' if path.exists() else ''}
    if type(v.get('active')) is not bool:return {'active':True,'reason':'Invalid playback configuration'}
    active=v['active']
    return {'active':active,'reason':v.get('reason') if active and v.get('reason') in SAFE_REASONS else 'Manual safe mode' if active else ''}

def set_safe_mode(root,active,reason='Manual safe mode'):
    if active and reason not in SAFE_REASONS:raise ValueError('Unknown recovery reason')
    # Cancel an outstanding audition so it cannot unexpectedly play on resume.
    # Do not touch the user's design configuration.
    root=Path(root)
    atomic_json(root/SAFE_FILE,{'active':bool(active),'reason':reason if active else '', 'updated':time.time()})
    if (root/'try-lcd.json').exists():
        safe_json(root/'try-lcd.json',{'token':uuid.uuid4().hex,'created':time.time(),'cancel':True})

def recovery_event(root,cause):
    if cause not in RECOVERY_REASONS:return
    path=Path(root)/'recovery-history.json';old=read_json(path,{}) or {}
    events=old.get('events',[])
    if not isinstance(events,list):events=[]
    events=[v for v in events if isinstance(v,dict) and v.get('reason') in RECOVERY_REASONS and isinstance(v.get('time'),(int,float))]
    safe_json(path,{'events':(events+[{'time':time.time(),'reason':cause}])[-50:]})

def verified_snapshot(root,selected):
    """Read and hash all bytes before returning any individual backup file."""
    base=(Path(root)/'backups').resolve();selected=Path(selected)
    if selected.is_symlink() or selected.resolve().parent!=base or not selected.name.startswith('snapshot-'):raise ValueError('Choose a TowerLCD snapshot in the backups folder.')
    manifest=read_json(selected/'manifest.json',{}) or {};files=manifest.get('files')
    if not isinstance(files,list) or not files or len(set(x for x in files if isinstance(x,str)))!=len(files) or any(not isinstance(n,str) or n not in CONFIG_FILES for n in files):
        raise ValueError('Invalid backup manifest')
    data={};checksum=hashlib.sha256()
    for name in sorted(files):
        path=selected/name
        if path.is_symlink() or not path.resolve().is_relative_to(selected.resolve()):raise ValueError('Unsafe backup file')
        raw=path.read_bytes();value=json.loads(raw)
        if not isinstance(value,dict):raise ValueError('Invalid backup file: '+name)
        data[name]=value;checksum.update(name.encode()+b'\0'+raw)
    if checksum.hexdigest()!=manifest.get('sha256'):raise ValueError('Backup checksum mismatch')
    return data

RESET_LABELS={'workspace':'Interface layout and theme','profiles':'Automatic profiles and application rules','design':'Current applied design and editor draft'}
def reset_section(root,section):
    """Archive exact affected files, then reset only the selected section.
    Never touches saved preset collections, media, device selection or sensors.
    """
    root=Path(root)
    if section=='workspace':changes={'workspace-prefs.json':{}}
    elif section=='profiles':
        from profile_rules import default_config
        changes={'profiles.json':default_config()}
    elif section=='design':
        from profile_rules import default_design
        changes={'settings.json':{**default_design('Desktop'),'enabled':False,'fps':5,'quality':65,'fit':'Fill','rotation':0},'draft-recovery.json':None}
    else:raise ValueError('Unknown reset section')
    safety=root/'backups'/('before-reset-'+section+'-'+uuid.uuid4().hex[:12]);safety.mkdir(parents=True)
    for name in changes:
        p=root/name
        if p.exists():
            if p.is_symlink() or not p.is_file():raise ValueError('Unexpected configuration file: '+name)
            shutil.copy2(p,safety/name)
    try:
        for name,value in changes.items():
            if value is None:(root/name).unlink(missing_ok=True)
            else:atomic_json(root/name,value)
    except BaseException:
        for name in changes:
            old=safety/name;dest=root/name
            if old.exists():
                t=root/('.reset-rollback-'+uuid.uuid4().hex);shutil.copy2(old,t);t.replace(dest)
            else:dest.unlink(missing_ok=True)
        raise
    return safety

def installed_integrity(root,progress=lambda current,total:None):
    """Read-only check against the installed build's own manifest.
    An integrity check is not a digital signature or a malware scan.
    """
    from release_archive import validate_names,REQUIRED,MAX_FILES,MAX_MANIFEST
    app=Path(root)/'app'
    bundled=(app/'bundle-manifest.json').is_file()
    manifest=app/('bundle-manifest.json' if bundled else 'package-manifest.json')
    if not manifest.is_file() or manifest.stat().st_size>MAX_MANIFEST:return {'state':'unavailable','checked':0,'issues':[]}
    try:
        obj=read_json(manifest,{}) or {};entries=obj.get('files')
        if not isinstance(entries,dict) or not entries or len(entries)>MAX_FILES or obj.get('version')!=VERSION:raise ValueError('Manifest version or format mismatch')
        validate_names(list(entries))
        required=REQUIRED|{'TowerLCDMaintenance.exe'} if bundled else {'tower.py','studio.py','sentinel_runtime.py','assurance_runtime.py','thermaltake_lcd.py'}
        if not required<=set(entries) or any(not isinstance(v,str) or not re.fullmatch(r'[0-9a-f]{64}',v) for v in entries.values()):raise ValueError('Invalid package inventory')
    except (ValueError,TypeError,RuntimeError):return {'state':'invalid manifest','checked':0,'issues':[]}
    issues=[];total=len(entries)
    for i,(name,digest) in enumerate(entries.items(),1):
        p=app/name
        try:
            if p.is_symlink() or not p.resolve().is_relative_to(app.resolve()) or not p.is_file():issues.append((name,'missing or unsafe'))
            else:
                with p.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
                if actual!=digest:issues.append((name,'changed'))
        except OSError:issues.append((name,'unreadable'))
        if i==total or i%25==0:progress(i,total)
    return {'state':'damaged' if issues else 'verified','checked':total,'issues':issues}

def number(v):
    return round(v,2) if type(v) in (int,float) and 0<=v<=1e12 and math.isfinite(v) else None
def recent(obj,now=None,age=10):
    stamp=number(obj.get('updated'));now=time.time() if now is None else now
    return stamp is not None and -2<=now-stamp<=age

def performance_summary(stats,totals,now=None):
    """Only measured stage timings, never speculative per-widget profiling."""
    if not recent(stats,now):stats={}
    if not recent(totals,now):totals={}
    stages={key:number(stats.get(key+'_p95_ms')) for key in ('decode','render','usb')}
    loops=number(stats.get('frame_loops'));over=number(stats.get('deadline_overruns'))
    valid={k:v for k,v in stages.items() if v is not None}
    return {**stages,'slowest_stage':max(valid,key=valid.get) if valid else None,
            'work_p95_ms':number(stats.get('work_p95_ms')),'missed_budget_pct':round(min(100,100*over/loops),1) if loops and over is not None else None,
            'target_fps':number(stats.get('target_fps')),'output_fps':number(stats.get('usb_fps')),
            'cpu_pct':number(totals.get('cpu_pct')),'rss_mb':number(totals.get('rss_mb'))}

def diagnostic_report(root,guard,health,ffmpeg_available):
    """Explicit allowlist. No raw strings, filenames, paths, titles, PIDs, rules,
    user names, device serials, log lines, network info, song names or screenshots."""
    root=Path(root)
    from display_devices import read_target,target_size,is_virtual
    target=read_target(root)
    phases=('Starting','Loading settings','Connecting LCD','Opening virtual LCD','Switching output','Preparing design','Preparing slide','Decoding media','Rendering','Sending frame','USB heartbeat','Output heartbeat','Playing','Retrying','Paused','Waiting for design')
    errors=('USB busy','LCD disconnected','USB communication','Media / FFmpeg','Configuration','Playback','Virtual output')
    sensor_states=('Connected','No hardware readings','Reconnecting','Windows metrics only','Connecting','Inactive')
    sensor=health.get('sensors',{}) if isinstance(health.get('sensors'),dict) else {}
    startup=read_json(root/'startup-status.json',{}) or {}
    perf=performance_summary((read_json(root/'performance.json',{}) or {}) if health else {},read_json(root/'process-totals.json',{}) or {})
    last=guard.get('last_recovery');mode=safe_state(root)
    events=(read_json(root/'recovery-history.json',{}) or {}).get('events',[])
    history=[e['reason'] for e in events[-10:] if isinstance(e,dict) and e.get('reason') in RECOVERY_REASONS] if isinstance(events,list) else []
    return {'version':VERSION,'output':{'type':'virtual' if is_virtual(target) else 'physical','size':list(target_size(target))},
            'safe_mode':mode,'supervisor_active':bool(guard),'worker_active':bool(health),
            'phase':health.get('phase') if health.get('phase') in phases else None,
            'error_category':health.get('error_type') if health.get('error_type') in errors else None,
            'recoveries':number(guard.get('restarts')),'last_recovery':last if last in RECOVERY_REASONS else None,'recent_recoveries':history,
            'acknowledged_frames':number(health.get('acknowledged_frames')),'virtual_frames':number(health.get('virtual_frames')),
            'sensor_state':sensor.get('state') if sensor.get('state') in sensor_states else None,'sensor_count':number(sensor.get('sensor_count')),
            'ffmpeg_available':bool(ffmpeg_available),'startup_ok':startup.get('ok') is True,'startup_disabled':startup.get('disabled') is True,'performance':perf}
