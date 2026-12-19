"""Read-only sensor discovery and portable system metrics."""
import math,re,time
SYSTEM_UNITS={'RAM usage':'%','RAM used':'GB','RAM available':'GB','CPU frequency':'MHz','System disk usage':'%','System disk free':'GB','Network upload':'KB/s','Network download':'KB/s','System uptime':'s','CPU power':'W','GPU power':'W','GPU frequency':'MHz','GPU hotspot':'°C','GPU VRAM usage':'%','GPU VRAM used':'MB','CPU voltage':'V','GPU fan speed':'RPM'}
SYSTEM_UNITS.update({'RAM total':'GB','CPU threads':'','Processes':'','Storage read':'KB/s','Storage write':'KB/s','Battery charge':'%','Battery remaining':'s','Frame rate':'FPS','Frame time':'ms','Frame time P95':'ms','Weather temperature':'°C','Weather feels like':'°C','Weather humidity':'%','Weather wind':'km/h','Weather precipitation':'mm','System uptime hours':'h'})
BASE_UNITS={'CPU temperature':'°C','CPU load':'%','GPU temperature':'°C','GPU load':'%'}
def infer_unit(key):
    if key in BASE_UNITS:return BASE_UNITS[key]
    if key in SYSTEM_UNITS:return SYSTEM_UNITS[key]
    if key.startswith('CPU thread '):return '%'
    if key.startswith('Storage '):return '%' if key.endswith(' usage') else 'GB' if key.endswith((' free',' total')) else 'KB/s'
    if key.startswith('Network '):return 'KB/s'
    for part,unit in [('temperature','°C'),('load','%'),('control','%'),('clock','MHz'),('fan','RPM'),('power','W'),('voltage','V'),('throughput','KB/s'),('smalldata','MB'),('data','GB'),('factor',''),('frequency','MHz')]:
        if '/'+part+'/' in key.lower():return unit
    return ''
def suggested_range(key,unit):
    return {'°C':(0,100),'%':(0,100),'MHz':(0,6000),'W':(0,300),'RPM':(0,4000),'V':(0,15),'GB':(0,64),'MB':(0,16384),'KB/s':(0,10000),'s':(0,86400),'h':(0,24),'FPS':(0,240),'ms':(0,50),'km/h':(0,100),'mm':(0,10)}.get(unit,(0,100))
def parse_lhm(data):
    """Keep every original sensor key. Bind common aliases to one CPU and one
    GPU hardware group rather than mixing readings from integrated/discrete GPUs.
    Recognize familiar vendor/model labels and LHM hardware IDs. Unrecognized
    hardware still exposes raw sensors; missing readings remain absent.
    """
    readings={};units={};meta={};groups={}
    def hardware(n,low):
        ident=str(n.get('HardwareId') or n.get('Identifier') or '').lower()
        if re.match(r'^/(gpu-amd|gpu-nvidia|gpu-intel)/\d+$',ident):return 'gpu'
        if re.match(r'^/(amdcpu|intelcpu)/\d+$',ident):return 'cpu'
        if re.search(r'\b(geforce|radeon|quadro|rtx|gtx|intel\(r\) arc|intel arc|iris xe|uhd graphics|hd graphics)\b',low):return 'gpu'
        if re.search(r'\b(ryzen|threadripper|epyc|athlon|xeon|pentium|celeron)\b',low) or ('intel' in low and re.search(r'\bcore\b',low)):return 'cpu'
        return None
    def group(kind,trail,name):
        key=(kind,trail)
        if key not in groups:groups[key]={'kind':kind,'name':name,'path':trail,'values':{},'ranks':{}}
        return groups[key]
    def put(g,key,value,rank=0):
        if rank>=g['ranks'].get(key,-1):g['values'][key]=value;g['ranks'][key]=rank
    def walk(n,g=None,trail=''):
        if not isinstance(n,dict):return
        name=str(n.get('Text',''));low=name.lower();sid=n.get('SensorId') or '';trail=trail+'/'+name
        # Identify hardware only on container nodes, not sensor leaf labels.
        children=n.get('Children') or []
        if children:
            kind=hardware(n,low)
            if kind:g=group(kind,trail,name)
        v=n.get('Value','');m=re.match(r'^\s*([-+]?\d+(?:[.,]\d+)?)\s*(.*)$',str(v))
        if m:
            num=float(m.group(1).replace(',','.'));unit=m.group(2);key=str(sid or trail)+' | '+name
            if math.isfinite(num) and not (g and g['kind'] in ('cpu','gpu') and unit=='°C' and num<=0):
                readings[key]=num;units[key]=unit;meta[key]=trail
                if g and g['kind']=='cpu':
                    if unit=='°C':
                        if 'tctl' in low or 'tdie' in low:put(g,'CPU temperature',num,3)
                        elif low=='cpu package':put(g,'CPU temperature',num,2)
                        elif low in ('core max','cpu core max'):put(g,'CPU temperature',num,1)
                    if low in ('cpu total','total cpu') and unit=='%':put(g,'CPU load',num)
                    if low in ('package','cpu package') and unit=='W' and num>0:put(g,'CPU power',num)
                    if low=='cores (average)' and unit=='MHz' and num>0:put(g,'CPU frequency',num)
                if g and g['kind']=='gpu':
                    if low in ('gpu core','gpu temperature') and unit=='°C':put(g,'GPU temperature',num)
                    if low in ('gpu core','gpu total','gpu 3d') and unit=='%':put(g,'GPU load',num,2 if low in ('gpu core','gpu total') else 1)
                    if ('hot spot' in low or 'hotspot' in low) and unit=='°C':put(g,'GPU hotspot',num)
                    if low in ('gpu core','gpu clock') and unit=='MHz':put(g,'GPU frequency',num)
                    if low in ('gpu power','gpu package','gpu total board power') and unit=='W':put(g,'GPU power',num)
                    if low=='gpu memory' and unit=='%':put(g,'GPU VRAM usage',num)
                    if low=='gpu memory used' and unit=='MB':put(g,'GPU VRAM used',num)
                    if low=='gpu memory total' and unit=='MB':put(g,'_VRAM total',num)
                    if 'fan' in low and unit=='RPM':put(g,'GPU fan speed',num)
        for child in children:walk(child,g,trail)
    walk(data)
    def gpu_priority(g):
        name=g['name'].lower()
        # Preserve the existing TowerLCD user's RX 7600 selection. Otherwise
        # prefer a named discrete adapter over generic integrated graphics.
        return (3 if 'radeon' in name and '7600' in name else 2 if re.search(r'\b(geforce|quadro|rtx|gtx|radeon rx|intel arc|intel\(r\) arc)\b',name) else 1,
                bool('GPU temperature' in g['values']))
    for kind in ('cpu','gpu'):
        candidates=[g for g in groups.values() if g['kind']==kind and g['values']]
        if not candidates:continue
        g=max(candidates,key=gpu_priority if kind=='gpu' else lambda q:bool('CPU temperature' in q['values']))
        aliases=dict(g['values']);total=aliases.pop('_VRAM total',None)
        if total and 'GPU VRAM used' in aliases:aliases['GPU VRAM usage']=100*aliases['GPU VRAM used']/total
        readings.update(aliases);units.update({k:infer_unit(k) for k in aliases});meta.update({k:g['path'] for k in aliases})
    return readings,units,meta

