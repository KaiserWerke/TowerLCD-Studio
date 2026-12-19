"""Local workspace preferences, non-destructive editor recovery, and property locks."""
import copy,hashlib,json,time
from pathlib import Path
from sentinel_runtime import read_json,safe_json
from profile_rules import capture

LOCKS=('lock_position','lock_size','lock_appearance')
POSITION={'x','y'}
SIZE={'w','h','rotation','rotation_pivot'}
# Identity, ordering data, visibility, locks remain editable; content/appearance protected.
IDENTITY={'name','visible','locked',*LOCKS,'layer_uid','group','group_name','group_path','group_names'}
def permitted(layer,key):
    if key in IDENTITY:return True
    if key in POSITION:return not (layer.get('locked') or layer.get('lock_position'))
    if key in SIZE:return not (layer.get('locked') or layer.get('lock_size'))
    return not layer.get('lock_appearance')

def changes(layer,updates):
    return {key:copy.deepcopy(value) for key,value in updates.items() if permitted(layer,key)}
def update(layer,**updates):
    layer.update(changes(layer,updates))
def allowed_move(layer):return permitted(layer,'x')
def allowed_resize(layer):return permitted(layer,'w')
def allowed_appearance(layer):return not layer.get('lock_appearance',False)

def editor_state(c):
    return {**capture(c),**{k:copy.deepcopy(c[k]) for k in ('lcd_orientation','layout_resolution','designer_guides','fps','quality','performance_mode') if k in c}}
def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()

class DraftJournal:
    """Never save to settings.json or send to LCD. A recovered design is a draft."""
    def __init__(self,root):
        self.path=Path(root)/'draft-recovery.json';self.baseline=None;self.last=None;self.baseline_state=None
    def pending(self):
        d=read_json(self.path,{}) or {};design=d.get('design')
        return design if isinstance(design,dict) and isinstance(design.get('layers'),list) else None
    def start(self,c):
        self.baseline_state=editor_state(c);self.baseline=fingerprint(self.baseline_state);self.last=self.baseline
    def commit(self,c):
        self.start(c)
        try:self.path.unlink(missing_ok=True)
        except OSError:pass
    def accept_external(self,c,keys):
        if self.baseline_state is None:return
        for k in keys:
            if k in c:self.baseline_state[k]=copy.deepcopy(c[k])
        self.baseline=fingerprint(self.baseline_state)
        self.poll(c)
    def poll(self,c):
        state=editor_state(c);key=fingerprint(state)
        if key==self.baseline:
            if self.last!=key:
                try:self.path.unlink(missing_ok=True)
                except OSError:return False
                self.last=key
            return True
        if key==self.last:return True
        if safe_json(self.path,dict(updated=time.time(),design=state)):
            self.last=key;return True
        return False

def restore_editor(c,state):
    """Preserve the Designer list object's identity; do not merge automation settings."""
    layers=c.setdefault('layers',[])
    layers[:]=copy.deepcopy(state.get('layers',[]))
    for key in ('preset_name','preset_key','axis_variants','designer_guides'):
        if key not in state:c.pop(key,None)
    for key,value in state.items():
        if key!='layers':c[key]=copy.deepcopy(value)

def workspace(root):return read_json(Path(root)/'workspace-prefs.json',{}) or {}
def save_workspace(root,value):return safe_json(Path(root)/'workspace-prefs.json',value)
