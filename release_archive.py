"""Verified single-file installer payload. No unrestricted ZIP extraction."""
from __future__ import annotations
import hashlib,json,re,stat,zipfile
from pathlib import Path
from install_runtime import SetupError
from sentinel_runtime import VERSION

MANIFEST='bundle-manifest.json'
REQUIRED={'TowerLCDStudio.exe','Startup.ps1','TowerLCD.ico','tools/ffmpeg.exe','tools/ffprobe.exe',
          'SensorBridge.ps1','_internal/sensor-helper/TowerLCD.BridgeLauncher.exe',
          '_internal/sensor-helper/TowerLCD.Sensors.exe','_internal/sensor-helper/LibreHardwareMonitorLib.dll'}
MAX_FILES=30000
MAX_BYTES=5*1024**3
MAX_MANIFEST=16*1024**2
RESERVED=re.compile(r'^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)',re.I)

def valid_member(name):
    if not isinstance(name,str) or not name or len(name)>450:return False
    if any(ch in name for ch in '\\:<>|?*"') or any(ord(ch)<32 or ord(ch)==127 for ch in name):return False
    return all(part not in ('','.','..') and not part.endswith((' ','.')) and not RESERVED.match(part) for part in name.split('/'))

def validate_names(names):
    folded=set();dirs=set();files=set()
    for name in names:
        if not valid_member(name):raise SetupError('Unsafe package path: '+repr(name))
        key=name.casefold()
        if key in folded:raise SetupError('Duplicate Windows package path: '+name)
        folded.add(key);files.add(key)
        parts=key.split('/')
        for i in range(1,len(parts)):dirs.add('/'.join(parts[:i]))
    if files & dirs:raise SetupError('Package contains conflicting file and directory names.')

def read_index(z,need_maintenance=True):
    infos=z.infolist()
    if not infos or len(infos)>MAX_FILES or sum(i.file_size for i in infos)>MAX_BYTES:
        raise SetupError('Offline archive exceeds the supported package size.')
    names=[i.filename for i in infos]
    validate_names(names)
    for i in infos:
        mode=(i.external_attr>>16)&0xffff
        kind=stat.S_IFMT(mode)
        if i.is_dir() or kind not in (0,stat.S_IFREG) or i.flag_bits&1:
            raise SetupError('Unsupported ZIP entry: '+i.filename)
    if MANIFEST not in names:raise SetupError('Embedded package has no integrity manifest.')
    if z.getinfo(MANIFEST).file_size>MAX_MANIFEST:raise SetupError('Embedded manifest is too large.')
    try:manifest=json.loads(z.read(MANIFEST))
    except (ValueError,UnicodeError):raise SetupError('Embedded package manifest is invalid.') from None
    if not isinstance(manifest,dict) or manifest.get('version')!=VERSION or not isinstance(manifest.get('files'),dict):
        raise SetupError('Embedded package is incomplete or incompatible.')
    entries=manifest['files'];expected=REQUIRED|({'TowerLCDMaintenance.exe'} if need_maintenance else set())
    if set(names)!=(set(entries)|{MANIFEST}) or MANIFEST in entries or not expected<=set(entries):
        raise SetupError('Embedded package files are missing or unexpected.')
    for name,value in entries.items():
        if not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{64}',value):
            raise SetupError('Invalid integrity digest: '+name)
    return manifest

def verify_archive(archive,dest=None,progress=lambda *_:None,need_maintenance=True):
    """Verify contents by streaming. If dest is supplied, write only verified paths."""
    dest=Path(dest).resolve() if dest is not None else None
    try:
        with zipfile.ZipFile(archive) as z:
            manifest=read_index(z,need_maintenance)
            items=list(manifest['files'].items());total=sum(z.getinfo(n).file_size for n,_ in items) or 1;done=0;last=-1
            for name,wanted in items:
                h=hashlib.sha256()
                outpath=dest/name if dest is not None else None
                if outpath is not None:
                    if not outpath.resolve().is_relative_to(dest):raise SetupError('Package path escaped staging directory.')
                    outpath.parent.mkdir(parents=True,exist_ok=True)
                with z.open(name) as source:
                    if outpath is not None:
                        with outpath.open('xb') as output:
                            while (data:=source.read(1024*1024)):
                                h.update(data);output.write(data);done+=len(data)
                    else:
                        while (data:=source.read(1024*1024)):
                            h.update(data);done+=len(data)
                if h.hexdigest()!=wanted:raise SetupError('Embedded package integrity check failed: '+name)
                pct=int(50*done/total)
                if pct!=last:
                    progress('Verifying and staging offline files',10+pct);last=pct
            if dest is not None:(dest/MANIFEST).write_bytes(z.read(MANIFEST))
            return manifest
    except (zipfile.BadZipFile,KeyError,RuntimeError,NotImplementedError) as exc:
        raise SetupError('Embedded installer archive is corrupt: '+str(exc)[:150]) from None

def create_archive(source,archive):
    source=Path(source);archive=Path(archive)
    paths=sorted(p for p in source.rglob('*') if p.is_file())
    names=[p.relative_to(source).as_posix() for p in paths];validate_names(names)
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for file,name in zip(paths,names):
            if file.is_symlink() or not file.resolve().is_relative_to(source.resolve()):raise SetupError('Unsafe build payload file: '+name)
            z.write(file,name)
    return verify_archive(archive)