def system_metrics(psutil,previous=None):
    import os
    vals={'CPU load':psutil.cpu_percent(None)}
    for k in ('RAM usage','RAM used','RAM available','CPU frequency','System disk usage','System disk free','Network upload','Network download','System uptime'):vals[k]=None
    def safe(fn):
        try:fn()
        except (OSError,RuntimeError,AttributeError,ValueError):pass
    def mem():
        m=psutil.virtual_memory();vals.update({'RAM usage':m.percent,'RAM used':(m.total-m.available)/2**30,'RAM available':m.available/2**30})
    def freq():
        f=psutil.cpu_freq();vals['CPU frequency']=f.current if f else None
    def disk():
        d=psutil.disk_usage(os.environ.get('SystemDrive','C:')+'\\' if os.name=='nt' else '/');vals.update({'System disk usage':d.percent,'System disk free':d.free/2**30})
    safe(mem);safe(freq);safe(disk);safe(lambda:vals.update({'System uptime':max(0,time.time()-psutil.boot_time())}))
    safe(lambda:vals.update({'RAM total':psutil.virtual_memory().total/2**30,'CPU threads':psutil.cpu_count(),'Processes':len(psutil.pids())}))
    safe(lambda:vals.update({'System uptime hours':max(0,time.time()-psutil.boot_time())/3600}))
    safe(lambda:vals.update({f'CPU thread {i+1} load':n for i,n in enumerate(psutil.cpu_percent(None,percpu=True))}))
    def volumes():
        for part in psutil.disk_partitions(all=False):
            if 'remote' in part.opts.lower() or part.mountpoint.startswith('\\\\'):continue
            try:
                d=psutil.disk_usage(part.mountpoint);name='Storage '+part.mountpoint.rstrip('\\/')
                vals.update({name+' usage':d.percent,name+' free':d.free/2**30,name+' total':d.total/2**30})
            except (OSError,ValueError):pass
    safe(volumes)
    def battery():
        b=psutil.sensors_battery()
        if b:
            vals['Battery charge']=b.percent;vals['Battery remaining']=b.secsleft if b.secsleft>=0 else None
    safe(battery)
    now=time.monotonic();current={'time':now}
    prev=previous if isinstance(previous,dict) else {}
    dt=now-prev.get('time',now)
    def rates(key,counters,fields,names):
        current[key]=tuple(getattr(counters,f) for f in fields)
        old=prev.get(key)
        for i,n in enumerate(names):vals[n]=max(0,current[key][i]-old[i])/dt/1024 if old and dt>0 else None
    def network():
        rates('network',psutil.net_io_counters(),('bytes_sent','bytes_recv'),('Network upload','Network download'))
        for name,n in psutil.net_io_counters(pernic=True).items():rates('net:'+name,n,('bytes_sent','bytes_recv'),('Network '+name+' upload','Network '+name+' download'))
    def storage():
        rates('disk',psutil.disk_io_counters(),('read_bytes','write_bytes'),('Storage read','Storage write'))
    safe(network);safe(storage)
    return vals,current

