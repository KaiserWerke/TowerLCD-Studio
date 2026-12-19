"""Offline release installation: verify all bundled files, then transactionally swap."""
from __future__ import annotations
import hashlib,json,os,shutil,sys,tempfile,time
from pathlib import Path
from install_runtime import (SetupError,Result,Runner,Options,swap_app,
                             register_uninstall,shortcuts,launch,snapshot,unique_backup)
from sentinel_runtime import VERSION,read_json,atomic_json,stop_installed
from release_archive import MANIFEST,REQUIRED,verify_archive,validate_names
def files(source):
    source=Path(source)
    return sorted(p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file() and p.name!=MANIFEST)
def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def make_bundle_manifest(source):
    source=Path(source)
    return {'version':VERSION,'files':{n:digest(source/n) for n in files(source)}}
def verify_bundle(source):
    source=Path(source).resolve()
    man=read_json(source/MANIFEST,{}) or {}
    if man.get('version')!=VERSION or not isinstance(man.get('files'),dict):raise SetupError('Incomplete or incompatible Windows package. Extract the full release ZIP.')
    listed=set(man['files']);validate_names(list(man['files']))
    if listed!=set(files(source)) or not REQUIRED<=listed:raise SetupError('Windows package files are missing or unexpected.')
    for name,value in man['files'].items():
        p=source/name
        if p.is_symlink() or not p.resolve().is_relative_to(source) or digest(p)!=value:raise SetupError('Package integrity check failed: '+name)
    return man

def stage_bundle(source,root,progress=lambda *_:None):
    source=Path(source);stage=Path(tempfile.mkdtemp(prefix='.setup-stage-',dir=root))
    try:
        if source.is_file():
            verify_archive(source,stage,progress);return stage
        man=verify_bundle(source)
        for name,value in man['files'].items():
            src=Path(source)/name;dst=stage/name;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dst)
            if digest(dst)!=value:raise SetupError('Copy verification failed: '+name)
        shutil.copy2(Path(source)/MANIFEST,stage/MANIFEST)
        return stage
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True);raise

def _stop(root,close_editor):
    try:stop_installed(Path(root)/'app'/'tower.py',close_editor,lambda:True)
    except RuntimeError as exc:raise SetupError(str(exc)) from None

def installed(root):
    return any((Path(root)/'app'/name).is_file() for name in ('TowerLCDStudio.exe','tower.py'))

def install(source,root,base,options,progress=lambda *_:None,run=None):
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True);source=Path(source).resolve()
    run=run or Runner(root/'setup.log');prior=read_json(root/'install-state.json',{}) or {}
    warnings=[];stage=None;stopped=False;success=False;had_old=installed(root)
    app=root/'app';exe=app/'TowerLCDStudio.exe';tools={n:str(app/'tools'/(n+'.exe')) for n in ('ffmpeg','ffprobe')}
    progress('Verifying the complete offline package',10)
    stage=stage_bundle(source,root,progress)
    try:
        # Validate the actual bundled media programs before replacing anything.
        from install_runtime import checked
        for n in ('ffmpeg','ffprobe'):
            checked(run,[stage/'tools'/(n+'.exe'),'-version'],n+' did not start.',timeout=20)
        progress('Closing the previous Studio session safely',65);_stop(root,options.close_editor);stopped=had_old
        from bridge_runtime import prepare_bridge
        if options.integrated:
            progress('Approve the one-time administrator sensor permission prompt',72)
            prepare_bridge(stage/'SensorBridge.ps1',stage/'_internal'/'sensor-helper',run)
        metadata={'install-state.json':{'version':VERSION,'launcher':str(exe),'runtime':'bundled','startup':options.startup,'desktop':options.desktop,'media':True,'music':True,'audio':True,'integrated':options.integrated,'installed_at':time.time()},
                  'sensor-provider.json':{'mode':'private' if options.integrated else 'off'},'runtime-tools.json':tools}
        progress('Backing up and installing Studio',80);backup=swap_app(root,stage,metadata);stage=None;success=True
        progress('Creating Windows shortcuts and uninstall entry',94)
        try:
            status=shortcuts(run,exe,root,options);status['updated']=time.time();atomic_json(root/'startup-status.json',status)
            if status.get('disabled') and options.startup:warnings.append('Windows Startup Apps disabled the shortcut. Enable it in Task Manager if desired.')
        except (SetupError,OSError) as exc:warnings.append(str(exc).splitlines()[0])
        try:
            # The one-file installer is large. Install the small verified maintenance
            # executable as the Windows uninstall entry instead of copying the full bundle.
            maintenance=app/'TowerLCDMaintenance.exe'
            src=maintenance.resolve() if maintenance.is_file() else Path(base).resolve();dst=root/'TowerLCDSetup.exe'
            if src!=dst:
                temp=root/'.new-setup.exe';shutil.copy2(src,temp);temp.replace(dst)
            register_uninstall(root)
        except OSError as exc:warnings.append('Could not register the uninstaller: '+str(exc)[:150])
        progress('Installation complete',100);return Result(exe,backup,warnings,tools)
    finally:
        if stage is not None and stage.exists():shutil.rmtree(stage,ignore_errors=True)
        if stopped and had_old and not success:
            try:
                if (app/'TowerLCDStudio.exe').is_file():launch(exe,root,True)
                elif prior.get('python'):launch(Path(prior['python']),root,True)
            except OSError:pass

def uninstall(source,root,base,progress=lambda *_:None,run=None):
    root=Path(root).resolve();run=run or Runner(root/'setup.log')
    if not (root/'app'/'TowerLCDStudio.exe').is_file():raise SetupError('The bundled version of Studio is not installed.')
    progress('Stopping TowerLCD processes',20);_stop(root,True)
    from bridge_runtime import remove_bridge
    progress('Removing protected sensor reader (approve Windows prompt if shown)',35)
    try:remove_bridge(root/'app'/'SensorBridge.ps1',run)
    except Exception:
        try:launch(root/'app'/'TowerLCDStudio.exe',root,True)
        except OSError:pass
        raise
    progress('Removing owned shortcuts',45)
    shortcuts(run,root/'app'/'TowerLCDStudio.exe',root,Options(),remove=True)
    progress('Archiving installed application',80)
    backup=unique_backup(root,'uninstalled');snapshot(root,backup);(root/'app').rename(backup/'app')
    register_uninstall(root,remove=True)
    (root/'install-state.json').unlink(missing_ok=True)
    progress('Uninstalled; personal data preserved',100)
    return Result(Path(base),backup)
