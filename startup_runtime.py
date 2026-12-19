"""Validated direct-runtime startup shortcut and local FFmpeg tool resolution."""
import os,sys,time,json,shutil,subprocess,argparse
import external_process as external
from pathlib import Path
from sentinel_runtime import safe_json,read_json,CREATE_FLAGS

def root_path():return Path(os.environ.get('LOCALAPPDATA',''))/'TowerLCD'
def resolve_tool(name,root=None):
    # Prefer the saved, absolute installation path when Explorer has an older PATH.
    # Only executable names known to this program may be resolved.
    if name not in ('ffmpeg','ffprobe'):raise ValueError('Unknown media tool')
    if os.name=='nt':
        bundled=Path(sys.executable).resolve().parent/'tools'/(name+'.exe') if getattr(sys,'frozen',False) else None
        if bundled and bundled.is_file():return str(bundled)
        root=Path(root) if root is not None else root_path()
        p=(read_json(root/'runtime-tools.json',{}) or {}).get(name)
        if p and Path(p).is_absolute() and Path(p).name.lower()==name+'.exe' and Path(p).is_file():return p
    return shutil.which(name)

def remember_tools(root):
    root=Path(root);old=read_json(root/'runtime-tools.json',{}) or {}
    for name in ('ffmpeg','ffprobe'):
        p=resolve_tool(name,root)
        if p:old[name]=str(Path(p).absolute())
    safe_json(root/'runtime-tools.json',old)
    return old

def shortcut(root,repair=False,desktop=False):
    root=Path(root)
    if os.name!='nt':return dict(ok=False,state='Startup shortcut is only available on Windows',updated=time.time())
    if repair:remember_tools(root)
    args=['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(Path(__file__).with_name('Startup.ps1')),'-Root',str(root),'-PythonExe',sys.executable]
    if getattr(sys,'frozen',False):args.extend(['-AppExe',sys.executable])
    if repair:args.append('-Repair')
    if desktop:args.append('-Desktop')
    try:
        p=external.run(args,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=15,creationflags=CREATE_FLAGS)
        # Windows PowerShell emits a JSON status object, including error cases.
        d=json.loads(p.stdout.strip().splitlines()[-1])
        if not isinstance(d,dict):raise ValueError('Invalid status')
        if p.returncode:d['ok']=False
    except (OSError,subprocess.SubprocessError,ValueError,IndexError) as e:
        d=dict(ok=False,state='Could not inspect startup: '+str(e)[:180])
    state=read_json(root/'install-state.json',{}) or {}
    if repair and d.get('ok') and state:
        state['startup']=True;safe_json(root/'install-state.json',state)
    elif not repair and state.get('startup') is False and not d.get('ok'):
        d['state']='Automatic startup disabled in Setup'
    d['updated']=time.time();safe_json(root/'startup-status.json',d)
    return d

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--repair',action='store_true');a.add_argument('--desktop',action='store_true');args=a.parse_args()
    root=root_path();remember_tools(root);d=shortcut(root,args.repair,args.desktop)
    print(d.get('state','Startup check complete'))
    if d.get('disabled'):print('Enable Tower LCD from Task Manager > Startup apps to restore automatic playback.')
    sys.exit(0 if d.get('ok') else 1)
