"""Pure nested group, numeric transform and portable layout helpers."""
import copy,math,uuid,json,hashlib,zipfile,os,re,stat,tempfile
from pathlib import Path
from designer_geometry import bounds

def path(l):
    p=l.get('group_path') or []
    return list(p) if p else [l['group']] if l.get('group') else []
def names(l):
    p=path(l);n=list(l.get('group_names') or []);return (n+[l.get('group_name') or 'Group']*len(p))[:len(p)]
def set_path(l,p,n):
    l['group_path']=list(p);l['group_names']=list(n);l['group']=p[-1] if p else '';l['group_name']=n[-1] if n else ''
def within(l,p):return path(l)[:len(p)]==list(p)
def selection(layers,selected,scope=()):
    scope=list(scope);roots=set();direct={id(l) for l in selected}
    for l in selected:
        p=path(l)
        if p[:len(scope)]==scope and len(p)>len(scope):roots.add(tuple(p[:len(scope)+1]))
    return [l for l in layers if id(l) in direct or any(within(l,r) for r in roots)]
def nest(layers,scope=(),name='Group'):
    scope=list(scope);new=uuid.uuid4().hex
    for l in layers:
        p=path(l);n=names(l)
        if p[:len(scope)]!=scope:scope=[]
        i=len(scope);set_path(l,p[:i]+[new]+p[i:],n[:i]+[name]+n[i:])
    return scope+[new]
def unnest(layers,scope=()):
    i=len(scope)
    for l in layers:
        p=path(l);n=names(l)
        if len(p)>i:set_path(l,p[:i]+p[i+1:],n[:i]+n[i+1:])
def clone_groups(layers):
    ids={}
    for l in layers:
        p=path(l);n=names(l);set_path(l,[ids.setdefault(k,uuid.uuid4().hex) for k in p],n);l['layer_uid']=uuid.uuid4().hex
def transform(layers,x,y,w,h,rotation=0,scale_text=True):
    if not layers:return
    ox,oy,ow,oh=bounds(layers);sx=w/max(1,ow);sy=h/max(1,oh);cx=x+w/2;cy=y+h/2;angle=math.radians(rotation)
    from refine_runtime import update
    for q in layers:
        nw=max(1,round(q['w']*sx));nh=max(1,round(q['h']*sy));px=x+(q['x']-ox+q['w']/2)*sx;py=y+(q['y']-oy+q['h']/2)*sy;dx=px-cx;dy=py-cy
        px=cx+dx*math.cos(angle)-dy*math.sin(angle);py=cy+dx*math.sin(angle)+dy*math.cos(angle)
        update(q,x=round(px-nw/2),y=round(py-nh/2),w=nw,h=nh)
        if rotation:update(q,rotation=((q.get('rotation',0)+rotation+180)%360)-180,rotation_pivot='Center')
        if scale_text and not (q.get('locked') or q.get('lock_size')) and q['kind'] in ('Text','Value','Music text','Clock text','Calendar'):update(q,size=max(5,min(140,round(q['size']*min(sx,sy)))))

