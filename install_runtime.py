"""First Impression setup backend. Stdlib only until application prerequisites are verified.
All paths and process actions are limited to the current user's TowerLCD installation.
"""
from __future__ import annotations
import hashlib,json,os,shutil,subprocess,sys,tempfile,time,uuid
import external_process as external
from pathlib import Path
from dataclasses import dataclass,field
from sentinel_runtime import atomic_json,read_json,CONFIG_FILES,VERSION,CREATE_FLAGS

SOURCE=Path(__file__).resolve().parent
REGISTRY_KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\TowerLCDStudio'
CORE=('PIL','pywinusb','psutil','PySide6.QtWidgets','tzdata','tkinter')
CORE_PACKAGES=('Pillow==13.0.0','pywinusb==0.4.2','psutil==7.2.2','PySide6-Essentials==6.12.1','tzdata==2026.6')
OPTIONAL=(
    ('Spotify / Windows media',('winrt.windows.media.control','winrt.windows.storage.streams'),('winrt-runtime==4.2.1',*(name+'==4!10.0.28000.3231' for name in ('winrt-Windows.Media.Control','winrt-Windows.Storage.Streams','winrt-Windows.Foundation','winrt-Windows.Foundation.Collections','winrt-Windows.Media')))),
    ('System audio visualizers',('numpy','pyaudiowpatch'),('numpy==2.5.5','PyAudioWPatch==0.2.12.9'))
)
EXTRA=('TowerLCD.ico','Startup.ps1','Setup.ps1','Install.cmd','Uninstall.cmd','Settings.cmd','LICENSE','CREDITS.md','THIRD_PARTY.md','README.md','README.txt','FIRST-IMPRESSION-0230.md','RELEASE-CANDIDATE-0240.md','PRIVATE-SENSORS-0241.md','SensorBridge.ps1','Build-Release.cmd','build_requirements.txt','RELEASE-WORKSHOP-0250.md','PUBLIC-RELEASE-CHECKLIST.md','ASSURANCE-0260.md','POLISH-0270.md','OPEN-SOURCE-0280.md','DISTRIBUTION-0290.md','GITHUB-PREPARATION-0300.md','CONTRIBUTING.md','SECURITY.md','CHANGELOG.md','.gitignore','.gitattributes','CODE_OF_CONDUCT.md','PRIVACY.md','requirements.txt','requirements-optional.txt')
STATE_FILES=tuple(dict.fromkeys((*CONFIG_FILES,'device-output.json','runtime-tools.json','install-state.json','startup-status.json','draft-recovery.json','setup-complete.json','sensor-provider.json')))
class SetupError(RuntimeError):pass
@dataclass
class Options:
    media:bool=True
    music:bool=True
    audio:bool=True
    startup:bool=True
    desktop:bool=True
    close_editor:bool=True
    integrated:bool=True
@dataclass
class Result:
    python:Path
    backup:Path|None=None
    warnings:list[str]=field(default_factory=list)
    tools:dict=field(default_factory=dict)

def root_path():
    return Path(os.environ['LOCALAPPDATA'])/'TowerLCD'

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def payload_files(source):
    source=Path(source)
    names={p.name for p in source.glob('*.py') if p.is_file()}
    names.update(EXTRA)
    names.update(p.relative_to(source).as_posix() for p in (source/'tests').glob('test_*.py') if p.is_file())
    for folder in ('assets','docs','native','build_tools','.github'):
        names.update(p.relative_to(source).as_posix() for p in (source/folder).rglob('*') if p.is_file() and not any(x in ('bin','obj','__pycache__') for x in p.relative_to(source).parts))
    return sorted(names)

def make_manifest(source):
    source=Path(source)
    return {'version':VERSION,'files':{n:sha(source/n) for n in payload_files(source)}}

def verify_source(source):
    source=Path(source)
    manifest=read_json(source/'package-manifest.json')
    if not manifest or manifest.get('version')!=VERSION or not isinstance(manifest.get('files'),dict):
        raise SetupError('The extracted setup package is incomplete. Extract the entire ZIP again.')
    expected=set(payload_files(source));listed=set(manifest['files'])
    required={'tower.py','studio.py','thermaltake_lcd.py','sentinel_runtime.py','install_runtime.py','installer.py','setup_ui.py'}
    if listed!=expected or not required<=listed:raise SetupError('Setup package files are missing or unexpected. Extract a clean copy.')
    for name,digest in manifest['files'].items():
        p=source/name
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(source.resolve()) or sha(p)!=digest:raise SetupError('Setup package validation failed: '+name)
        if p.suffix=='.py':compile(p.read_bytes(),name,'exec')
    return manifest

