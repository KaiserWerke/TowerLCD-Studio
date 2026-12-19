"""Local profile selection. No hardware writes; no modification of the manual layout."""
import copy, json, os, time, threading, ctypes, logging
from pathlib import Path
from functools import lru_cache

NAMES=('Desktop','Gaming','Photo editing','Cinema','Idle')
from media_pipeline import MEDIA_KEYS,settings
import adaptive_rules as ar
DESIGN_KEYS=('mode','media','background','layers','preset_name','preset_key','layout_axis','layout_resolution','axis_variants','music_background_role','music_accent')+MEDIA_KEYS
DEFAULT_APPS={'Gaming':'Wow.exe, WowClassic.exe, WowClassicT.exe, eldenring.exe, Cyberpunk2077.exe, cs2.exe, valorant-win64-shipping.exe, Hollow Knight Silksong.exe, Hollow Knight.exe, BG3.exe, bg3_dx11.exe, Overwatch.exe, FortniteClient-Win64-Shipping.exe, MonsterHunterWilds.exe, Hades2.exe, FFXIV_DX11.exe','Photo editing':'Lightroom.exe, Photoshop.exe, LightroomClassic.exe, CaptureOne.exe, darktable.exe, RawTherapee.exe, AffinityPhoto2.exe, LightCraft.exe, AffinityPhoto.exe, GIMP.exe, gimp-3.0.exe, Krita.exe, RawTherapee.exe','Cinema':'vlc.exe, mpv.exe, mpc-hc64.exe, mpc-be64.exe, Netflix.exe, DisneyPlus.exe, Crunchyroll.exe, AmazonPrimeVideo.exe'}

DEFAULT_BROWSERS='chrome.exe, msedge.exe, firefox.exe, brave.exe, opera.exe, opera_gx.exe, vivaldi.exe, arc.exe, zen.exe, msedgewebview2.exe'
DEFAULT_TITLES='Netflix, Crunchyroll, Prime Video, Paramount+, Paramount Plus, Disney+, Disney Plus, Hulu, HBO Max, Peacock, Apple TV+'

def atomic_write(path,value):
    from sentinel_runtime import atomic_json
    atomic_json(path,value)

def read_json(path,default):
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):return default

def default_config():
    return dict(enabled=False,idle_minutes=5,hold_seconds=4,cinema_browsers=DEFAULT_BROWSERS,cinema_titles=DEFAULT_TITLES,apps=DEFAULT_APPS.copy(),designs={},use_manual_desktop=True,custom_profiles=[],rules=[],overrides={})

def read_config(root,data=None):
    c=default_config();v=read_json(root/'profiles.json',{}) if data is None else copy.deepcopy(data)
    if isinstance(v,dict):c.update(v)
    c['apps']={**DEFAULT_APPS,**(c.get('apps') or {})}
    c['apps'].pop('Streaming',None)
    c.pop('obs_mode',None);c.pop('obs_password',None)
    if 'Streaming' in c.get('designs',{}):
        c['designs'].setdefault('Cinema',c['designs'].pop('Streaming'))
    return c

def capture(c):return {**settings(c),**{k:copy.deepcopy(c[k]) for k in DESIGN_KEYS if k in c}}

def appnames(value):return {x.strip().lower() for x in str(value).replace(';',',').split(',') if x.strip()}

def cinema_match(c,foreground,title):
    foreground=foreground.casefold();title=title.casefold()
    if foreground in appnames(c.get('apps',{}).get('Cinema','')):return 'Media player'
    if foreground!='applicationframehost.exe' and foreground not in appnames(c.get('cinema_browsers',DEFAULT_BROWSERS)):return ''
    for keyword in str(c.get('cinema_titles',DEFAULT_TITLES)).replace(';',',').split(','):
        keyword=keyword.strip()
        if keyword and keyword.casefold() in title:return keyword
    return ''

def select_profile(c,foreground='',idle_seconds=0,title=''):
    if not c.get('enabled'):return 'Manual'
    foreground=foreground.lower();apps=c.get('apps',{})
    if cinema_match(c,foreground,title):return 'Cinema'
    for name in ('Gaming','Photo editing'):
        if foreground and foreground in appnames(apps.get(name,'')):return name
    if idle_seconds>=max(1,int(c.get('idle_minutes',5)))*60:return 'Idle'
    return 'Desktop'

