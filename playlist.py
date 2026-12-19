"""Desktop slideshow. Activity profiles take precedence. Stored in settings.json."""
from pathlib import Path
from media_pipeline import settings

class Playlist:
    def __init__(self):
        self.identity=None;self.slides=[];self.index=0;self.deadline=None;self.last_check=0
    def resolve(self,base,name,design,now):
        enabled=base.get('playlist_enabled') and base.get('enabled',True) and name in ('Manual','Desktop')
        if not enabled or not base.get('playlist'):
            self.identity=None;return name,design
        if base is not self.identity:
            self.identity=base;self.slides=base['playlist'];self.index=0;self.deadline=None;self.last_check=0
        if self.deadline is not None and now>=self.deadline:
            self.index=(self.index+1)%len(self.slides);self.deadline=None
        for _ in self.slides:
            slide=self.slides[self.index];d=slide.get('design',{})
            if d.get('mode')=='Dashboard' or (d.get('media') and Path(d['media']).is_file()):
                if self.deadline is None:self.deadline=now+max(3,min(3600,int(slide.get('seconds',15))))
                scene={**design,**settings(d),**d,'layout_axis':d.get('layout_axis','Landscape'),'layout_resolution':d.get('layout_resolution'),'axis_variants':d.get('axis_variants',{}),'lcd_orientation':base.get('lcd_orientation','Landscape (0°)')}
                scene.pop('playlist',None)
                return 'Slide '+str(self.index+1)+' · '+slide.get('name',''),scene
            self.index=(self.index+1)%len(self.slides);self.deadline=None
        return name,design

from PIL import Image
def transition(previous,current,style,progress):
    if previous is None or previous.size!=current.size or style=='Cut' or progress>=1:return current
    v=max(0,progress);f=v*v*(3-2*v)
    if style=='Crossfade':return Image.blend(previous,current,f)
    im=previous.copy();w,h=current.size
    if style=='Wipe right':w=round(w*f)
    elif style=='Wipe down':h=round(h*f)
    else:return current
    if w and h:im.paste(current.crop((0,0,w,h)),(0,0))
    return im
