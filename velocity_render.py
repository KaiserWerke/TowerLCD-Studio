"""Content-aware rendering. Cache only context-independent layer surfaces."""
import copy
import io
from collections import OrderedDict
from pathlib import Path
from datetime import datetime
from PIL import Image
from display_orientation import canvas_size,usb_image,orientation
from designer_render import compose, layer, preset, SIZE
import music_widgets as mw
import spectrum as sp
from designer_effects import file_identity,resolve_artwork
from clock_render import CLOCK_KINDS, formatted, local_time, get_zone, fraction

# Glass samples the rendered layers underneath it, and Media window samples the
# input image. Neither surface can be reused independently of those pixels.
CONTEXTUAL={'Glass','Media window'}
STATIC={'Text','Glass','Shape','Media window','Ornament','Polygon','Rule','Image'}|set(mw.KINDS)|set(sp.KINDS)
NO_HISTORY={'Value','Bar','Segments','Ring','Gauge','Crystal','Hex cells','Slanted segments','Radial segments','Liquid','Matrix','Dual ring','Analog meter','Tachometer','Vertical bar','Dot field','Twin arc','Image states'}
SCENE_KEYS=('display_size','layout_resolution','layout_policy','lcd_orientation','layout_axis','mode','background','layers','brightness','contrast','saturation','media_matte','display_brightness')
MAX_SURFACE_BYTES=8*1024*1024
NATIVE_JPEG_CACHE_BYTES=16*1024*1024

def normalized_layers(c):
    if c.get('mode')=='Media':return []
    return [layer(**l) for l in (c['layers'] if 'layers' in c else preset())]

def needs_sensors(c):
    return any(l['visible'] and (l['reactive'] or l['kind'] not in STATIC|set(CLOCK_KINDS))
               for l in normalized_layers(c))

def needs_subsecond_ticks(c):
    return any(l['visible'] and (l['kind']=='Time progress' or (l['kind']=='Clock text' and '%f' in l['clock_format'])) for l in normalized_layers(c))

def clock_key(l,now):
    zone=l['clock_zone'];dt=local_time(now,zone);k=l['kind']
    if zone!='Local' and get_zone(zone) is None:return None
    if k=='Clock text':return formatted(dt,l['clock_format'],l['clock_caps'])
    if k=='Calendar':return dt.date()
    if k=='Clock dial':return (dt.hour,dt.minute,dt.second)
    if k=='Binary clock':return (dt.hour,dt.minute,dt.second if l['clock_seconds'] else 0)
    # Time progress can move between seconds. Cache discrete representations only
    # when their exact painted pixels are known to be unchanged.
    f=fraction(dt,l['clock_period']);w=max(1,int(l['w']));h=max(1,int(l['h']));kind=l['clock_progress']
    if kind in ('Ticks','Dots'):
        n=max(1,min(l['segments'],w));return tuple((i+1)/n<=f for i in range(n))
    if kind=='Vertical':return (f>0,int(h*f))
    if kind=='Bar':return (f>0,int(w*f))
    return f

def state_key(l,readings,history,units,now,music=None,audio=None):
    if not l['visible']:return None
    k=l['kind'];sensor=l['sensor'];key=[]
    if k in sp.KINDS:key.append(sp.dependency(l,audio))
    if k in mw.KINDS:key.append(mw.dependency(l,music or {}))
    if k in CLOCK_KINDS:key.append(clock_key(l,now))
    if k=='Text':
        key.append(l['text'].replace('{time}',now.strftime('%H:%M')).replace('{date}',now.strftime('%a %d %b')))
    if l['reactive'] or k not in STATIC|set(CLOCK_KINDS):key.append(readings.get(sensor))
    if l['layer_mask']=='Image':key.append(file_identity(l['mask_image']))
    if k=='Image':key.append(file_identity(l['image_path']))
    if k=='Twin arc':key.append(readings.get(l['sensor2']))
    if k=='Value':key.append(units.get(sensor))
    if k=='Image states':
        # Custom external artwork can change on disk without a sensor change.
        paths=[p.strip() for p in l['images'].split('|') if p.strip()]
        v=readings.get(sensor)
        if paths and v is not None:
            lo=l['minimum'];hi=max(lo+1,l['maximum']);f=max(0,min(1,(v-lo)/(hi-lo)));path=paths[round(f*(len(paths)-1))]
            if not path.startswith('asset:'):
                try:
                    st=Path(path).stat();key.append((st.st_mtime_ns,st.st_size))
                except OSError:key.append(None)
    if (k=='Value' and l['statistic']!='Current') or k not in STATIC|set(CLOCK_KINDS)|NO_HISTORY:
        # Include the actual history window, not just the latest value. Graphs must
        # advance even when a reading stays constant.
        key.append(tuple(history.get(sensor,[])[-max(2,l['history']):]))
    return tuple(key)

