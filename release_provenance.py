"""Capture build provenance; this inventory is not itself a license clearance."""
from __future__ import annotations
import hashlib,json,shutil,zipfile,sys
from pathlib import Path
from install_runtime import checked
from native_launcher_build import GO_VERSION,GO_SHA

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def collect_python_inventory(python,env,dest,run):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    checked(run,[python,'-m','pip','check'],'Build environment dependencies are inconsistent.',timeout=60)
    for name,args in [('python-versions.txt',['-m','pip','freeze','--all']),('python-runtime.txt',['-c','import sys,platform; print(sys.version); print(platform.machine())'])]:
        (dest/name).write_text(checked(run,[python,*args],'Could not record build dependencies.',timeout=60),encoding='utf-8')
    site=Path(env)/'Lib'/'site-packages';notices=dest/'python-notices';notices.mkdir()
    for p in sorted(site.glob('*.dist-info')):
        for f in p.rglob('*'):
            if f.is_file() and any(x in f.name.lower() for x in ('license','notice','copying','copyright','metadata')):
                if not f.resolve().is_relative_to(p.resolve()):continue
                dst=notices/p.name/f.relative_to(p);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dst)
    # Collect the actual CPython base-distribution notices if present,
    # rather than assuming site-packages metadata covers the interpreter.
    script="import sys,shutil; from pathlib import Path; dest=Path(sys.argv[1]); dest.mkdir(exist_ok=True); found=[p for p in (Path(sys.base_prefix)/'LICENSE.txt',Path(sys.base_prefix)/'LICENSE',Path(sys.base_prefix)/'NEWS.txt') if p.is_file()]; [shutil.copy2(p,dest/p.name) for p in found]; print('CPython notice files: '+str(len(found)))"
    result=checked(run,[python,'-c',script,dest/'python-runtime-notices'],'Could not inspect Python runtime notices.',timeout=60)
    (dest/'python-runtime-notices-status.txt').write_text(result,encoding='utf-8')
    (dest/'go-toolchain.json').write_text(json.dumps({'version':GO_VERSION,'windows_amd64_archive_sha256':GO_SHA,'build_only':True},indent=2),encoding='utf-8')

def collect_ffmpeg(tools,dest,run):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True);info={}
    for name,path in tools.items():
        entry={'sha256':sha(path),'size':Path(path).stat().st_size}
        for flag,tag in (('-version','version'),('-buildconf','buildconf'),('-L','license')):
            out=checked(run,[path,flag],name+' '+tag+' could not be recorded.',timeout=30)
            (dest/(name+'-'+tag+'.txt')).write_text(out,encoding='utf-8')
            if tag=='version':entry['version_line']=out.splitlines()[0] if out.splitlines() else ''
            if tag=='buildconf' and '--enable-nonfree' in out:raise RuntimeError('FFmpeg is built with --enable-nonfree; do not package this build.')
        info[name]=entry
    (dest/'media-binaries.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    return info

def source_archive(source,out,manifest):
    """Include only the verified source payload plus explicit documentation/tests."""
    source=Path(source);names=set(manifest['files'])|{'package-manifest.json'}
    # Tests, community templates and documentation are now manifest-verified.
    # No unverified extra paths or local files are added to the public candidate.
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n in sorted(names):
            p=source/n
            if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(source.resolve()):
                if n in manifest['files'] and sha(p)!=manifest['files'][n]:raise RuntimeError('Verified source changed during build: '+n)
                z.write(p,'TowerLCD/'+n)
            elif n in manifest['files']:raise RuntimeError('Verified source disappeared during build: '+n)
    with zipfile.ZipFile(out) as z:
        if z.testzip() is not None:raise RuntimeError('Source archive is corrupt.')

def collect_payload_inventory(payload,dest):
    payload=Path(payload);rows=[]
    for p in sorted(payload.rglob('*')):
        if p.is_file():
            if p.is_symlink() or not p.resolve().is_relative_to(payload.resolve()):raise RuntimeError('Unexpected payload symlink.')
            rows.append({'path':p.relative_to(payload).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size})
    (Path(dest)/'payload-files.json').write_text(json.dumps({'scope':'frozen app, native reader, maintenance tool, media tools and notices before evidence files are added','files':rows},indent=2)+'\n',encoding='utf-8')
    return len(rows)
