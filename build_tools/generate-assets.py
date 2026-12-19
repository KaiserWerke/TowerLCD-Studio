"""Render TowerLCD's original, font-free geometric artwork.
No external assets, images, services, fonts or network access.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops
import argparse

def canvas(size,scale=3):
    im=Image.new('RGBA',(size[0]*scale,size[1]*scale))
    class Draw:
        def __init__(self):self.d=ImageDraw.Draw(im)
        def xy(self,pts):return [(round(x*scale),round(y*scale)) for x,y in pts]
        def box(self,b):return tuple(round(v*scale) for v in b)
        def polygon(self,pts,fill):self.d.polygon(self.xy(pts),fill=fill)
        def line(self,pts,fill,width=1):self.d.line(self.xy(pts),fill=fill,width=max(1,round(width*scale)),joint='curve')
        def rounded(self,b,r,fill,outline=None,width=1):self.d.rounded_rectangle(self.box(b),radius=round(r*scale),fill=fill,outline=outline,width=max(1,round(width*scale)))
        def rectangle(self,b,fill):self.d.rectangle(self.box(b),fill=fill)
    return im,Draw()

def icon():
    im,d=canvas((256,256))
    d.rounded((8,8,248,248),61,'#11161e','#354052',2)
    center=(128,134);top=(128,34);left=(38,88);right=(218,88);ll=(70,198);lr=(186,198)
    for pts,col in [([left,top,center],'#8e9bb2'),([top,right,center],'#d4dbea'),([right,lr,center],'#222936'),([lr,ll,center],'#55647d'),([ll,left,center],'#313847')]:d.polygon(pts,col)
    return im.resize((256,256),Image.Resampling.LANCZOS)

def prism(level):
    im,d=canvas((92,120));points=[(46,3),(81,31),(77,85),(46,117),(15,85),(11,31)]
    top,left,center=(46,3),(11,31),(46,47)
    d.polygon(points,'#1d1a30')
    for pts,col in [([top,left,center],'#504371'),([top,(81,31),center],'#44395e'),([left,center,(46,117),(15,85)],'#2e2947'),([center,(81,31),(77,85),(46,117)],'#302942')]:d.polygon(pts,col)
    lit,ld=canvas((92,120))
    for pts,col in [([top,left,center],'#966bdd'),([top,(81,31),center],'#865cd0'),([left,center,(46,117),(15,85)],'#9e6bef'),([center,(81,31),(77,85),(46,117)],'#8b58d4')]:ld.polygon(pts,col)
    if level:
        y=round(117-(114*level/20))*3
        region=lit.crop((0,max(0,y),lit.width,lit.height));im.alpha_composite(region,(0,max(0,y)))
        if 0<level<20:
            mask=im.getchannel('A');line=Image.new('RGBA',im.size);ImageDraw.Draw(line).line((0,y,im.width,y),fill='#e0c5ff',width=4);line.putalpha(ImageChops.multiply(line.getchannel('A'),mask));im.alpha_composite(line)
    d.line(points+[points[0]],'#e5d7ff',1.2);d.line([top,center,(46,117)],'#af98da',.65);d.line([left,center,(81,31)],'#af98da',.65)
    return im.resize((92,120),Image.Resampling.LANCZOS)

def tube(level):
    im,d=canvas((92,120))
    d.rounded((17,2,75,106),28,'#171710','#e9b64c',1.3)
    d.rounded((21,6,71,104),24,'#292316','#7c6034',1.3)
    d.rounded((25,11,67,100),18,'#171814','#ac8641',.7)
    for i in range(10):
        y=22+i*8;active=(10-i)*2<=level
        d.rounded((29,y,63,y+5),1.6,'#ffbd4a' if active else '#574221')
        if active:d.line([(31,y+1),(61,y+1)],'#ffe3a0',.7)
    d.rounded((8,103,84,118),4,'#74552b','#e4b34e',1.1)
    for x in range(15,80,8):d.line([(x,107),(x,115)],'#bc9350',1)
    return im.resize((92,120),Image.Resampling.LANCZOS)

def generate(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    icon().save(root/'TowerLCD.ico',format='ICO',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    for name,fn in [('prism',prism),('tube',tube)]:
        folder=root/'assets'/name;folder.mkdir(parents=True,exist_ok=True)
        for level in range(21):fn(level).save(folder/f'{level:02}.png',optimize=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    generate(p.parse_args().output)