def stage_app(source,root):
    source=Path(source);root=Path(root)
    manifest=verify_source(source)
    stage=Path(tempfile.mkdtemp(prefix='.setup-stage-',dir=root))
    try:
        for name,digest in manifest['files'].items():
            dst=stage/name;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(source/name,dst)
            if sha(dst)!=digest:raise SetupError('File copy verification failed: '+name)
        shutil.copy2(source/'package-manifest.json',stage/'package-manifest.json')
        return stage
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True);raise

def unique_backup(root,label):
    base=Path(root)/'install-backups';base.mkdir(exist_ok=True)
    dest=base/(label+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]);dest.mkdir()
    return dest

def snapshot(root,backup):
    dst=backup/'settings';dst.mkdir()
    for name in STATE_FILES:
        src=Path(root)/name
        if src.is_file():shutil.copy2(src,dst/name)

def swap_app(root,stage,metadata=None):
    """Atomic directory replacement. Restore original app and metadata on failure.
    No settings, media, presets, drafts or profile files are edited by setup.
    """
    root=Path(root);stage=Path(stage);app=root/'app'
    if stage.parent!=root or not stage.name.startswith('.setup-stage-'):raise SetupError('Invalid staging directory.')
    backup=unique_backup(root,'before-update');snapshot(root,backup)
    existed=app.exists();moved=False;installed=False;written=[]
    try:
        if existed:app.rename(backup/'app');moved=True
        stage.rename(app);installed=True
        for name,data in (metadata or {}).items():
            if name not in ('install-state.json','runtime-tools.json','sensor-provider.json'):raise SetupError('Unexpected installer metadata.')
            written.append(name);atomic_json(root/name,data)
    except BaseException:
        # Data outside the app directory is left untouched, except metadata we wrote.
        for name in written:
            original=backup/'settings'/name
            if original.exists():shutil.copy2(original,root/name)
            else:(root/name).unlink(missing_ok=True)
        if installed:app.rename(backup/'failed-new-app')
        if moved:(backup/'app').rename(app)
        raise
    return backup

class Runner:
    def __init__(self,log):self.log=Path(log)
    def __call__(self,args,timeout=300,cwd=None):
        # Native argv (no shell or arbitrary installer strings); capture the useful tail.
        with self.log.open('a',encoding='utf-8') as f:
            f.write('\n> '+subprocess.list2cmdline([str(x) for x in args])+'\n')
        argv=[str(x) for x in args]
        env=None
        if '-m' in argv and 'pip' in argv and '--index-url' in argv:
            env={k:v for k,v in os.environ.items() if not k.upper().startswith('PIP_')}
            env['PIP_CONFIG_FILE']=os.devnull
        try:
            p=external.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',
                cwd=cwd,timeout=timeout,creationflags=CREATE_FLAGS,stdin=subprocess.DEVNULL,env=env)
        except (OSError,subprocess.TimeoutExpired) as e:
            with self.log.open('a',encoding='utf-8') as f:f.write(str(e)+'\n')
            return 1,str(e)
        out=p.stdout or ''
        with self.log.open('a',encoding='utf-8') as f:f.write(out+'\n')
        return p.returncode,out

def checked(run,args,message,timeout=300,cwd=None):
    code,out=run(args,timeout=timeout,cwd=cwd)
    if code:raise SetupError(message+'\n'+out.strip()[-900:])
    return out

def imports_ok(run,python,modules):
    return run([python,'-c',';'.join('import '+x for x in modules)],timeout=35)[0]==0

def interpreter_ok(run,python):
    return Path(python).is_file() and run([python,'-c','import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32'],timeout=15)[0]==0

def pip_install(run,python,packages,message):
    checked(run,[python,'-m','pip','--disable-pip-version-check','--no-input','install','--index-url','https://pypi.org/simple',*packages],message,timeout=1800)

