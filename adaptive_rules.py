"""Deterministic, local priority and schedule rules. Higher integer wins."""
from datetime import datetime
import uuid, ntpath, math
KINDS=('Foreground application','Running application','Time range','CPU temperature','GPU temperature')
def new_rule():
    return dict(id=uuid.uuid4().hex,name='New rule',kind=KINDS[0],target='Gaming',match='',start='18:00',end='23:00',days=list(range(7)),threshold=80,hysteresis=5,priority=50,enabled=True,interrupt_music=False)
def names(cfg):
    return list(dict.fromkeys(list(cfg.get('custom_profiles',[]))+[str(r.get('target','')) for r in cfg.get('rules',[]) if r.get('target')]))
def exe(s):
    return ntpath.basename(str(s or '').strip().strip(chr(34))).casefold()
def apps(s):return {exe(v) for v in str(s or '').replace(';',',').split(',') if exe(v)}
def minutes(s):
    try:h,m=map(int,str(s).split(':'));return max(0,min(1439,h*60+m))
    except (TypeError,ValueError):return 0
def match(rule,foreground,running,readings,now,latched):
    k=rule.get('kind')
    if k=='Foreground application':return exe(foreground) in apps(rule.get('match',''))
    if k=='Running application':return bool(apps(rule.get('match',''))&running)
    if k=='Time range':
        a,b=minutes(rule.get('start','00:00')),minutes(rule.get('end','00:00'));t=now.hour*60+now.minute;days=rule.get('days',list(range(7)))
        if a==b:return now.weekday() in days
        if a<b:return now.weekday() in days and a<=t<b
        return (now.weekday() in days and t>=a) or ((now.weekday()-1)%7 in days and t<b)
    if k in ('CPU temperature','GPU temperature'):
        val=readings.get(k)
        if val is None:return False
        try:return math.isfinite(float(val)) and float(val)>=float(rule.get('threshold',80))-(float(rule.get('hysteresis',5)) if latched else 0)
        except (ValueError,TypeError):return False
    return False
def evaluate(cfg,foreground='',running=(),readings=None,now=None,latched=None):
    """Return winner, thermal latches, per-rule diagnostics. A broken rule never blocks others."""
    now=now or datetime.now().astimezone();readings=readings or {};latched=latched or {};running={exe(v) for v in running};new={};matches=[];details=[]
    for i,r in enumerate(cfg.get('rules') or []):
        if not isinstance(r,dict):continue
        ident=r.get('id',str(i));detail=dict(id=ident,name=r.get('name','Unnamed'),kind=r.get('kind',''),target=r.get('target',''),priority=r.get('priority',50),matched=False)
        details.append(detail)
        if not cfg.get('enabled'):detail['reason']='Automation disabled';continue
        if not r.get('enabled',True) or not r.get('target'):detail['reason']='Rule disabled / missing target';continue
        try:
            priority=int(r.get('priority',50));ok=match(r,foreground,running,readings,now,latched.get(ident,False));new[ident]=ok
            detail['matched']=bool(ok)
            detail['reason']='Matched' if ok else 'Condition not met'
            if r.get('kind') in ('CPU temperature','GPU temperature'):
                detail['reading']=readings.get(r['kind'])
                if detail['reading'] is None:detail['reason']='Sensor unavailable'
            if ok:matches.append((priority,-i,r))
        except (ValueError,TypeError,AttributeError,KeyError) as exc:
            detail['reason']='Invalid rule: '+str(exc)[:100]
    winner=max(matches,key=lambda v:v[:2])[2] if matches else None
    return winner,new,details

def choose(cfg,foreground='',running=(),readings=None,now=None,latched=None):
    winner,new,_=evaluate(cfg,foreground,running,readings,now,latched)
    return winner,new