ASSET_KEYS={'media','image_path','mask_image','font','art'}
MAX_ASSET=250*1024*1024;MAX_TOTAL=750*1024*1024
def _system_font(p):
    try:
        return p.resolve().is_relative_to((Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts').resolve())
    except (ValueError,OSError):return False
def _map_assets(node,fn):
    if isinstance(node,list):return [_map_assets(v,fn) for v in node]
    if not isinstance(node,dict):return node
    out={}
    for k,v in node.items():
        if k in ASSET_KEYS and isinstance(v,str):out[k]=fn(k,v)
        elif k=='images' and isinstance(v,str):out[k]='|'.join(fn('image_path',p) for p in v.split('|'))
        else:out[k]=_map_assets(v,fn)
    return out
# Only bundled, reviewed image state paths are accepted from portable files.
BUILTIN_IMAGES={f'asset:assets/{kind}/{i:02}.png' for kind in ('prism','tube') for i in range(21)}
MEDIA_EXTENSIONS={'.png','.jpg','.jpeg','.gif','.webp','.bmp','.mp4','.webm','.mov','.mkv','.avi','.m4v','.tiff','.tif'}
FONT_EXTENSIONS={'.ttf','.otf','.ttc'}
PACK_MEMBER=re.compile(r'assets/[0-9a-f]{24}-[A-Za-z0-9_. -]{1,100}$')
def _safe_font_name(value):
    # A font display name is not a path, URL or network share.
    return len(value)<=150 and bool(re.fullmatch(r"[\w .+()-]+",value)) and value.strip() not in ('.','..') and not value.endswith((' ','.')) and not re.match(r'^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)',value,re.I)
def _portable_basename(p):
    suffix=p.suffix.lower();stem=re.sub(r'[^A-Za-z0-9_. -]','_',p.stem).strip(' .')[:75] or 'asset'
    return stem.lower()+suffix
def export_pack(path,design,include_fonts=False):
    """Portable assets are explicit exports, never implicit absolute references.
    System fonts and custom font files are referenced by name unless the user
    affirmatively chooses to include non-system font binaries.
    """
    files={};warnings=[];total=0
    def asset(key,value):
        nonlocal total
        if not value:return value
        if value.startswith('asset:'):
            if value not in BUILTIN_IMAGES or key=='font':raise ValueError('Unknown built-in artwork reference.')
            return value
        # Do not dereference UNC paths or URLs in a portable export.
        if value.startswith(('\\\\','//')) or '://' in value:
            warnings.append('A network asset was omitted. Copy it locally before exporting.');return ''
        p=Path(value)
        if key=='font':
            name=p.name
            if not _safe_font_name(name):name='segoeui.ttf'
            if _system_font(p) or not include_fonts:
                if p.is_absolute() and not _system_font(p):warnings.append('Font referenced by name only: '+name)
                return name
            if not p.is_absolute():return name
        extensions=FONT_EXTENSIONS if key=='font' else MEDIA_EXTENSIONS
        if p.suffix.lower() not in extensions or not p.is_file():
            warnings.append('Missing or unsupported asset omitted: '+p.name);return ''
        size=p.stat().st_size
        if size>MAX_ASSET:raise ValueError('Asset exceeds 250 MB: '+p.name)
        digest=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
        member='assets/'+digest.hexdigest()[:24]+'-'+_portable_basename(p)
        if member not in files:
            total+=size
            if total>MAX_TOTAL:raise ValueError('Package exceeds 750 MB')
            files[member]=p
        return 'pack:'+member
    d=_map_assets(design,asset);dst=Path(path);tmp=dst.with_suffix(dst.suffix+'.tmp')
    try:
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            z.writestr('manifest.json',json.dumps(dict(format='TowerLCD portable',version=1,design=d),indent=2))
            for member,p in files.items():z.write(p,member)
        tmp.replace(dst)
    finally:
        if tmp.exists():tmp.unlink()
    return warnings

def import_pack(path,root):
    from release_archive import validate_names
    from install_runtime import SetupError
    root=Path(root)/'design-assets'/'packages'
    with zipfile.ZipFile(path) as z:
        entries=z.infolist();names=[i.filename for i in entries]
        if len(entries)>2000 or sum(i.file_size for i in entries)>MAX_TOTAL+5*1024*1024:raise ValueError('Invalid package size')
        try:validate_names(names)
        except SetupError as exc:raise ValueError('Invalid portable package path or duplicate entries.') from exc
        for i in entries:
            if i.is_dir() or stat.S_IFMT(i.external_attr>>16) not in (0,stat.S_IFREG) or i.flag_bits&1:raise ValueError('Unsupported portable archive entry.')
            if i.filename!='manifest.json' and (not PACK_MEMBER.fullmatch(i.filename) or i.file_size>MAX_ASSET):raise ValueError('Invalid asset entry.')
        if 'manifest.json' not in names:raise ValueError('Package manifest is missing.')
        info=z.getinfo('manifest.json')
        if info.file_size>5*1024*1024:raise ValueError('Manifest too large')
        manifest=json.loads(z.read(info));design=manifest.get('design') if isinstance(manifest,dict) else None
        if not isinstance(manifest,dict) or manifest.get('format')!='TowerLCD portable' or manifest.get('version')!=1 or not isinstance(design,dict) or not isinstance(design.get('layers'),list):raise ValueError('Invalid TowerLCD package')
        references={}
        def resolve(key,value):
            if not value:return value
            if value.startswith('asset:') and value in BUILTIN_IMAGES and key!='font':return value
            if not value.startswith('pack:'):
                if key=='font' and _safe_font_name(value):return value
                raise ValueError('External file references are not allowed in shared packages. Re-export the original layout with its local assets.')
            member=value[5:]
            if not PACK_MEMBER.fullmatch(member) or member not in names:raise ValueError('Invalid or missing asset path.')
            ext=Path(member).suffix.lower()
            if ext not in (FONT_EXTENSIONS if key=='font' else MEDIA_EXTENSIONS):raise ValueError('Unsupported asset type.')
            references[member]=root/member.split('/')[-1]
            return str(references[member])
        resolved=_map_assets(design,resolve)
        if set(names)!=set(references)|{'manifest.json'}:raise ValueError('Package contains unreferenced files.')
        root.mkdir(parents=True,exist_ok=True)
        # Verify the entire package before making any extracted asset available.
        with tempfile.TemporaryDirectory(prefix='.verify-',dir=root) as td:
            staged={}
            for member,target in references.items():
                if target.is_symlink() or not target.resolve().is_relative_to(root.resolve()):raise ValueError('Unsafe asset destination.')
                digest=hashlib.sha256();tmp=Path(td)/target.name
                with z.open(member) as src,tmp.open('xb') as dst:
                    for chunk in iter(lambda:src.read(1024*1024),b''):digest.update(chunk);dst.write(chunk)
                if not target.name.startswith(digest.hexdigest()[:24]+'-'):raise ValueError('Asset digest mismatch')
                if target.exists() and (not target.is_file() or _file_digest(target)!=digest.hexdigest()):raise ValueError('An existing asset has the same name but different content.')
                staged[target]=tmp
            for target,tmp in staged.items():
                if not target.exists():tmp.replace(target)
        return resolved

def _file_digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
