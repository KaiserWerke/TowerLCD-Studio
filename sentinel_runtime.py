"""Sentinel local supervisor, health records and bounded, versioned config backups.

No device or driver changes; only TowerLCD-owned Python processes and their children
are restarted. The worker heartbeat is sent by its actual playback loop.
"""
import argparse
import ctypes
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

CONFIG_FILES=('device-workspaces.json','settings.json','profiles.json','presets-v06.json','nexus-sources.json','audio-settings.json','forge-library.json','designer-library.json','home-recents.json','workspace-prefs.json','preset-usage.json','sensor-provider.json')
BACKUP_LIMIT=20
WATCHDOG_SECONDS=30
RESUME_GAP=12
CREATE_FLAGS=0x08000000 if os.name=='nt' else 0
VERSION='1.0.0-beta.1 Public Beta'

def read_json(path,default=None):
    try:
        value=json.loads(Path(path).read_text(encoding='utf-8'))
        return value if isinstance(value,dict) else default
    except (OSError,ValueError,TypeError):return default

def atomic_json(path,data):
    """Unique temp file, preventing collisions between tray, UI and engine."""
    path=Path(path);tmp=None
    try:
        fd,name=tempfile.mkstemp(prefix='.'+path.stem+'-',suffix='.tmp',dir=path.parent);tmp=Path(name)
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=True,indent=2)
        for i in range(4):
            try:tmp.replace(path);return
            except PermissionError:
                if i==3:raise
                time.sleep(.04)
    finally:
        if tmp is not None:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass

def safe_json(path,data):
    try:atomic_json(path,data);return True
    except OSError:return False

def logging_setup(root,filename):
    from logging.handlers import RotatingFileHandler
    logging.basicConfig(handlers=[RotatingFileHandler(Path(root)/filename,maxBytes=350000,backupCount=2,encoding='utf-8')],level=logging.INFO,format='%(asctime)s %(message)s')

@contextmanager
def single_instance(name):
    # A Windows named mutex across processes in this signed-in session.
    if os.name!='nt':
        yield True;return
    k=ctypes.windll.kernel32
    k.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
    k.CreateMutexW.restype=ctypes.c_void_p;k.CloseHandle.argtypes=[ctypes.c_void_p]
    handle=k.CreateMutexW(None,False,'Local\\'+name)
    err=k.GetLastError()
    if not handle:raise OSError('Unable to acquire TowerLCD instance guard')
    try:yield err!=183
    finally:k.CloseHandle(handle)

def backup_configs(root,limit=BACKUP_LIMIT):
    """Snapshot only valid JSON configuration; no media copies or deletion.
    New snapshots are published as complete directories. Identical sets dedup.
    Called before writes and about twice a minute by the supervisor.
    """
    root=Path(root);parent=root/'backups';parent.mkdir(exist_ok=True)
    items={}
    for name in CONFIG_FILES:
        try:
            raw=(root/name).read_bytes()
            if not isinstance(json.loads(raw),dict):return None
            items[name]=raw
        except FileNotFoundError:continue
        except (OSError,ValueError):return None
    if not items:return None
    h=hashlib.sha256()
    for name,raw in sorted(items.items()):h.update(name.encode()+b'\0'+raw)
    digest=h.hexdigest()
    existing=sorted((p for p in parent.glob('snapshot-*') if p.is_dir()),reverse=True)
    # Deduplicate only the newest snapshot; a deliberate reversion is a new event.
    if existing and (read_json(existing[0]/'manifest.json',{}) or {}).get('sha256')==digest:
        try:
            from assurance_runtime import verified_snapshot
            verified_snapshot(root,existing[0]);return existing[0]
        except (OSError,ValueError,TypeError):pass
    now=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    temp=parent/('.pending-'+uuid.uuid4().hex);final=parent/('snapshot-'+now+'-'+uuid.uuid4().hex[:6])
    try:
        temp.mkdir()
        for name,raw in items.items():(temp/name).write_bytes(raw)
        atomic_json(temp/'manifest.json',dict(version=VERSION,created=time.time(),sha256=digest,files=list(items)))
        temp.rename(final)
    finally:
        if temp.exists():shutil.rmtree(temp,ignore_errors=True)
    dirs=sorted((p for p in parent.glob('snapshot-*') if p.is_dir() and read_json(p/'manifest.json')),reverse=True)
    for old in dirs[max(1,limit):]:
        # Only delete app-created snapshots with a recognizable manifest.
        manifest=read_json(old/'manifest.json',{})
        if manifest.get('version') in (VERSION,'0.30.0 GitHub Preparation','0.29.0 Distribution','0.28.0 Open Source','0.27.0 Polish','0.26.0 Assurance','0.25.2 Packaging Preview','0.25.1 Packaging Preview','0.25.0 Packaging Preview','0.24.2 Permission Hotfix','0.24.1 Private Sensors','0.23.1 First Impression','0.23.0 First Impression','0.22.0 Precision','0.21.0 Universal','0.20.0 Foundation','0.19.2 Refine','0.19.0 Refine','0.19.3 Appearance','0.18.0 Core','0.17.0 Control Center','0.16.2 Convergence','0.16.1 Convergence','0.16.0 Convergence','0.12.0 Atelier II','0.11.1 Audio Atelier','0.11.0 Nexus','0.10.1 Live Preview','0.10.0 Motion','0.9.9 Sentinel') and isinstance(manifest.get('files'),list) and all(isinstance(n,str) and n in CONFIG_FILES for n in manifest['files']):
            shutil.rmtree(old,ignore_errors=True)
    return final

