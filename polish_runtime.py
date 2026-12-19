"""Pure UI catalog helpers and a bounded, non-Qt background preview queue."""
from __future__ import annotations
from collections import deque
from threading import Condition,Thread
import re,unicodedata
from typing import Callable

ORIGINAL={'Minimal OLED','Performance','Digital Instrument','Retro Terminal','Glassmorphism','Telemetry','Industrial','Monochrome'}
RETRO={'CRT Green','Amber Terminal','DOS Blue','VFD Cyan','Cassette Deck','Arcade Neon','Retro Terminal'}
MODERN={'Minimal OLED','Swiss Modern','Ice Blue','Quad Metrics','Monochrome','Glassmorphism'}
SORTS=('Collection order','Name A–Z','Name Z–A','Favorites first','Recently applied','Most applied')
MODES=('All layouts','Dashboard','Media + stats','Media')

def words(value):
    """Ignore accents, punctuation and case, but preserve multiword matching."""
    normalized=unicodedata.normalize('NFKD',str(value).casefold())
    return re.findall(r'[^\W_]+',''.join(ch for ch in normalized if not unicodedata.combining(ch)),flags=re.UNICODE)

def match_text(query,*values):
    terms=words(query)
    if not terms:return True
    haystack=' '.join(words(' '.join(map(str,values))))
    return all(w in haystack for w in terms)

def style_categories(name,custom=False):
    if custom:return ('Custom',)
    from presets import ATELIER_CATEGORIES,CREATIVE_CATEGORIES,CLOCK_CATEGORIES,NEXUS_NAMES,SPECTRUM_NAMES
    from atelier2_presets import CATEGORIES as ATELIER2_CATEGORIES
    tags=[]
    for category,group in [('Original designs',ORIGINAL),('Retro',RETRO),('Modern',MODERN),('Extended telemetry',NEXUS_NAMES),('Audio visualizers',SPECTRUM_NAMES)]:
        if name in group:tags.append(category)
    for mapping in (ATELIER2_CATEGORIES,CLOCK_CATEGORIES,ATELIER_CATEGORIES,CREATIVE_CATEGORIES):
        value=mapping.get(name)
        if value and value not in tags:tags.append(value)
    return tuple(tags) or ('Other',)

def filter_catalog(data,collection,usage=None,query='',style='All styles',mode='All layouts',sort='Collection order'):
    """Return lightweight names/modes only. Never build, project or render artwork."""
    import preset_collections as pc
    from curated_presets import RETIRED
    usage=usage or {};favorites=set(data.get('favorites',[]));groups=data.get('collections',{});tags=data.get('tags',{})
    result=[]
    for name,layout,custom in pc.entries(data,collection,usage):
        key=('custom:' if custom else 'built:')+name
        categories=style_categories(name,custom)
        if style!='All styles' and style not in categories:continue
        if mode!='All layouts' and layout!=mode:continue
        meta=[name,layout,*categories,'media overlay artwork' if layout=='Media + stats' else 'media only artwork' if layout=='Media' else 'dashboard',*tags.get(key,[])]
        if custom:meta+=['custom personal']
        if key in favorites:meta+=['favorite']
        if not custom and name in RETIRED:meta+=['archived variant']
        meta += [group for group,keys in groups.items() if key in keys]
        if match_text(query,*meta):result.append((name,layout,custom))
    keyname=lambda row:('custom:' if row[2] else 'built:')+row[0]
    if sort in ('Name A–Z','Name Z–A'):result.sort(key=lambda row:row[0].casefold(),reverse=sort=='Name Z–A')
    elif sort=='Favorites first':result.sort(key=lambda row:(keyname(row) not in favorites,row[0].casefold()))
    elif sort in ('Recently applied','Most applied'):
        field='last' if sort=='Recently applied' else 'count'
        result.sort(key=lambda row:(-float(usage.get(keyname(row),{}).get(field,0) or 0),row[0].casefold()))
    return result

def next_layer(layers,query,start=-1):
    """Cycle matches without hiding/reordering layer indices."""
    if not words(query) or not layers:return None
    for offset in range(1,len(layers)+1):
        index=(start+offset)%len(layers);layer=layers[index]
        if match_text(query,layer.get('name',''),layer.get('kind','')):return index
    return None

class PreviewQueue:
    """One daemon worker; at most limit outstanding jobs/results. GUI objects
    never cross the thread boundary. A generation invalidates stale requests.
    """
    def __init__(self,render:Callable,limit=8):
        self.render=render;self.limit=limit;self.cv=Condition();self.pending=deque();self.results=deque();self.keys=set();self.running=None;self.generation=0;self.closed=False;self.thread=None
    def reset(self):
        with self.cv:
            self.generation+=1;self.pending.clear();self.results.clear();self.keys.clear();self.cv.notify_all()
            return self.generation
    def submit(self,key,payload):
        with self.cv:
            tag=(self.generation,key)
            if self.closed or tag in self.keys or len(self.keys)+(1 if self.running and self.running not in self.keys else 0)>=self.limit:return False
            self.keys.add(tag);self.pending.append((tag,payload))
            if self.thread is None:
                self.thread=Thread(target=self._run,name='preset-preview',daemon=True);self.thread.start()
            self.cv.notify();return True
    def drain(self):
        with self.cv:
            results=list(self.results);self.results.clear()
            for tag,_,_ in results:self.keys.discard(tag)
            return results
    def outstanding(self):
        with self.cv:return bool(self.keys)
    def close(self):
        with self.cv:self.closed=True;self.pending.clear();self.results.clear();self.keys.clear();self.cv.notify_all()
    def _run(self):
        while True:
            with self.cv:
                while not self.pending and not self.closed:self.cv.wait()
                if self.closed:return
                tag,payload=self.pending.popleft();self.running=tag
            try:value=self.render(payload);failed=False
            except Exception:value=None;failed=True
            with self.cv:
                self.running=None
                if not self.closed and tag[0]==self.generation and tag in self.keys:self.results.append((tag,value,failed))
                self.cv.notify_all()
