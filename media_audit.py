"""Read-only media health report and exact-byte import deduplication."""
import hashlib, shutil, uuid
from pathlib import Path
from forge import EXTS
from sentinel_runtime import read_json
from collections import defaultdict

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def import_asset(library,src):
    library,src=Path(library),Path(src)
    n=src.stat().st_size;checksum=None
    for existing in library.iterdir():
        try:
            if not existing.is_file() or existing.suffix.lower() not in EXTS or existing.stat().st_size!=n:continue
            if existing.resolve()==src.resolve():return existing
            if checksum is None:checksum=digest(src)
            if digest(existing)==checksum:return existing
        except OSError:continue
    dest=library/src.name
    if dest.exists():dest=library/(src.stem+'-'+uuid.uuid4().hex[:8]+src.suffix)
    shutil.copy2(src,dest)
    return dest

def audit(root,editor=None):
    root=Path(root);library=root/'library';known=set();missing=set();errors=[]
    def visit(node):
        if isinstance(node,dict):
            for k,v in node.items():
                if k in ('media','image_path','mask_image','art') and isinstance(v,str) and v and Path(v).suffix.lower() in EXTS:
                    p=Path(v)
                    if not p.is_absolute():p=library/p
                    known.add(p.resolve())
                    if not p.is_file():missing.add(str(p))
                elif isinstance(v,(dict,list)):visit(v)
        elif isinstance(node,list):
            for v in node:visit(v)
    for name in ('settings.json','profiles.json','presets-v06.json','home-recents.json','draft-recovery.json','designer-library.json'):
        visit(read_json(root/name,{}) or {})
    # Include current unsaved design and explicit library favorites/collections.
    visit(editor or {})
    index=read_json(root/'forge-library.json',{}) or {}
    for names in [index.get('favorites',[]),*index.get('collections',{}).values()]:
        for name in names:
            p=library/name;known.add(p.resolve())
            if not p.is_file():missing.add(str(p))
    groups=defaultdict(list);files=[]
    for p in library.iterdir():
        try:
            if p.is_file() and p.suffix.lower() in EXTS:
                files.append(p);groups[p.stat().st_size].append(p)
        except OSError as e:errors.append(str(e))
    duplicates=[]
    for same_size in groups.values():
        if len(same_size)<2:continue
        by_hash=defaultdict(list)
        for p in same_size:
            try:by_hash[digest(p)].append(str(p))
            except OSError as e:errors.append(str(e))
        duplicates.extend(v for v in by_hash.values() if len(v)>1)
    return dict(duplicates=duplicates,missing=sorted(missing),unreferenced=sorted(str(p) for p in files if p.resolve() not in known),errors=errors,count=len(files))
