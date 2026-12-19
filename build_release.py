"""Build a private, one-file Windows x64 packaging preview on a Windows build PC."""
from pathlib import Path
import os,sys,shutil,tempfile,json,time
from install_runtime import Runner,Options,prepare_media,verify_source,checked,SetupError,root_path
from native_build import build_sensor_helper
from build_hook_guard import prepare_project_hooks
from offline_runtime import make_bundle_manifest,verify_bundle
from release_archive import create_archive
from release_provenance import collect_python_inventory,collect_ffmpeg,source_archive,sha,collect_payload_inventory
from sentinel_runtime import VERSION
SRC=Path(__file__).resolve().parent

def version_info(path,description,name):
    release=VERSION.split()[0]
    numbers=tuple(map(int,release.split('-',1)[0].split('.')))+(0,)
    text=f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers},prodvers={numbers},mask=0x3f,flags=0x0,OS=0x40004,fileType=0x1,subtype=0x0,date=(0,0)),
  kids=[StringFileInfo([StringTable('040904B0',[
    StringStruct('CompanyName','TowerLCD Studio'),
    StringStruct('FileDescription',{description!r}),
    StringStruct('FileVersion',{release!r}),
    StringStruct('InternalName',{name!r}),
    StringStruct('OriginalFilename',{(name+'.exe')!r}),
    StringStruct('ProductName','TowerLCD Studio'),
    StringStruct('ProductVersion',{release!r})])]),
    VarFileInfo([VarStruct('Translation',[1033,1200])])])
