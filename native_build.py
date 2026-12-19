"""Developer/RC build-only provisioning; the published helper is self-contained."""
import os,shutil,tempfile,json
from pathlib import Path
from install_runtime import SetupError,checked

SDK_ID='Microsoft.DotNet.SDK.8'
def dotnet_sdk(run):
    paths=[shutil.which('dotnet.exe')]
    for name in ('ProgramFiles','ProgramW6432'):
        if os.environ.get(name):paths.append(str(Path(os.environ[name])/'dotnet'/'dotnet.exe'))
    for path in dict.fromkeys(p for p in paths if p):
        if Path(path).is_file():
            code,out=run([path,'--list-sdks'],timeout=25)
            if code==0 and any(line.strip().startswith('8.') for line in out.splitlines()):return path
    return None

def build_sensor_helper(source,output,run,progress=lambda *_:None,provision=True,inventory=None):
    sdk=dotnet_sdk(run)
    if not sdk and provision:
        winget=shutil.which('winget.exe')
        if not winget:raise SetupError('The .NET 8 SDK build tool is missing. Install Microsoft .NET 8 SDK or retry setup with advanced hardware monitoring unchecked.')
        progress('Preparing the .NET 8 build tool (Windows may ask for permission)',68)
        checked(run,[winget,'install','--id',SDK_ID,'--exact','--source','winget','--accept-package-agreements','--accept-source-agreements','--disable-interactivity'],
                'Could not install the .NET 8 SDK. The current TowerLCD installation has not been changed.',timeout=1800)
        sdk=dotnet_sdk(run)
    if not sdk:raise SetupError('The .NET 8 SDK could not be verified. Reopen Setup after installation.')
    output=Path(output).resolve()
    progress('Building the private hardware reader',73)
    with tempfile.TemporaryDirectory(prefix='TowerLCD-sensor-build-') as tmp:
        project=Path(tmp)/'native';shutil.copytree(Path(source)/'native',project,ignore=shutil.ignore_patterns('bin','obj'))
        checked(run,[sdk,'publish',project/'TowerLCD.Sensors.csproj','-c','Release','-r','win-x64','--self-contained','true',
                     '--output',output,'--nologo','--source','https://api.nuget.org/v3/index.json',*(['-p:RestorePackagesWithLockFile=true'] if inventory is not None else [])],'Integrated sensor build failed. See setup.log. Your previous Studio is still installed.',timeout=900)
        if inventory is not None:
            inventory=Path(inventory);inventory.mkdir(parents=True,exist_ok=True)
            lock=project/'packages.lock.json'
            if lock.is_file():shutil.copy2(lock,inventory/'nuget-packages.lock.json')
            assets=json.loads((project/'obj'/'project.assets.json').read_text(encoding='utf-8'))
            packages={}
            for name,entry in assets.get('libraries',{}).items():
                if entry.get('type')!='package':continue
                packages[name]={'sha512':entry.get('sha512'),'type':'package'}
                rel=entry.get('path')
                if not rel:continue
                for folder in assets.get('packageFolders',{}):
                    base=Path(folder).resolve();package=base/rel
                    if not package.is_dir() or not package.resolve().is_relative_to(base):continue
                    for f in package.iterdir():
                        if f.is_file() and any(token in f.name.lower() for token in ('license','notice','copying','copyright','.nuspec')):
                            target=inventory/'nuget-notices'/name.replace('/','-')/f.name
                            target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,target)
                    break
            (inventory/'nuget-packages.json').write_text(json.dumps(packages,indent=2),encoding='utf-8')
            (inventory/'dotnet-sdk.txt').write_text(checked(run,[sdk,'--version'],'Cannot identify .NET SDK.',timeout=30),encoding='utf-8')
    if not (output/'TowerLCD.Sensors.exe').is_file() or not (output/'LibreHardwareMonitorLib.dll').is_file():
        raise SetupError('The integrated sensor build is incomplete.')
    for pdb in output.rglob('*.pdb'):
        pdb.unlink()
    from native_launcher_build import build_launcher
    build_launcher(source,output,progress)
    # Copy resolved build licenses/notices later during public-release review.
    return output