def windows_activity(psutil):
    if os.name!='nt':return '',0,''
    from ctypes import wintypes
    class LASTINPUTINFO(ctypes.Structure):_fields_=[('cbSize',wintypes.UINT),('dwTime',wintypes.DWORD)]
    u=ctypes.windll.user32;k=ctypes.windll.kernel32;u.GetForegroundWindow.restype=wintypes.HWND;u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)];u.GetWindowThreadProcessId.restype=wintypes.DWORD;u.GetLastInputInfo.argtypes=[ctypes.POINTER(LASTINPUTINFO)];u.GetLastInputInfo.restype=wintypes.BOOL;k.GetTickCount.restype=wintypes.DWORD
    u.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int];u.GetWindowTextW.restype=ctypes.c_int
    hwnd=u.GetForegroundWindow();pid=wintypes.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid));name='';buf=ctypes.create_unicode_buffer(2048);u.GetWindowTextW(hwnd,buf,len(buf))
    try:name=psutil.Process(pid.value).name()
    except (psutil.Error,OSError):pass
    info=LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO),0);idle=((k.GetTickCount()-info.dwTime)&0xffffffff)/1000 if u.GetLastInputInfo(ctypes.byref(info)) else 0
    return name,idle,buf.value

def default_design(name):
    from designer_render import layer
    bg='#10151e';ls=[]
    def text(s,x,y,w,h=15,size=11,color='#a8bacd'):
        ls.append(layer('Text',name=s,text=s,x=x,y=y,w=w,h=h,size=size,color=color))
    def val(key,x,y,w,h=36,size=26,color='#f2f5fa',decimals=0):
        ls.append(layer('Value',name=key,sensor=key,x=x,y=y,w=w,h=h,size=size,color=color,decimals=decimals))
    def bar(key,x,y,w,h=7,color='#75c9e7',maximum=100,kind='Segments'):
        ls.append(layer(kind,name=key+' graph',sensor=key,x=x,y=y,w=w,h=h,color=color,maximum=maximum,track='#263344',segments=24))
    if name=='Idle':
        bg='#080b11';text('{time}',24,22,300,63,48,'#9caec5');text('{date}',28,89,290,25,16);text('IDLE',370,22,92,18,12);val('CPU temperature',370,52,98,39,24,'#9caec5')
    elif name=='Gaming':
        text('GAMING / GPU',12,8,260,18,13,'#76e0bb');val('GPU load',12,29,195,62,49,'#76e0bb');bar('GPU load',12,93,220,25,'#76e0bb',kind='Tachometer');text('GPU TEMP',253,9,105);val('GPU temperature',253,26,105,35,25);text('CPU TEMP',369,9,105);val('CPU temperature',369,26,105,35,25);text('VRAM',253,73,105);val('GPU VRAM usage',253,89,105,28,20);text('CPU LOAD',369,73,105);val('CPU load',369,89,105,28,20)
    elif name=='Photo editing':
        text('CREATIVE WORKSTATION',12,8,450,19,13,'#e4bb89')
        for i,(label,key) in enumerate([('RAM','RAM usage'),('VRAM','GPU VRAM usage'),('CPU','CPU load')]):
            x=12+156*i;text(label,x,34,140);val(key,x,53,140,39,32,'#e4bb89');bar(key,x,101,138,10,'#e4bb89')
    elif name=='Cinema':
        bg='#08090e';text('C I N E M A',18,10,444,20,13,'#b3a8bf');text('{time}',95,32,290,64,46,'#d5cde3');text('CPU',16,99,45,16,10,'#818392');val('CPU temperature',61,96,76,22,16,'#a8acb9');text('GPU',350,99,45,16,10,'#818392');val('GPU temperature',397,96,72,22,16,'#a8acb9')
    else:
        text('{time}',12,12,230,64,42,'#c5d8ec');text('{date}',16,83,220,25,15);text('CPU',257,16,100);val('CPU temperature',257,34,105,45,30);text('GPU',369,16,100);val('GPU temperature',369,34,105,45,30);text('RAM',257,94,60);val('RAM usage',316,90,148,30,22)
    return dict(mode='Dashboard',background=bg,layers=ls,media='')

@lru_cache(maxsize=5)
def _default_cached(name):return default_design(name)

def effective(base,c,name):
    if name=='Manual':return base.copy()
    if name=='Desktop' and c.get('use_manual_desktop',True):result=base.copy()
    else:
        design=c.get('designs',{}).get(name) or _default_cached(name)
        result={**base,**settings(design),**design,'layout_axis':design.get('layout_axis','Landscape'),'layout_resolution':design.get('layout_resolution'),'axis_variants':design.get('axis_variants',{}),'lcd_orientation':base.get('lcd_orientation','Landscape (0°)')}
        if result.get('mode')!='Dashboard' and not Path(result.get('media','')).is_file():result={**base,**settings({}),**_default_cached(name),'layout_axis':'Landscape','layout_resolution':None,'axis_variants':{}}
    if not (name=='Desktop' and c.get('use_manual_desktop',True)):
        result['preset_name']=(c.get('designs',{}).get(name) or {}).get('preset_name') or name
    override=c.get('overrides',{}).get(name,{})
    if override.get('fps'):
        result['fps']=max(2,min(12,int(override['fps'])));result['profile_fps_override']=True
    else:result.pop('profile_fps_override',None)
    if override.get('brightness') is not None:result['display_brightness']=max(0,min(100,int(override['brightness'])))
    return result