def backup_safely(root):
    try:return backup_configs(root)
    except Exception:logging.exception('Config backup failed');return None

def save_config(path,data):
    path=Path(path);backup_safely(path.parent);atomic_json(path,data)

def latest_saved(root,name):
    from assurance_runtime import verified_snapshot
    for p in sorted((Path(root)/'backups').glob('snapshot-*'),reverse=True):
        try:
            value=verified_snapshot(root,p).get(name)
            if value is not None:return value
        except (OSError,ValueError,TypeError):continue
    return {}

def restore_snapshot(root,selected):
    """Explicit user-selected restore. Validate all files before any writes;
    retain an exact pre-restore safety copy even for malformed current JSON."""
    from assurance_runtime import verified_snapshot
    root=Path(root);data=verified_snapshot(root,selected)
    safety=root/'backups'/('before-restore-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    safety.mkdir()
    for name in CONFIG_FILES:
        original=root/name
        if original.exists():shutil.copy2(original,safety/name)
    backup_safely(root)
    try:
        for name,value in data.items():atomic_json(root/name,value)
    except Exception:
        # Keep a complete raw safety copy; roll back files already written.
        for name in data:
            try:
                original=safety/name
                if original.exists():
                    tmp=root/('.restore-'+uuid.uuid4().hex);shutil.copy2(original,tmp);tmp.replace(root/name)
                else:(root/name).unlink(missing_ok=True)
            except OSError:logging.exception('Restore rollback failed for %s; safety copy: %s',name,safety)
        raise
    return safety

def request_restart(root):
    token=uuid.uuid4().hex
    atomic_json(Path(root)/'restart-request.json',dict(token=token,created=time.time()))
    return token

def set_enabled(root,enabled):
    path=Path(root)/'settings.json';c=read_json(path,{}) if not path.exists() else read_json(path)
    if c is None:raise ValueError('Saved settings are invalid; they were not overwritten.')
    if not c.get('mode'):raise ValueError('Apply a design in Studio first.')
    if bool(c.get('enabled',True))!=bool(enabled):
        c['enabled']=bool(enabled);save_config(path,c)
    return c

def classify_error(exc,phase):
    msg=str(exc);lower=msg.lower();kind=type(exc).__name__
    if 'busy' in kind.lower() or 'exclusively' in lower:return 'USB busy'
    if 'lcd' in lower and ('not found' in lower or 'not connected' in lower):return 'LCD disconnected'
    if 'ffmpeg' in lower or 'media frame' in lower or phase=='Decoding media':return 'Media / FFmpeg'
    if phase in ('Connecting LCD','Sending frame','USB heartbeat'):return 'USB communication'
    if phase=='Loading settings':return 'Configuration'
    return 'Playback'

class HealthReporter:
    def __init__(self,root,token='',clock=time.monotonic,wall=time.time):
        self.path=Path(root)/'engine-health.json';self.token=token;self.clock=clock;self.wall=wall;self.last=-float('inf')
        self.phase='Starting';self.last_ack=None;self.frames=0;self.retries=0
        self.target='physical';self.last_virtual_frame=None;self.virtual_frames=0
        self.error='';self.error_type='';self.retry_in=0;self.profile='';self.monitor=None;self.media_cache=None
        self.connection_open=False;self.connection_opens=0;self.last_connected=None;self.last_failure=None
    def pulse(self,phase=None,force=False):
        if phase is not None:self.phase=phase
        now=self.clock()
        if not force and now-self.last<1:return
        sensor=getattr(self.monitor,'health',{}) if self.monitor else {}
        cache=self.media_cache
        data=dict(version=VERSION,pid=os.getpid(),token=self.token,updated=self.wall(),phase=self.phase,profile=self.profile,
                  output_target=self.target,last_ack=self.last_ack,acknowledged_frames=self.frames,
                  last_virtual_frame=self.last_virtual_frame,virtual_frames=self.virtual_frames,retries=self.retries,error=self.error,error_type=self.error_type,
                  retry_in=self.retry_in,sensors=sensor,connection_open=self.connection_open,connection_opens=self.connection_opens,last_connected=self.last_connected,last_failure=self.last_failure,shared_cache_mb=round(cache.size/2**20,2) if cache else 0,
                  shared_cache_hits=cache.hits if cache else 0)
        if safe_json(self.path,data):self.last=now
    def set_target(self,target):
        self.target=target;self.last_ack=None;self.frames=0;self.last_virtual_frame=None;self.virtual_frames=0;self.retries=0
        self.error='';self.error_type='';self.retry_in=0;self.connection_open=False;self.connection_opens=0;self.last_connected=None;self.last_failure=None;self.pulse('Switching output',True)
    def connection_opened(self):
        self.connection_open=True;self.connection_opens+=1;self.last_connected=self.wall()
        self.pulse('Preparing design',True)
    def connection_closed(self):
        self.connection_open=False
    def virtual_frame(self):
        self.last_virtual_frame=self.wall();self.virtual_frames+=1;self.error='';self.error_type='';self.retry_in=0
    def ack(self):
        self.last_ack=self.wall();self.frames+=1;self.error='';self.error_type='';self.retry_in=0
    def failed(self,exc,delay):
        self.retries+=1;self.error_type=classify_error(exc,self.phase)
        if self.target!='physical' and self.error_type.startswith('USB'):self.error_type='Virtual output'
        # Short diagnostic messages only; full trace stays in the local log.
        self.error=str(exc)[:500];self.last_failure=dict(time=self.wall(),type=self.error_type,message=self.error);self.retry_in=delay;self.pulse('Retrying',True)

class RestartPolicy:
    """Process watchdog decision logic, decoupled from OS/process APIs for tests."""
    def __init__(self,start,wall,timeout=WATCHDOG_SECONDS):
        self.last_loop=start;self.last_wall=wall;self.started=start;self.timeout=timeout
        self.last_stamp=None;self.last_progress=start;self.token=None
    def started_worker(self,now,token):
        self.started=now;self.last_progress=now;self.last_stamp=None;self.token=token
    def check(self,now,wall,alive,heartbeat,requested=False,resumed=False):
        gap=now-self.last_loop;wall_gap=wall-self.last_wall;self.last_loop=now;self.last_wall=wall
        if requested:return 'Manual reconnect'
        if not alive:return 'Worker exited'
        if resumed:return 'Resume from sleep'
        # A sleeping/suspended machine stops the supervisor loop too. Reopen HID
        # after long gaps, including systems with a clock that pauses on suspend.
        if gap>=RESUME_GAP or (wall_gap>=RESUME_GAP and wall_gap-gap>=RESUME_GAP):return 'Resume / long system pause'
        if heartbeat and heartbeat.get('token')==self.token:
            stamp=heartbeat.get('updated')
            if isinstance(stamp,(int,float)) and stamp!=self.last_stamp:
                self.last_stamp=stamp;self.last_progress=now
        if now-self.last_progress>=self.timeout:return 'Playback watchdog timeout'
        return None

def _process_tree(proc):
    import psutil
    try:return psutil.Process(proc.pid).children(recursive=True)
    except (psutil.Error,OSError):return []

def stop_owned(proc):
    """Terminate the specific owned process and descendants, never by image name."""
    if proc is None:return
    import psutil
    children=_process_tree(proc) if proc.poll() is None else []
    try:
        if proc.poll() is None:proc.terminate()
    except OSError:pass
    for child in children:
        try:child.kill()
        except psutil.Error:pass
    try:proc.wait(timeout=5)
    except (OSError,subprocess.TimeoutExpired):
        try:proc.kill();proc.wait(timeout=3)
        except (OSError,subprocess.TimeoutExpired):pass

def watch_parent(parent_pid,parent_created):
    """An orphan worker must not hold the LCD after its supervisor exits."""
    import psutil
    def run():
        while True:
            try:
                p=psutil.Process(parent_pid)
                if abs(p.create_time()-parent_created)>.01 or not p.is_running():raise ProcessLookupError()
            except (psutil.Error,ProcessLookupError):
                try:
                    for child in psutil.Process().children(recursive=True):
                        try:child.kill()
                        except psutil.Error:pass
                finally:os._exit(71)
            time.sleep(2)
    threading.Thread(target=run,daemon=True,name='sentinel-parent').start()

def sleep_counter():
    """Windows elapsed suspended time estimate; fallback is loop-gap detection.
    GetTickCount64 includes suspended time; QueryUnbiasedInterruptTime excludes it.
    """
    if os.name!='nt':return None
    try:
        k=ctypes.windll.kernel32;k.GetTickCount64.restype=ctypes.c_ulonglong
        value=ctypes.c_ulonglong()
        k.QueryUnbiasedInterruptTime.argtypes=[ctypes.POINTER(ctypes.c_ulonglong)]
        k.QueryUnbiasedInterruptTime.restype=ctypes.c_int
        if k.QueryUnbiasedInterruptTime(ctypes.byref(value)):
            return k.GetTickCount64()/1000-value.value/10_000_000
    except (AttributeError,OSError):pass
    return None

def supervisor(root,script):
    import psutil
    from app_launch import app_command,entrypoint
    from assurance_runtime import CrashWindow,safe_state,set_safe_mode,recovery_event
    root=Path(root);script=str(Path(script).resolve());root.mkdir(exist_ok=True)
    logging_setup(root,'sentinel.log')
    with single_instance('TowerLCDSupervisorV1') as acquired:
        if not acquired:return
        logging.info('Sentinel supervisor starting')
        prior=read_json(root/'restart-request.json',{}) or {};last_request=prior.get('token')
        from core_runtime import ProcessTotals
        process=psutil.Process();totals=ProcessTotals(root,process,psutil,script=entrypoint(script));next_totals=0
        created=process.create_time();worker=None;tray=None;restarts=0;reason='Startup';start=time.monotonic()
        policy=RestartPolicy(start,time.time());prior_sleep=sleep_counter()
        next_start=start;next_backup=start;last_started=start;failures=0;tray_started=False;token='';crashes=CrashWindow();was_safe=False
        recovery_event(root,'Startup')
        try:
            while True:
                now=time.monotonic();wall=time.time();current_sleep=sleep_counter()
                resumed=current_sleep is not None and prior_sleep is not None and current_sleep-prior_sleep>1.5
                prior_sleep=current_sleep
                req=read_json(root/'restart-request.json',{}) or {}
                manual=bool(req.get('token') and req.get('token')!=last_request)
                if manual:last_request=req['token']
                health=read_json(root/'engine-health.json',{}) or {}
                safe=safe_state(root)['active']
                if safe!=was_safe:
                    recovery_event(root,'Safe mode entered' if safe else 'Safe mode cleared')
                    was_safe=safe;crashes.clear();failures=0
                    if not safe:next_start=now;reason='Safe mode cleared'
                if safe:
                    if worker is not None:stop_owned(worker);worker=None
                    policy.last_loop=now;policy.last_wall=wall
                    reason='Safe mode entered'
                elif worker is not None:
                    cause=policy.check(now,wall,worker.poll() is None,health,manual,resumed)
                    if cause:
                        reason=cause;restarts+=1;recovery_event(root,cause)
                        logging.warning('Recovering playback: %s',cause);stop_owned(worker);worker=None
                        # Repeated early crashes back off. Manual/reconnect on resume stays fast.
                        if cause=='Worker exited' and now-last_started<20:failures+=1
                        else:failures=0
                        next_start=now+(min(30,2**min(5,failures)) if failures else 1)
                        if crashes.record(now,cause):
                            try:set_safe_mode(root,True,'Repeated worker failures');safe=True
                            except OSError:logging.exception('Could not persist safe mode')
                else:
                    policy.last_loop=now;policy.last_wall=wall
                    if manual:next_start=now;reason='Manual reconnect';crashes.clear()
                if not safe and worker is None and now>=next_start:
                    token=uuid.uuid4().hex
                    try:
                        worker=subprocess.Popen(app_command(script,'--worker','--token',token,'--parent',str(os.getpid()),'--parent-created',str(created)),creationflags=CREATE_FLAGS,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                        last_started=now;policy.started_worker(now,token)
                        logging.info('Playback worker started (pid %s)',worker.pid)
                    except OSError as exc:
                        reason='Worker launch failed';next_start=now+10;logging.exception('Worker launch failed');recovery_event(root,reason)
                        if crashes.record(now,reason):
                            try:set_safe_mode(root,True,'Repeated launch failures');safe=True
                            except OSError:logging.exception('Could not persist safe mode')
                # One compact system-tray process per session. Exit tray never stops playback.
                if not tray_started:
                    tray_started=True
                    try:tray=subprocess.Popen(app_command(script,'--tray','--parent',str(os.getpid()),'--parent-created',str(created)),creationflags=CREATE_FLAGS,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    except OSError:logging.exception('Tray startup failed')
                if now>=next_backup:backup_safely(root);next_backup=now+30
                if now>=next_totals:
                    next_totals=now+5
                    result=totals.sample()
                    if result:safe_json(root/'process-totals.json',{**result,'supervisor_pid':os.getpid()})
                safe_json(root/'sentinel-status.json',dict(version=VERSION,pid=os.getpid(),updated=wall,worker_pid=worker.pid if worker else None,
                           token=token,restarts=restarts,last_recovery=reason,state='Safe mode' if safe else 'Supervising' if worker else 'Waiting to restart',
                           tray_running=bool(tray and tray.poll() is None)))
                time.sleep(1)
        finally:
            stop_owned(worker);stop_owned(tray)

def request_editor_close(proc):
    """Post WM_CLOSE only to the verified Studio top-level window in that PID."""
    if os.name!='nt':return False
    from ctypes import wintypes
    u=ctypes.windll.user32;found=[]
    cb=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    u.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
    @cb
    def visit(hwnd,lparam):
        pid=wintypes.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value==proc.pid:
            title=ctypes.create_unicode_buffer(256);u.GetWindowTextW(hwnd,title,len(title))
            if title.value.startswith('TowerLCD Studio'):found.append(hwnd)
        return True
    u.EnumWindows.argtypes=[cb,wintypes.LPARAM];u.EnumWindows(visit,0)
    return any(u.PostMessageW(hwnd,0x0010,0,0) for hwnd in found)

def _process_gone(proc,psutil):
    """A denied process handle is never evidence of exit. Check PID/identity."""
    try:
        if not psutil.pid_exists(proc.pid):return True
        return not proc.is_running()
    except psutil.NoSuchProcess:return True
    except (psutil.AccessDenied,PermissionError):return False

def _wait_gone(proc,psutil,timeout):
    """Windows can refuse a wait handle after termination has begun."""
    deadline=time.monotonic()+timeout
    try:
        proc.wait(timeout=timeout)
        return True
    except psutil.NoSuchProcess:return True
    except (psutil.AccessDenied,PermissionError,psutil.TimeoutExpired):
        while True:
            if _process_gone(proc,psutil):return True
            remaining=deadline-time.monotonic()
            if remaining<=0:return False
            time.sleep(min(.1,remaining))

def _stop_message(proc):
    return (f'Windows could not stop TowerLCD process {proc.pid}. '
            'Close Studio, then use Task Manager (Details, as administrator if needed) '
            'to end only the TowerLCD process with this PID. Retry Setup normally. '
            'Your installed app and personal files have not been replaced.')

def _installed_processes(target,psutil):
    roles={'--engine':[],'--worker':[],'--tray':[]};editors=[]
    for proc in psutil.process_iter(['pid','cmdline','name']):
        try:
            args=proc.info['cmdline'] or []
            name=(proc.info['name'] or '').lower()
            if proc.pid==os.getpid() or not args:continue
            if name=='towerlcdstudio.exe':
                if os.path.normcase(os.path.abspath(args[0]))!=os.path.normcase(os.path.join(os.path.dirname(target),'TowerLCDStudio.exe')):continue
                role_args=args[1:]
            else:
                if name not in ('python.exe','pythonw.exe','py.exe','pyw.exe','python','pythonw') and not name.startswith('python3'):continue
                if len(args)<2 or os.path.normcase(os.path.abspath(args[1]))!=target:continue
                role_args=args[2:]
            role=next((r for r in roles if r in role_args),None)
            if role is None:editors.append(proc)
            else:roles[role].append(proc)
        except (psutil.NoSuchProcess,psutil.AccessDenied,OSError):continue
    return editors,roles

def stop_installed(script,close_editor=False,ask=None,closer=None):
    """Updater only: exact installed tower.py entry point, bounded wait, fail closed."""
    import psutil
    target=os.path.normcase(os.path.abspath(script))
    editors,roles=_installed_processes(target,psutil)
    if editors:
        if not close_editor:raise RuntimeError('Close TowerLCD Studio before running the installer.')
        if not (ask and ask()):raise RuntimeError('Update canceled. Save your design in Studio and rerun Install.cmd.')
        for proc in editors:
            try:
                if not (closer or request_editor_close)(proc) and not _process_gone(proc,psutil):
                    raise RuntimeError('Studio window could not be closed. Save your design, close Studio normally and rerun.')
                if not _wait_gone(proc,psutil,25):
                    raise RuntimeError('Studio is still open. Finish any dialogs or save work, close Studio, and rerun.')
            except psutil.NoSuchProcess:pass
            except (psutil.AccessDenied,PermissionError):raise RuntimeError(_stop_message(proc)) from None
    # Stop the controller first; capture its existing children before termination.
    # Rescan once to catch workers created just before the controller stopped.
    for attempt in range(2):
        for role in roles:
            for proc in roles[role]:
                if _process_gone(proc,psutil):continue
                try:
                    children=proc.children(recursive=True)
                except psutil.NoSuchProcess:continue
                except (psutil.AccessDenied,PermissionError):
                    # No other process is terminated until its ownership is verified.
                    children=[]
                try:
                    proc.terminate()
                except psutil.NoSuchProcess:pass
                except (psutil.AccessDenied,PermissionError):
                    if not _wait_gone(proc,psutil,2):raise RuntimeError(_stop_message(proc)) from None
                for child in children:
                    try:child.kill()
                    except psutil.NoSuchProcess:pass
                    except (psutil.AccessDenied,PermissionError):
                        if not _wait_gone(child,psutil,2):raise RuntimeError(_stop_message(child)) from None
                    if not _wait_gone(child,psutil,5):raise RuntimeError(_stop_message(child))
                if not _wait_gone(proc,psutil,5):raise RuntimeError(_stop_message(proc))
        editors,roles=_installed_processes(target,psutil)
        if editors:raise RuntimeError('Studio reopened during Setup. Close it normally and retry.')
        if not any(roles.values()):return True
    proc=next(p for group in roles.values() for p in group)
    raise RuntimeError(_stop_message(proc))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--stop-installed');ap.add_argument('--close-editor',action='store_true');args=ap.parse_args()
    if args.stop_installed:
        try:stop_installed(args.stop_installed,args.close_editor,lambda:input('Studio is open. Save any work first. Allow installer to close Studio normally? [y/N] ').strip().lower() in ('y','yes'))
        except Exception as exc:print(exc);raise SystemExit(1)