def select_runtime(root,base,options,run,progress,warnings):
    managed=root/'runtime'/'Scripts'/'python.exe'
    groups=[g for g,on in zip(OPTIONAL,(options.music,options.audio)) if on]
    # Existing working updates reuse the current Python environment. For fresh
    # installs or missing packages, isolate dependencies from other user apps.
    upgrading=(root/'app'/'tower.py').is_file() or (root/'app'/'TowerLCDStudio.exe').is_file()
    progress('Checking Python and application components',12)
    if interpreter_ok(run,managed):
        python=managed
    elif upgrading and interpreter_ok(run,base) and imports_ok(run,base,CORE) and all(imports_ok(run,base,g[1]) for g in groups):
        python=Path(base)
    else:
        if not interpreter_ok(run,base):raise SetupError('A 64-bit Python 3.12 installation is required. Reopen Install.cmd.')
        progress('Preparing a private TowerLCD runtime',20)
        checked(run,[base,'-m','venv',root/'runtime'],'Could not create the application runtime. Check disk space and Python installation.',timeout=300)
        python=managed
        if not interpreter_ok(run,python):raise SetupError('The new Python runtime could not be verified.')
    if not imports_ok(run,python,CORE):
        progress('Installing interface and playback libraries',30)
        pip_install(run,python,CORE_PACKAGES,'Could not install required application components. Check the internet connection.')
        if not imports_ok(run,python,CORE):raise SetupError('Required libraries failed their import check. See setup.log.')
    for i,(name,modules,packages) in enumerate(groups):
        progress('Checking '+name,44+i*9)
        if not imports_ok(run,python,modules):
            try:
                pip_install(run,python,packages,name+' installation failed.')
                if not imports_ok(run,python,modules):raise SetupError(name+' import verification failed.')
            except SetupError as e:warnings.append(str(e).splitlines()[0]+' — optional; retry setup later.')
    return python

