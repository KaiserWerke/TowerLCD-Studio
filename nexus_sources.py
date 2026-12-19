"""Optional PresentMon CSV tail and opt-in open-meteo current conditions.
No external capture process is installed or control performed by the app."""
import csv,math,time,threading,json,urllib.request,urllib.parse
from pathlib import Path
from collections import defaultdict,deque
from sentinel_runtime import read_json,safe_json

FRAME_KEYS=('Frame rate','Frame time','Frame time P95')
WEATHER_FIELDS={'temperature_2m':'Weather temperature','apparent_temperature':'Weather feels like','relative_humidity_2m':'Weather humidity','wind_speed_10m':'Weather wind','precipitation':'Weather precipitation'}
CONFIG='nexus-sources.json'

def frame_values(values):
    mean=sum(values)/len(values);s=sorted(values)
    return dict(zip(FRAME_KEYS,(1000/mean,mean,s[math.ceil(len(s)*.95)-1])))

class FrameTail:
    def __init__(self):self.reset()
    def reset(self):self.key=None;self.offset=0;self.header=None;self.groups={};self.last=0;self.app='';self.identity=None
    def sample(self,path,app):
        if not path or not app:return {},'Select a live CSV and game executable.'
        p=Path(path);key=(path,app.casefold());now=time.time()
        try:
            st=p.stat();identity=st.st_ino
            if key!=self.key or st.st_size<self.offset or self.identity!=identity:
                self.reset();self.key=key;self.identity=identity
            if now-self.last>4:self.groups={}
            if self.header is None and now-st.st_mtime>5:
                # Open a stale capture at EOF; only newly appended frames can become live.
                with p.open('rb') as f:
                    self.header=next(csv.reader([f.readline(65536).decode('utf-8-sig',errors='replace').strip()]));self.offset=st.st_size
                return {},'Waiting for live capture (CSV is not updating).'
            with p.open('rb') as f:
                if self.header is None:
                    self.header=next(csv.reader([f.readline(65536).decode('utf-8-sig',errors='replace').strip()]))
                    self.offset=f.tell()
                column=next((n for n in ('MsBetweenPresents','CPUFrameTime') if n in self.header),None)
                if not column or 'Application' not in self.header:raise ValueError('PresentMon CSV must include Application and MsBetweenPresents or CPUFrameTime.')
                if st.st_size-self.offset>262144:
                    f.seek(max(self.offset,st.st_size-262144));f.readline();self.offset=f.tell();self.groups={}
                f.seek(self.offset);raw=f.read(262144);end=raw.rfind(b'\n')+1
                if end:
                    self.offset+=end
                    groups=defaultdict(list)
                    for row in csv.DictReader(raw[:end].decode('utf-8',errors='replace').splitlines(),fieldnames=self.header):
                        if str(row.get('Application','')).casefold()!=app.casefold():continue
                        try:
                            value=float(row[column])
                            if not math.isfinite(value) or not 0<value<=10000:continue
                        except (ValueError,TypeError,KeyError):continue
                        group=(row.get('ProcessID'),row.get('SwapChainAddress'));groups[group].append(value)
                    if groups:
                        self.last=now
                        self.groups={g:deque((list(self.groups.get(g,[]))+v)[-120:],maxlen=120) for g,v in groups.items()}
                        self.app=app
            if now-self.last>4 or not self.groups:
                self.groups={};return {},'Waiting for frames from '+app
            values=max(self.groups.values(),key=len)
            if len(values)<2:return {},'Collecting frames…'
            return frame_values(values),'Live · '+self.app+' · '+column
        except (OSError,ValueError,StopIteration) as e:return {},str(e)[:160]

def weather(lat,lon):
    lat=float(lat);lon=float(lon)
    if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError('Invalid latitude or longitude.')
    params=urllib.parse.urlencode(dict(latitude=lat,longitude=lon,current=','.join(WEATHER_FIELDS),temperature_unit='celsius',wind_speed_unit='kmh'))
    with urllib.request.urlopen('https://api.open-meteo.com/v1/forecast?'+params,timeout=8) as response:
        data=json.load(response)['current']
    return {name:float(data[k]) for k,name in WEATHER_FIELDS.items() if data.get(k) is not None}

class Sources:
    def __init__(self,root):
        self.root=Path(root);self.stop=threading.Event()
        self.threads=[threading.Thread(target=fn,daemon=True) for fn in (self.frames,self.weather)]
        for t in self.threads:t.start()
    def frames(self):
        tail=FrameTail()
        while not self.stop.is_set():
            c=read_json(self.root/CONFIG,{}) or {}
            readings,status=tail.sample(str(c.get('frame_csv','')),str(c.get('frame_app','')))
            safe_json(self.root/'frame-status.json',dict(readings=readings,state=status,updated=time.time()))
            self.stop.wait(1)
    def weather(self):
        old=None;next_time=0
        while not self.stop.is_set():
            c=read_json(self.root/CONFIG,{}) or {}
            key=(bool(c.get('weather_enabled')),c.get('weather_lat'),c.get('weather_lon'))
            now=time.monotonic()
            if key!=old or now>=next_time:
                old=key;next_time=now+900
                vals={};state='Weather disabled'
                if key[0]:
                    try:vals=weather(*key[1:]);state='Current conditions · Open-Meteo'
                    except Exception as e:state='Weather unavailable · '+str(e)[:130];next_time=now+120
                safe_json(self.root/'weather-status.json',dict(readings=vals,state=state,updated=time.time()))
            self.stop.wait(2)
    def close(self):self.stop.set()

def readings_from_sources(root):
    values={k:None for k in FRAME_KEYS+tuple(WEATHER_FIELDS.values())}
    for file,ttl in [('frame-status.json',5),('weather-status.json',1200)]:
        data=read_json(Path(root)/file,{}) or {}
        if time.time()-data.get('updated',0)<ttl:values.update(data.get('readings',{}))
    return values
