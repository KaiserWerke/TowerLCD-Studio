"""Independent desktop-monitor rendering. No HID operations or USB acknowledgements.
Each instance owns one bounded decoder and FrameRenderer; consumers only keep
the latest RGB frame. The selected workspace's MANUAL design is authoritative.
"""
import copy,time
from pathlib import Path
from display_devices import read_target,output_scene
from device_workspace import workspaces
from sentinel_runtime import read_json
from velocity_render import FrameRenderer
from media_pipeline import Preview,signature
from spectrum import needs_audio,preview_request,read_status

class AuxiliaryRenderer:
    def __init__(self,root,target,clock=time.monotonic):
        self.root=Path(root);self.target=target;self.clock=clock
        self.next_check=-1;self.config=None;self.renderer=FrameRenderer();self.preview=Preview();self.error='';self.fps=4
    def load(self,force=False):
        now=self.clock()
        if not force and now<self.next_check:
            if self.config is None and self.error:raise ValueError(self.error)
            return self.config
        self.next_check=now+1
        if self.target==read_target(self.root):saved=read_json(self.root/'settings.json',{}) or {}
        else:saved=workspaces(self.root).get(self.target,{}).get('saved')
        if not isinstance(saved,dict) or saved.get('mode') not in ('Dashboard','Media','Media + stats'):
            self.config=None;self.error='Apply a manual design in this display workspace first.';raise ValueError(self.error)
        self.error='';cfg=output_scene(saved,self.target);self.fps=max(2,min(8,int(cfg.get('fps',5))))
        if cfg!=self.config:
            self.config=cfg;self.renderer=FrameRenderer();self.preview.close()
        return self.config
    def update(self,snapshot):
        c=self.load()
        if not c:return None
        if c.get('mode')!='Dashboard':
            if not Path(c.get('media','')).is_file():raise ValueError('The saved workspace artwork is missing.')
            self.preview.update(c,signature(c))
            if self.preview.error:raise RuntimeError(self.preview.error)
            raw=self.preview.raw
            if raw is None:return None
        else:raw=None
        track=read_json(self.root/'music-status.json',{}) or {}
        if time.time()-track.get('updated',0)>12:track={}
        if needs_audio(c):preview_request(self.root);audio=read_status(self.root)
        else:audio=None
        im,changed=self.renderer.update(raw,c,*snapshot,music=track,audio=audio)
        if changed:return (im.size,self.renderer.pixels)
        return None
    def close(self):self.preview.close()