class Runtime:
    def __init__(self,root,psutil):
        self.root=root;self.psutil=psutil;self.music_since=None;self.latest_readings={};self.rule=None;self.actual={};self.state=('Manual',default_config());self.stop=threading.Event();self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def run(self):
        from velocity_runtime import ConfigReader
        import sentinel_runtime
        reader=ConfigReader(self.root/'profiles.json',interval=0);previous=None;c=default_config()
        current='Manual';pending=None;since=0;last_status=None;latches={};current_rule=None;pending_rule_id=None
        last_write=0;fg='';idle=0;title=''
        while not self.stop.is_set():
            errors=[]
            try:
                raw=reader.read()
                if raw is not previous:c=read_config(self.root,raw);previous=raw;latches={}
            except Exception as e:errors.append('Profile configuration: '+str(e)[:160])
            # Time and thermal evaluation must not depend on foreground or process APIs.
            try:fg,idle,title=windows_activity(self.psutil)
            except Exception as e:fg,idle,title='',0,'';errors.append('Foreground detection: '+str(e)[:120])
            running=[]
            if c.get('enabled') and any(isinstance(r,dict) and r.get('enabled',True) and r.get('kind')=='Running application' for r in c.get('rules',[])):
                try:running=[p.info.get('name') or '' for p in self.psutil.process_iter(['name'],ad_value='')]
                except Exception as e:errors.append('Running apps: '+str(e)[:120])
            try:
                now=time.monotonic()
                winner,latches,details=ar.evaluate(c,fg,running,self.latest_readings,latched=latches)
                candidate=winner['target'] if winner else select_profile(c,fg,idle,title);rid=winner.get('id') if winner else None
                if candidate!=pending or rid!=pending_rule_id:pending=candidate;pending_rule_id=rid;since=now
                if candidate=='Manual' or current=='Manual' or now-since>=max(0,int(c.get('hold_seconds',4))):current=candidate;current_rule=winner
                self.rule=current_rule;self.state=(current,c)
                status=dict(profile=current,foreground=fg,idle_seconds=int(idle),cinema=cinema_match(c,fg,title) if c.get('enabled') else '',rule=current_rule.get('name','') if current_rule else '',enabled=bool(c.get('enabled')),pending=candidate,rule_checks=details,readings={k:self.latest_readings.get(k) for k in ('CPU temperature','GPU temperature')},actual=getattr(self,'actual',{}),errors=errors,local_time=time.strftime('%H:%M'))
            except Exception as e:
                logging.exception('Profile evaluation failed; retaining previous valid profile')
                status=dict(profile=current,enabled=bool(c.get('enabled')),foreground=fg,pending=pending or '',errors=errors+['Rule evaluation: '+str(e)[:160]])
            # Status-file contention or a viewer must never reset the active profile.
            if status!=last_status or time.monotonic()-last_write>=2:
                if sentinel_runtime.safe_json(self.root/'profile-status.json',{**status,'updated':time.time()}):last_status=status;last_write=time.monotonic()
            self.stop.wait(.5)
    def needs_thermal(self):
        c=self.state[1];return c.get('enabled') and any(isinstance(r,dict) and r.get('enabled',True) and r.get('kind') in ('CPU temperature','GPU temperature') for r in c.get('rules',[]))
    def resolve(self,base,track=None,readings=None):
        from playlist import Playlist
        from nexus_music import scene_for
        if not hasattr(self,'playlist'):self.playlist=Playlist()
        now=time.monotonic();name,c=self.state
        if readings is not None:self.latest_readings=readings
        activity=effective(base,c,name)
        music=scene_for(activity,track or {},name) if not (getattr(self,'rule',None) and self.rule.get('interrupt_music')) else None
        if music is not None:
            from velocity_runtime import effective_playback
            self.actual=dict(profile='Music',fps=effective_playback(music,'Music').get('fps'),brightness=music.get('display_brightness',100),reason='Automatic music has priority')
            if self.music_since is None:self.music_since=now
            return ('Spotify' if not music['music_track'].get('player') or music['music_track']['player']=='Spotify' else 'Music · '+music['music_track']['player']),music
        if self.music_since is not None:
            if self.playlist.deadline is not None:self.playlist.deadline+=now-self.music_since
            self.music_since=None
        resolved,scene=self.playlist.resolve(base,name,activity,now)
        from velocity_runtime import effective_playback
        self.actual=dict(profile=resolved,fps=effective_playback(scene,resolved).get('fps'),brightness=scene.get('display_brightness',100),reason='')
        return resolved,scene
    def close(self):self.stop.set();self.thread.join(timeout=2)
