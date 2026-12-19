"""Shared curated lists, tags, and bounded manual preset use counts."""
import copy,time
from pathlib import Path
from sentinel_runtime import read_json,safe_json
from curated_presets import visible_builtins,RETIRED
from presets import OVERLAYS,build,ATELIER2_NAMES,SPECTRUM_NAMES,ATELIER_CATEGORIES,CREATIVE_CATEGORIES,CLOCK_CATEGORIES
from atelier2_presets import design as atelier2_design,CATEGORIES as ATELIER2_CATEGORIES
from spectrum_presets import preset_design as spectrum_design

def entries(data,only_favorites=False):
    return [(f'built:{n}',n,'Media + stats' if n in OVERLAYS else 'Dashboard') for n,*_ in visible_builtins(data.get('favorites',[]),only_favorites)]+[(f'custom:{n}',n,d.get('mode','Dashboard')) for n,d in data.get('custom',{}).items() if isinstance(d,dict)]

def design_for(key,data):
    group,_,name=key.partition(':')
    if group=='custom':d=copy.deepcopy(data.get('custom',{}).get(name))
    elif group=='built':
        from presets import CATALOG
        if name not in {r[0] for r in CATALOG}:return None
        mode='Media + stats' if name in OVERLAYS else 'Dashboard'
        if name in ATELIER2_NAMES:d=dict(atelier2_design(name),mode=mode)
        elif name in SPECTRUM_NAMES:d=spectrum_design(name)
        else:
            bg,layers=build(name);d=dict(background=bg,layers=layers,mode=mode,layout_axis='Landscape')
    else:return None
    return dict(d,preset_name=name,preset_key=key) if isinstance(d,dict) else None

def draft_design(c):
    """Capture a reusable design, not app state or the currently applied output."""
    from display_orientation import canvas_size,layout_axis,variant
    from media_pipeline import settings
    mode=c.get('mode','Dashboard')
    result={**settings(c),
        'mode':mode if mode in ('Dashboard','Media + stats','Media') else 'Dashboard',
        'background':c.get('background','#101010'),
        'layers':copy.deepcopy(c.get('layers',[])),
        'layout_axis':layout_axis(c),'layout_resolution':list(canvas_size(c)),
        'axis_variants':copy.deepcopy(c.get('axis_variants') or {}),
        'music_background_role':c.get('music_background_role','Fixed'),
        'music_accent':c.get('music_accent','Artwork'),
        'designer_guides':copy.deepcopy(c.get('designer_guides',{}))}
    if result['mode']!='Dashboard':result['media']=c.get('media','')
    # Refresh the edited orientation instead of retaining an earlier snapshot.
    result['axis_variants'][result['layout_axis']]=variant(result)
    return result

def reserved_names(data):
    from presets import CATALOG
    return {str(n).strip().casefold() for n in data.get('custom',{})}|{r[0].casefold() for r in CATALOG}

def suggested_name(c,data):
    base=str(c.get('preset_name') or 'My preset').strip()[:100]
    if base.casefold() in reserved_names(data):base+=' copy'
    if not base:base='My preset'
    name=base;i=2;used=reserved_names(data)
    while name.casefold() in used:name=f'{base} {i}';i+=1
    return name

def new_preset(data,name,c):
    """Return independent library data; refuse overwrites even with case changes."""
    name=name.strip()
    if not name or len(name)>120 or any(ord(ch)<32 or ord(ch)==127 for ch in name):
        raise ValueError('Enter a preset name of 1–120 characters on one line.')
    if name.casefold() in reserved_names(data):
        raise ValueError('A preset with that name already exists. Choose a different name.')
    updated=copy.deepcopy(data)
    updated.setdefault('custom',{})[name]=draft_design(c)
    return name,updated

def search_text(name,key,data):
    category=ATELIER2_CATEGORIES.get(name,ATELIER_CATEGORIES.get(name,CLOCK_CATEGORIES.get(name,CREATIVE_CATEGORIES.get(name,''))))
    return ' '.join([name,str(category),*map(str,data.get('tags',{}).get(key,[])),*[n for n,keys in data.get('collections',{}).items() if key in keys]]).casefold()

def matches(name,key,data,query):
    terms=str(query).casefold().split()
    text=search_text(name,key,data)
    return all(term in text for term in terms)

def record_use(root,c):
    key=c.get('preset_key')
    if not isinstance(key,str) or not key.startswith(('built:','custom:')):return
    p=Path(root)/'preset-usage.json';d=read_json(p,{}) or {};u=d.get('usage',{})
    old=u.get(key,{})
    u[key]=dict(count=int(old.get('count',0))+1,last=time.time())
    safe_json(p,dict(usage=dict(sorted(u.items(),key=lambda x:x[1].get('last',0),reverse=True)[:1024])))

def usage(root):return (read_json(Path(root)/'preset-usage.json',{}) or {}).get('usage',{})

def organize(data,keys,tag='',collection='',favorite=None,remove=False):
    keys=list(dict.fromkeys(keys))
    if tag:
        tags=data.setdefault('tags',{})
        for key in keys:
            old=list(tags.get(key,[]))
            if remove:old=[x for x in old if x.casefold()!=tag.casefold()]
            elif tag.casefold() not in {x.casefold() for x in old}:old.append(tag)
            tags[key]=old
    if collection:
        groups=data.setdefault('collections',{});old=list(groups.get(collection,[]))
        groups[collection]=[x for x in old if x not in keys] if remove else list(dict.fromkeys(old+keys))
    if favorite is not None:
        old=list(data.setdefault('favorites',[]))
        data['favorites']=list(dict.fromkeys(old+keys)) if favorite else [x for x in old if x not in keys]
