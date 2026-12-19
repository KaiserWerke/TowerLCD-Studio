"""Protected on-demand sensor bridge; never launches an elevated user-writable binary."""
from __future__ import annotations
import csv,ctypes,json,os,re,subprocess,time,hashlib
import external_process as external
from pathlib import Path
from sentinel_runtime import CREATE_FLAGS
LIMIT=4*1024*1024
SENSOR_BRIDGE_VERSION='0.28.0'  # Unchanged native component since Studio 0.28.

def system_exe(name):
    return Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/name

def user_sid():
    if os.name!='nt':return None
    try:
        out=external.check_output([str(system_exe('whoami.exe')),'/user','/fo','csv','/nh'],creationflags=CREATE_FLAGS,timeout=5,text=True)
        sid=next(csv.reader(out.strip().splitlines()))[-1]
        return sid if re.fullmatch(r'S-1-5-[0-9-]+',sid) else None
    except Exception:return None

def protected_root(sid):
    # On Windows x64 use ProgramW6432 for both 32-bit and 64-bit callers.
    base=os.environ.get('ProgramW6432') or os.environ.get('ProgramFiles')
    return Path(base)/'TowerLCD Studio Sensors'/sid if base and sid else None

def bridge_info(sid=None):
    if os.name!='nt':return None
    sid=sid or user_sid();root=protected_root(sid)
    if root is None:return None
    try:
        obj=json.loads((root/'active.json').read_text(encoding='ascii'))
        name='TowerLCD Studio Sensors '+sid
        if obj.get('sid')!=sid or obj.get('task')!=name or not re.fullmatch(r'v\d{4}-[0-9a-f]{32}',obj.get('directory','')):
            return None
        return {'sid':sid,'task':name,'snapshot':root/obj['directory']/'snapshot.json','version':obj.get('version')}
    except (OSError,ValueError,TypeError,AttributeError):return None

def signal(sid):
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenEventW.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_wchar_p];k.OpenEventW.restype=ctypes.c_void_p
    k.SetEvent.argtypes=[ctypes.c_void_p];k.SetEvent.restype=ctypes.c_int
    k.CloseHandle.argtypes=[ctypes.c_void_p];k.CloseHandle.restype=ctypes.c_int
    h=k.OpenEventW(2,False,'Local\\TowerLCD.SensorLease.'+sid)
    if not h:return False
    try:return bool(k.SetEvent(h))
    finally:k.CloseHandle(h)

def request(info):
    return external.run([str(system_exe('schtasks.exe')),'/Run','/TN',info['task']],creationflags=CREATE_FLAGS,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10).returncode==0

class BridgeReader:
    def __init__(self,info,signal_fn=signal,request_fn=request,startup_timeout=14):
        self.info=info;self.signal_fn=signal_fn;self.request_fn=request_fn;self.startup_timeout=startup_timeout;self.last_request=-1e9
    def snapshot(self):
        try:
            with Path(self.info['snapshot']).open('rb') as f:raw=f.read(LIMIT+1)
            if len(raw)>LIMIT:return None
            data=json.loads(raw)
            age=time.time()-float(data.get('updated',0))
            if data.get('protocol')!=1 or data.get('elevated') is not True or not -1<=age<=4:return None
            if not data.get('ok') or not isinstance(data.get('tree'),dict):return None
            return data['tree'],{'source':'Integrated (private, administrator sensor reader)','elevated':True,'warnings':data.get('warnings',[])}
        except (OSError,ValueError,TypeError,AttributeError):return None
    def read(self):
        deadline=time.monotonic()+self.startup_timeout
        while True:
            active=self.signal_fn(self.info['sid'])
            data=self.snapshot() if active else None
            if data:return data
            now=time.monotonic()
            if now>=deadline:raise TimeoutError('Protected sensor reader did not respond. Check sensor setup and Windows Task Scheduler.')
            if not active and now-self.last_request>=4:
                self.last_request=now
                if not self.request_fn(self.info):raise RuntimeError('Windows could not start the protected sensor task. Re-run Setup normally and approve sensor permission.')
            time.sleep(.18)
    def close(self):pass # Without lease signals the isolated helper closes on its own.

def _approve(script,action,sid,run,source=None):
    from install_runtime import checked
    ps=system_exe('WindowsPowerShell/v1.0/powershell.exe')
    args=['-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(Path(script).resolve()),'-Action',action,'-ExpectedSid',sid]
    if source is not None:args+=['-SensorSource',str(Path(source).resolve())]
    # Explicitly approved UAC, not elevation of Studio or its playback process.
    def quote(s):return "'"+str(s).replace("'","''")+"'"
    command='$ErrorActionPreference="Stop"; try { $p=Start-Process -FilePath '+quote(ps)+' -ArgumentList '+quote(subprocess.list2cmdline(args))+' -Verb RunAs -Wait -PassThru; exit $p.ExitCode } catch { Write-Error $_; exit 1 }'
    checked(run,[ps,'-NoProfile','-NonInteractive','-Command',command],'Administrator sensor setup was not completed. Approve the Windows prompt using your own administrator account and retry.',timeout=240)

def compatible_reader_available():
    """Reuse a responding, already-approved reader of the identical version."""
    info=bridge_info()
    if not info or info.get('version')!=SENSOR_BRIDGE_VERSION:return False
    reader=BridgeReader(info,startup_timeout=14)
    try:
        tree,meta=reader.read()
        return isinstance(tree,dict) and meta.get('elevated') is True
    except (OSError,RuntimeError,TimeoutError,ValueError,TypeError,subprocess.SubprocessError):
        return False
    finally:
        reader.close()

def prepare_bridge(script,source,run):
    if os.name!='nt':return
    from install_runtime import SetupError
    sid=user_sid()
    if not sid:raise SetupError('Could not identify the signed-in Windows user.')
    source=Path(source)
    files={}
    for p in source.rglob('*'):
        if p.is_file() and p.name!='bridge-manifest.json':
            with p.open('rb') as stream:files[p.relative_to(source).as_posix()]=hashlib.file_digest(stream,'sha256').hexdigest()
    (source/'bridge-manifest.json').write_text(json.dumps({'files':files}),encoding='ascii')
    _approve(script,'Install',sid,run,source)
    info=bridge_info(sid)
    if not info or info['version']!=SENSOR_BRIDGE_VERSION:raise SetupError('Windows sensor task was not verified after approval.')

def remove_bridge(script,run):
    if os.name!='nt':return
    sid=user_sid();root=protected_root(sid)
    if root is not None and root.exists():_approve(script,'Remove',sid,run)
