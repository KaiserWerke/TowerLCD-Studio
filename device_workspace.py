"""Independent saved designs and unsaved editor drafts for selectable outputs.
The active settings.json remains the single authoritative worker configuration.
"""
import copy
from pathlib import Path
from sentinel_runtime import read_json,atomic_json,save_config
from display_devices import read_target,write_target,device_spec,output_scene,target_size
from display_orientation import canvas_size,DEFAULT

FILE='device-workspaces.json'
MAX_WORKSPACES=32

def workspaces(root):
    data=read_json(Path(root)/FILE,{}) or {}
    values=data.get('workspaces',{})
    return {k:v for k,v in values.items() if device_spec(k) and isinstance(v,dict)} if isinstance(values,dict) else {}

def adapted(config,target,policy=None):
    state=copy.deepcopy(config)
    if policy:state['layout_policy']=policy
    state=output_scene(state,target)
    state['layout_resolution']=list(canvas_size(state))
    return state

def switch_workspace(root,target,draft=None,policy=None):
    """Persist current applied configuration and draft, then restore target.
    Pause is global. Profile rules are shared; saved manual designs and other
    settings in settings.json are per display. Config writes precede target
    write, and the engine always enforces actual target geometry.
    """
    root=Path(root);old=read_target(root)
    if device_spec(target) is None:raise ValueError('Unknown display output')
    path=root/'settings.json';saved=read_json(path,None)
    if path.exists() and saved is None:raise ValueError('Recover invalid settings in Diagnostics before switching outputs.')
    saved=saved or {}
    data=workspaces(root)
    if old!=target and target not in data and len(data)>=MAX_WORKSPACES and old in data:
        raise ValueError('Maximum of 32 saved display workspaces reached. Remove an unused workspace first.')
    if old!=target and len(set(data)|{old,target})>MAX_WORKSPACES:
        raise ValueError('Maximum of 32 saved display workspaces reached. Remove an unused workspace first.')
    old_saved=adapted(saved,old)
    old_draft=adapted(draft or saved,old)
    data[old]={'saved':old_saved,'draft':old_draft}
    dst=data.get(target,{})
    initial=dst.get('saved',saved)
    if not dst and target_size(old)!=target_size(target):initial={**saved,'lcd_orientation':DEFAULT}
    target_saved=adapted(initial,target,policy)
    target_saved['enabled']=saved.get('enabled',True)
    if old==target:
        target_draft=adapted(draft or saved,target,policy)
    elif 'draft' in dst:
        target_draft=adapted({**target_saved,**dst['draft']},target,policy)
    else:
        target_draft=copy.deepcopy(target_saved)
    target_draft['enabled']=target_saved['enabled']
    data[target]={'saved':target_saved,'draft':target_draft}
    previous=read_json(root/FILE,None)
    atomic_json(root/FILE,{'workspaces':data})
    try:
        save_config(path,target_saved);write_target(root,target)
    except Exception:
        try:
            atomic_json(path,saved)
            if previous is not None:atomic_json(root/FILE,previous)
        except Exception:pass
        raise
    return target_saved,target_draft

def remove_workspace(root,target):
    if target==read_target(root):raise ValueError('Switch away from this display before removing its saved workspace.')
    data=workspaces(root)
    data.pop(target,None);atomic_json(Path(root)/FILE,{'workspaces':data})