"""
    path.write_text(text,encoding='utf-8');return path

def main():
    if os.name!='nt' or sys.maxsize<2**32 or sys.version_info[:2]!=(3,12):
        raise SetupError('Use Build-Release.cmd on Windows x64 with Python 3.12.')
    manifest=verify_source(SRC)
    from release_audit import audit_tree,audit_archive
    source_review=audit_tree(SRC)
    build=Path(os.environ['LOCALAPPDATA'])/'TowerLCDBuild';build.mkdir(exist_ok=True)
    log=build/'release-build.log';run=Runner(log)
    def progress(title,n):print(f'[{n:3}%] {title}',flush=True)
    # Fail before the expensive compilation if the production pointer update
    # cannot run on this machine's Windows PowerShell 5.1.
    from bridge_runtime import system_exe
    progress('Testing Windows sensor configuration upgrades',2)
    checked(run,[system_exe('WindowsPowerShell/v1.0/powershell.exe'),'-NoProfile','-NonInteractive',
        '-ExecutionPolicy','Bypass','-File',SRC/'build_tools'/'test-sensor-pointer.ps1',
        '-BridgeScript',SRC/'SensorBridge.ps1'],'Windows sensor upgrade regression test failed. See release-build.log.',timeout=30)
    if shutil.disk_usage(build).free<6*1024**3:raise SetupError('Free at least 6 GB on the Windows system drive before building.')
    env=build/'build-venv-0250';python=env/'Scripts'/'python.exe'
    progress('Preparing an isolated Windows build environment',5)
    if not python.is_file():checked(run,[sys.executable,'-m','venv',env],'Could not create build environment',timeout=300)
    checked(run,[python,'-m','pip','--disable-pip-version-check','--no-input','install','-r',SRC/'build_requirements.txt'],
        'Could not prepare release build dependencies. See release-build.log.',timeout=1800,cwd=SRC)
    progress('Checking source provenance and portable import safety',57)
    checked(run,[python,SRC/'tests'/'test_open_source.py'],'Source or portable package safety regression failed. See release-build.log.',timeout=120,cwd=SRC)
    progress('Checking gallery and Designer workspace',59)
    checked(run,[python,SRC/'tests'/'test_polish.py'],'Workspace catalog regression test failed. See release-build.log.',timeout=120,cwd=SRC)
    checked(run,[python,SRC/'tests'/'test_polish_ui.py'],'Qt workspace regression test failed. See release-build.log.',timeout=120,cwd=SRC)
    warnings=[];root=root_path();root.mkdir(exist_ok=True)
    tools=prepare_media(root,Options(media=True),run,progress,warnings)
    if len(tools)!=2:raise SetupError('Both FFmpeg and FFprobe are needed for an offline release.')
    with tempfile.TemporaryDirectory(prefix='release-',dir=build) as tmp:
        tmp=Path(tmp);helper=tmp/'sensor-helper';inventory=tmp/'build-inventory';inventory.mkdir()
        collect_python_inventory(python,env,inventory,run)
        media=collect_ffmpeg(tools,inventory/'media',run)
        dist=tmp/'dist';work=tmp/'work';spec=tmp/'spec';spec.mkdir()
        hooks=tmp/'project-hooks'
        collisions=prepare_project_hooks(SRC,env,hooks)
        if collisions:print('Isolated unrelated module hooks: '+', '.join(collisions),flush=True)
        build_sensor_helper(SRC,helper,run,progress,inventory=inventory/'dotnet')
        common=[python,'-m','PyInstaller','--noconfirm','--clean','--windowed','--noupx','--icon',SRC/'TowerLCD.ico',
                '--distpath',dist,'--workpath',work,'--specpath',spec,'--paths',SRC,'--additional-hooks-dir',hooks]
        app=[*common,'--onedir','--name','TowerLCDStudio','--version-file',version_info(tmp/'studio-version.txt','TowerLCD Studio','TowerLCDStudio'),
             '--add-data',str(SRC/'assets')+':assets','--add-data',str(SRC/'TowerLCD.ico')+':.',
             '--add-data',str(SRC/'Startup.ps1')+':.', '--add-data',str(helper)+':sensor-helper',
             '--collect-data','tzdata','--collect-all','pywinusb','--collect-all','pyaudiowpatch','--collect-all','winrt',
             '--hidden-import','winrt.windows.media.control','--hidden-import','winrt.windows.storage.streams',
             '--hidden-import','winrt.windows.foundation','--hidden-import','winrt.windows.foundation.collections',
             SRC/'tower.py']
        progress('Compiling Studio (its playback runtime is self-contained)',75)
        checked(run,app,'Windows application build failed. See release-build.log.',timeout=1800,cwd=SRC)
        progress('Compiling the small uninstall/maintenance program',80)
        maintenance=[*common,'--onefile','--name','TowerLCDMaintenance','--version-file',version_info(tmp/'maintenance-version.txt','TowerLCD Studio Maintenance','TowerLCDMaintenance'),
                     '--add-data',str(SRC/'TowerLCD.ico')+':.',SRC/'installer.py']
        checked(run,maintenance,'Windows maintenance build failed.',timeout=900,cwd=SRC)
        maintenance_smoke=tmp/'maintenance-smoke.json'
        checked(run,[dist/'TowerLCDMaintenance.exe','--maintenance-test',maintenance_smoke],'Uninstaller self-test failed.',timeout=120)
        if not json.loads(maintenance_smoke.read_text(encoding='utf-8')).get('ok'):raise SetupError('Uninstaller smoke test failed.')
        payload=tmp/'payload';shutil.move(str(dist/'TowerLCDStudio'),payload)
        shutil.copy2(dist/'TowerLCDMaintenance.exe',payload/'TowerLCDMaintenance.exe')
        (payload/'tools').mkdir()
        for name,path in tools.items():
            target=payload/'tools'/(name+'.exe');shutil.copy2(path,target)
            if sha(target)!=media[name]['sha256']:raise SetupError('Media tool changed during build: '+name)
        for name in ('Startup.ps1','TowerLCD.ico','LICENSE','CREDITS.md','THIRD_PARTY.md','RELEASE-CANDIDATE-0240.md','PRIVATE-SENSORS-0241.md',
                     'RELEASE-WORKSHOP-0250.md','PUBLIC-RELEASE-CHECKLIST.md','ASSURANCE-0260.md','POLISH-0270.md','OPEN-SOURCE-0280.md','PRIVACY.md','SECURITY.md','CHANGELOG.md','SensorBridge.ps1'):
            shutil.copy2(SRC/name,payload/name)
        # Final payload contains exact wheel/NuGet inventories and gathered license notices,
        # and records exact FFmpeg binaries; this does not replace corresponding sources.
        payload_count=collect_payload_inventory(payload,inventory)
        (inventory/'source-review.json').write_text(json.dumps(source_review,indent=2)+'\n',encoding='utf-8')
        shutil.copytree(inventory,payload/'build-inventory')
        progress('Smoke-testing packaged Studio without writing to your LCD',85)
        smoke=tmp/'runtime-smoke.json'
        checked(run,[payload/'TowerLCDStudio.exe','--self-test',smoke],'Packaged runtime smoke test failed. See release-build.log.',timeout=120)
        result=json.loads(smoke.read_text(encoding='utf-8'))
        if not result.get('ok'):raise SetupError('Packaged runtime failed self-test: '+str(result))
        shutil.copy2(smoke,payload/'runtime-smoke.json')
        if result.get('sensor_protocol')!='responded':
            print('Native hardware readings not verified in this build-PC test. Test protected reader on real hardware.',flush=True)
        (payload/'bundle-manifest.json').write_text(json.dumps(make_bundle_manifest(payload),indent=2)+'\n',encoding='utf-8')
        verify_bundle(payload)
        archive=tmp/'payload.zip';progress('Verifying and compressing the offline payload',88)
        create_archive(payload,archive)
        progress('Embedding all verified files in one setup executable',91)
        setup=[*common,'--onefile','--name','TowerLCDSetup','--version-file',version_info(tmp/'setup-version.txt','TowerLCD Studio Setup','TowerLCDSetup'),
               '--add-data',str(SRC/'TowerLCD.ico')+':.','--add-data',str(archive)+':.',SRC/'installer.py']
        checked(run,setup,'Single-file Windows installer build failed. See release-build.log.',timeout=1800,cwd=SRC)
        setup_smoke=tmp/'setup-smoke.json'
        checked(run,[dist/'TowerLCDSetup.exe','--self-test',setup_smoke],'Embedded installer integrity smoke test failed.',timeout=300)
        setup_result=json.loads(setup_smoke.read_text(encoding='utf-8'))
        if not setup_result.get('ok') or not setup_result.get('embedded'):raise SetupError('Installer did not verify its embedded payload.')
        out=tmp/'output';out.mkdir()
        shutil.copy2(dist/'TowerLCDSetup.exe',out/'TowerLCDSetup.exe')
        source_archive(SRC,out/'TowerLCD-source.zip',manifest)
        archive_review=audit_archive(out/'TowerLCD-source.zip')
        if archive_review!=source_review:raise SetupError('Source archive review does not match source tree.')
        for name in ('PUBLIC-RELEASE-CHECKLIST.md','RELEASE-WORKSHOP-0250.md','ASSURANCE-0260.md','POLISH-0270.md','OPEN-SOURCE-0280.md','PRIVACY.md','SECURITY.md','CHANGELOG.md'):shutil.copy2(SRC/name,out/name)
        shutil.copytree(inventory,out/'build-inventory')
        (out/'READ-ME-FIRST.txt').write_text('PRIVATE TEST BUILD — not approved for public distribution. Launch TowerLCDSetup.exe normally. Do not run the whole installer as administrator. No Python, Go, .NET SDK or FFmpeg installation is required on the target. Some CPU sensors need the independently installed PawnIO driver; setup does not install drivers. This is an unsigned development build. See RELEASE-WORKSHOP-0250.md and PUBLIC-RELEASE-CHECKLIST.md.',encoding='utf-8')
        report={'version':VERSION,'channel':'private packaging preview','public_distribution_approved':False,
                'runtime_smoke':result,'setup_smoke':setup_result,'maintenance_smoke':json.loads(maintenance_smoke.read_text(encoding='utf-8')),
                'target_hardware_validation':'pending','source_review':source_review,'payload_inventory_files':payload_count,'media':media,'installer_bytes':(out/'TowerLCDSetup.exe').stat().st_size,
                'source_archive_sha256':sha(out/'TowerLCD-source.zip'),'installer_sha256':sha(out/'TowerLCDSetup.exe')}
        (out/'build-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        (out/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(out.iterdir()) if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='ascii')
        downloads=Path.home()/'Downloads';downloads.mkdir(exist_ok=True)
        dest=downloads/('TowerLCD-Studio-v'+VERSION.split()[0]+'-Private-Build-'+time.strftime('%Y%m%d-%H%M%S'))
        progress('Saving the standalone installer and private audit files',98)
        pending=dest.with_name(dest.name+'.building');shutil.copytree(out,pending)
        for file in ('TowerLCDSetup.exe','TowerLCD-source.zip'):
            if sha(pending/file)!=sha(out/file):raise SetupError('Output copy failed integrity check.')
        pending.rename(dest)
        progress('Private installer built',100);print('\nInstaller: '+str(dest/'TowerLCDSetup.exe')+'\nBuild log: '+str(log),flush=True)
        os.startfile(str(dest))
if __name__=='__main__':
    try:main()
    except Exception as e:print('\nBuild could not finish: '+str(e),file=sys.stderr);print('See %LOCALAPPDATA%\\TowerLCDBuild\\release-build.log');sys.exit(1)