class LayerSurfaces:
    """Bounded per-scene cache: at most one surface per layer, never past states."""
    def __init__(self,max_bytes=MAX_SURFACE_BYTES):
        self.max_bytes=max_bytes;self.items={};self.bytes=0;self.hits=0;self.misses=0
    def get(self,index,key):
        item=self.items.get(index)
        if item is not None and item[0]==key:
            self.hits+=1;return item[1]
        self.misses+=1;return None
    def put(self,index,key,image):
        old=self.items.pop(index,None)
        if old:self.bytes-=old[2]
        size=image.width*image.height*4
        if size>self.max_bytes:return
        while self.items and self.bytes+size>self.max_bytes:
            _,(_,_,n)=self.items.popitem();self.bytes-=n
        self.items[index]=(key,image,size);self.bytes+=size

class NativeJpegCache:
    """Exact pixel-keyed JPEG LRU, bounded including retained RGB keys.
    Only used for adaptive 480 × 128 media playback, not telemetry layers.
    No quality changes, frame skipping, hashing collisions or extra USB traffic.
    """
    def __init__(self,limit=NATIVE_JPEG_CACHE_BYTES):
        self.limit=limit;self.items=OrderedDict();self.bytes=0;self.hits=0
    def get(self,key):
        value=self.items.get(key)
        if value is not None:self.items.move_to_end(key);self.hits+=1
        return value
    def put(self,key,data):
        size=len(key[-1])+len(data)+128
        if size>self.limit:return
        old=self.items.pop(key,None)
        if old is not None:self.bytes-=len(key[-1])+len(old)+128
        while self.items and self.bytes+size>self.limit:
            k,v=self.items.popitem(last=False);self.bytes-=len(k[-1])+len(v)+128
        self.items[key]=data;self.bytes+=size
    def clear(self):
        self.items.clear();self.bytes=0

class FrameRenderer:
    """Single-scene full-frame cache plus optional independent layer cache."""
    def __init__(self,adaptive=True,native_media_cache=False):
        self.native_jpegs=NativeJpegCache() if adaptive and native_media_cache else None
        self.cache_native=False;self.loop_cache_enabled=True
        self.adaptive=adaptive;self.scene=None;self.layers=[];self.surfaces=LayerSurfaces()
        self.keys=None;self.source=None;self.image=None;self.pixels=None;self.jpeg=None;self.quality=None
        self.composed=0;self.reused=0;self.encoded=0;self.layer_hits=0;self.layer_misses=0
    def update(self,raw,c,readings=None,history=None,units=None,now=None,music=None,audio=None):
        readings=readings or {};history=history or {};units=units or {};now=now or datetime.now().astimezone()
        music=mw.active_track(music if music is not None else c.get('music_context'));c=resolve_artwork(mw.resolve_colors(c,music))
        scene={k:c.get(k) for k in SCENE_KEYS if k in c}
        flipped=self.scene is not None and orientation(scene)!=orientation(self.scene)
        if scene!=self.scene:
            self.scene=copy.deepcopy(scene);self.layers=normalized_layers(c);self.jpeg=None
            if self.native_jpegs is not None:self.native_jpegs.clear()
            self.cache_native=self.native_jpegs is not None and c.get("mode")=="Media" and canvas_size(c) in ((480,128),(128,480))
            self.layer_hits+=self.surfaces.hits;self.layer_misses+=self.surfaces.misses
            self.surfaces=LayerSurfaces();self.keys=None
        src=None if c.get('mode')=='Dashboard' else raw
        keys=tuple(state_key(l,readings,history,units,now,music,audio) for l in self.layers)
        if self.adaptive and self.image is not None and keys==self.keys and src==self.source:
            self.reused+=1;return self.image,False
        size=canvas_size(c);im=Image.frombytes('RGB',size,src) if src is not None else Image.new('RGB',size,c.get('media_matte','#000000'))
        neutral_media=self.cache_native and src is not None and all(c.get(k,100)==100 for k in ('brightness','contrast','saturation','display_brightness'))
        if not neutral_media:
            im=compose(im,c,readings,history,units,now=now,layer_cache=self.surfaces if self.adaptive else None,dependency_keys=keys,compiled_layers=self.layers,music=music,audio=audio)
        self.composed+=1;px=src if neutral_media else im.tobytes()
        changed=flipped or self.pixels!=px or self.image is None or self.image.size!=im.size
        self.image=im;self.pixels=px;self.source=src;self.keys=keys
        if changed:self.jpeg=None
        return im,changed
    def to_jpeg(self,quality):
        if self.image is None:raise RuntimeError('No rendered frame')
        if self.jpeg is None or quality!=self.quality or not self.adaptive:
            key=(quality,orientation(self.scene),self.pixels) if self.cache_native and self.loop_cache_enabled else None
            reused=self.native_jpegs.get(key) if key is not None else None
            if reused is None:
                out=io.BytesIO();usb_image(self.image,self.scene or {}).save(out,'JPEG',quality=quality,progressive=False)
                reused=out.getvalue();self.encoded+=1
                if key is not None:self.native_jpegs.put(key,reused)
            self.jpeg=reused;self.quality=quality
        return self.jpeg