def tool_candidates(name,root):
    saved=(read_json(root/'runtime-tools.json',{}) or {}).get(name)
    if isinstance(saved,str):yield Path(saved)
    found=shutil.which(name)
    if found:yield Path(found)
    local=Path(os.environ.get('LOCALAPPDATA',root.parent))
    yield local/'Microsoft'/'WinGet'/'Links'/(name+'.exe')
    packages=local/'Microsoft'/'WinGet'/'Packages'
    for p in packages.glob('Gyan.FFmpeg_*/*/bin/'+name+'.exe'):yield p
    for p in packages.glob('Gyan.FFmpeg_*/bin/'+name+'.exe'):yield p
    # A new WinGet installation may not be visible on this process' old PATH.
    if os.name=='nt':
        import winreg
        for hive,subkey in ((winreg.HKEY_CURRENT_USER,'Environment'),(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment')):
            try:
                with winreg.OpenKey(hive,subkey) as k:path=winreg.QueryValueEx(k,'Path')[0]
                for folder in os.path.expandvars(path).split(os.pathsep):
                    if folder:yield Path(folder.strip('"'))/(name+'.exe')
            except OSError:pass

def persistent_tool(path,root):
    # Reject both direct paths and symlinks into the directory replaced by setup.
    app=Path(root)/'app'
    try:
        return not (Path(path).absolute().is_relative_to(app.absolute()) or Path(path).resolve().is_relative_to(app.resolve()))
    except (OSError,RuntimeError):
        return False

def find_tools(root,run,external_only=False):
    result={}
    for name in ('ffmpeg','ffprobe'):
        candidates=list(tool_candidates(name,root))
        for other in result.values():candidates.insert(0,Path(other).with_name(name+'.exe'))
        for p in dict.fromkeys(candidates):
            if external_only and not persistent_tool(p,root):continue
            if p.is_absolute() and p.name.lower() in (name,name+'.exe') and p.is_file():
                code,out=run([p,'-version'],timeout=15)
                if code==0 and (name+' version') in out.lower():
                    result[name]=str(p.absolute());break
    return result

def prepare_media(root,options,run,progress,warnings,external_only=False):
    progress('Checking media playback tools',60)
    tools=find_tools(root,run,external_only=external_only)
    if len(tools)<2 and options.media:
        winget=shutil.which('winget.exe')
        if not winget:raise SetupError('Media tools are missing and Windows Package Manager (App Installer) is unavailable. Install App Installer or uncheck media installation to use dashboards only.')
        progress('Installing FFmpeg and FFprobe through WinGet',65)
        code,out=run([winget,'install','--id','Gyan.FFmpeg','--exact','--source','winget','--scope','user','--accept-package-agreements','--accept-source-agreements','--disable-interactivity'],timeout=1800)
        tools=find_tools(root,run,external_only=external_only)
        if len(tools)<2:raise SetupError('FFmpeg/FFprobe could not be verified. Check internet access and WinGet, then retry. For dashboards only, uncheck media installation.\n'+out.strip()[-500:])
    if len(tools)<2:warnings.append('Media tools unavailable; dashboards still work. Rerun Setup to enable media playback and optimization.')
    return tools

def stop_app(run,python,source,root,close_editor):
    if not ((root/'app'/'tower.py').exists() or (root/'app'/'TowerLCDStudio.exe').exists()):return
    code=('import sys\nfrom sentinel_runtime import stop_installed\n'
          'try: stop_installed(sys.argv[1],sys.argv[2]=="1",lambda: True)\n'
          'except RuntimeError as e: print(e); sys.exit(1)\n')
    status,out=run([python,'-c',code,root/'app'/'tower.py','1' if close_editor else '0'],timeout=100,cwd=source)
    if status:
        detail=out.strip().splitlines()[-1] if out.strip() else 'The previous playback session could not be verified.'
        raise SetupError('Could not close the previous Studio session.\n'+detail[:420]+'\nSee setup.log for details.')

def launch(python,root,engine=False):
    bundled=root/'app'/'TowerLCDStudio.exe'
    if bundled.is_file():return external.popen([str(bundled)]+(['--engine'] if engine else []),cwd=root/'app',creationflags=CREATE_FLAGS,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    executable=Path(python).with_name('pythonw.exe')
    if not executable.is_file():executable=Path(python)
    args=[str(executable),str(root/'app'/'tower.py')]
    if engine:args.append('--engine')
    return external.popen(args,cwd=root/'app',creationflags=CREATE_FLAGS,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def shortcuts(run,python,root,options,remove=False):
    args=['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',root/'app'/'Startup.ps1','-Root',root,'-PythonExe',python]
    if (root/'app'/'TowerLCDStudio.exe').is_file():args+=['-AppExe',root/'app'/'TowerLCDStudio.exe']
    if remove:args+=['-Remove']
    else:
        args+=['-Repair','-StartMenu']
        if options.desktop:args+=['-Desktop']
        else:args+=['-NoDesktop']
        if not options.startup:args+=['-NoStartup']
    out=checked(run,args,'Windows shortcut configuration could not be completed.',timeout=30)
    try:return json.loads(out.strip().splitlines()[-1])
    except (ValueError,IndexError):raise SetupError('Windows shortcut verification returned an unexpected result.')

def register_uninstall(root,remove=False):
    if os.name!='nt':return
    import winreg
    if remove:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,REGISTRY_KEY) as k:
                if winreg.QueryValueEx(k,'InstallLocation')[0]!=str(root):return
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER,REGISTRY_KEY)
        except FileNotFoundError:pass
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,REGISTRY_KEY) as k:
        command='"'+str(root/'Uninstall.cmd')+'"'
        for name,value in {'DisplayName':'TowerLCD Studio','DisplayVersion':VERSION.split()[0],'Publisher':'TowerLCD Studio','InstallLocation':str(root),'UninstallString':('"'+str(root/'TowerLCDSetup.exe')+'" --uninstall' if (root/'app'/'TowerLCDStudio.exe').is_file() else 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "'+str(root/'app'/'Setup.ps1')+'" -Uninstall'),'DisplayIcon':str(root/'app'/'TowerLCD.ico')}.items():
            winreg.SetValueEx(k,name,0,winreg.REG_SZ,value)
        for name in ('NoModify','NoRepair'):winreg.SetValueEx(k,name,0,winreg.REG_DWORD,1)

def install(source,root,base,options,progress=lambda *_:None,run=None):
    source=Path(source).resolve();root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    run=run or Runner(root/'setup.log');warnings=[];stage=None;stopped=False;installed=False
    had_old=(root/'app'/'tower.py').is_file() or (root/'app'/'TowerLCDStudio.exe').is_file()
    prior=read_json(root/'install-state.json',{}) or {}
    old_python=Path(prior.get('python') or base)
    progress('Validating complete setup package',4)
    stage=stage_app(source,root)
    try:
        python=select_runtime(root,Path(base),options,run,progress,warnings)
        tools=prepare_media(root,options,run,progress,warnings,external_only=True)
        reuse_bridge=False
        if options.integrated:
            from bridge_runtime import compatible_reader_available
            progress('Checking the existing protected hardware reader',67)
            reuse_bridge=compatible_reader_available()
            if reuse_bridge:
                progress('Existing supported hardware reader verified',75)
            elif os.name=='nt':
                from native_build import build_sensor_helper
                build_sensor_helper(source,stage/'sensor-helper',run,progress)
        progress('Closing the previous Studio session safely',78)
        stop_app(run,python,source,root,options.close_editor);stopped=had_old
        if options.integrated and not reuse_bridge:
            from bridge_runtime import prepare_bridge
            progress('Approve the one-time administrator sensor permission prompt',82)
            prepare_bridge(stage/'SensorBridge.ps1',stage/'sensor-helper',run)
        # Keep old settings exactly as they were; the wizard is first-run only.
        metadata={'install-state.json':{'version':VERSION,'python':str(python),'startup':options.startup,'desktop':options.desktop,'music':options.music,'audio':options.audio,'media':options.media,'integrated':options.integrated,'installed_at':time.time()},
                  'runtime-tools.json':tools,'sensor-provider.json':{'mode':'private' if options.integrated else 'off'}}
        progress('Making a backup and installing verified files',86)
        backup=swap_app(root,stage,metadata);stage=None;installed=True
        progress('Configuring Windows shortcuts',94)
        try:
            status=shortcuts(run,python,root,options)
            status['updated']=time.time();atomic_json(root/'startup-status.json',status)
            if status.get('disabled') and options.startup:warnings.append('Windows has disabled the startup shortcut. Enable Tower LCD under Task Manager → Startup apps if desired.')
        except (SetupError,OSError) as e:warnings.append(str(e).splitlines()[0]+' Use Diagnostics → Repair startup.')
        try:
            shutil.copy2(root/'app'/'Uninstall.cmd',root/'Uninstall.cmd');register_uninstall(root)
        except OSError as e:warnings.append('Uninstall registration could not be created: '+str(e))
        progress('Installation complete',100)
        return Result(python,backup,warnings,tools)
    finally:
        if stage is not None and stage.exists():shutil.rmtree(stage,ignore_errors=True)
        if stopped and not installed and had_old:
            try:launch(old_python,root,engine=True)
            except OSError:pass

def uninstall(source,root,python,progress=lambda *_:None,run=None):
    source=Path(source).resolve();root=Path(root).resolve()
    run=run or Runner(root/'setup.log')
    if not (root/'app'/'tower.py').is_file():raise SetupError('TowerLCD is not installed.')
    progress('Stopping only TowerLCD processes',20)
    stop_app(run,python,source,root,True)
    from bridge_runtime import remove_bridge
    progress('Removing protected sensor reader (approve Windows prompt if shown)',35)
    remove_bridge(root/'app'/'SensorBridge.ps1',run)
    progress('Removing owned Windows shortcuts',45)
    try:shortcuts(run,python,root,Options(),remove=True)
    except SetupError:
        try:launch(python,root,engine=True)
        except OSError:pass
        raise
    progress('Removing active program and preserving personal data',80)
    backup=unique_backup(root,'uninstalled');snapshot(root,backup)
    (root/'app').rename(backup/'app')
    register_uninstall(root,remove=True)
    (root/'install-state.json').unlink(missing_ok=True)
    # Root Uninstall.cmd can be open in cmd; leave it as harmless recovery helper if locked.
    try:(root/'Uninstall.cmd').unlink(missing_ok=True)
    except OSError:pass
    progress('Uninstalled; personal data preserved',100)
    return Result(Path(python),backup)
