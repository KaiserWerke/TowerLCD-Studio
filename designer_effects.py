"""Opt-in, non-destructive layer effects shared by the editor and LCD renderer."""
import math
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageColor, ImageOps

DEFAULTS=dict(gradient_mode='Off',gradient_stops='0:#55d6ff;50:#a78bfa;100:#ff8a9c',gradient_angle=0,gradient_center_x=50,gradient_center_y=50,gradient_radius=70,layer_mask='None',mask_invert=False,mask_feather=0,mask_inset=0,mask_image='',mask_channel='Auto',mask_points='50,0;100,50;50,100;0,50',blend_mode='Normal',glass_style='Classic',glass_highlight=35,glass_rim=40,shadow_strength=0,shadow_blur=5,shadow_x=2,shadow_y=3,shadow_color='#000000',rotation_pivot='Top left',text_layout='Legacy',text_vertical='Center',text_lines=3,text_line_gap=2,text_min_size=7,text_case='Original',image_path='',image_fit='Contain',group_name='',artwork_role='Fixed',group_path=(),group_names=(),layer_uid='')
BLENDS={'Multiply':ImageChops.multiply,'Screen':ImageChops.screen,'Overlay':ImageChops.overlay,'Soft light':ImageChops.soft_light,'Hard light':ImageChops.hard_light,'Darken':ImageChops.darker,'Lighten':ImageChops.lighter,'Difference':ImageChops.difference,'Add':ImageChops.add,'Subtract':ImageChops.subtract}
def stops(spec):
    out={}
    for item in str(spec).split(';'):
        try:
            p,c=item.split(':',1);out[max(0,min(100,float(p)))]=ImageColor.getcolor(c.strip(),'RGBA')
        except (ValueError,TypeError):continue
    return tuple(sorted(out.items())) or ((0,(255,255,255,255)),(100,(0,0,0,255)))

@lru_cache(maxsize=24)
def gradient(size,mode,spec,angle,cx,cy,radius):
    w,h=size;ss=stops(spec);a=math.radians(angle);dx,dy=math.cos(a),math.sin(a);span=max(1,abs(dx)*(w-1)+abs(dy)*(h-1));cx=(w-1)*cx/100;cy=(h-1)*cy/100;rad=max(1,math.hypot(w-1,h-1)*radius/100)
    lut=[]
    for j in range(1025):
        p=j*100/1024
        lo,hi=ss[0],ss[-1]
        for i in range(len(ss)-1):
            if ss[i][0]<=p<=ss[i+1][0]:lo,hi=ss[i:i+2];break
        f=max(0,min(1,(p-lo[0])/max(.00001,hi[0]-lo[0])))
        lut.append(tuple(round(u+(v-u)*f) for u,v in zip(lo[1],hi[1])))
    data=[]
    for y in range(h):
        for x in range(w):
            if mode=='Radial':f=math.hypot(x-cx,y-cy)/rad
            elif mode=='Angular':f=((math.atan2(y-cy,x-cx)-a)/math.tau)%1
            else:f=.5+((x-(w-1)/2)*dx+(y-(h-1)/2)*dy)/span
            data.append(lut[round(max(0,min(1,f))*1024)])
    im=Image.new('RGBA',size);im.putdata(data);return im

def apply_gradient(im,l):
    if l['gradient_mode']=='Off':return im
    g=gradient(im.size,l['gradient_mode'],l['gradient_stops'],l['gradient_angle'],l['gradient_center_x'],l['gradient_center_y'],l['gradient_radius']).copy()
    g.putalpha(ImageChops.multiply(im.getchannel('A'),g.getchannel('A')));return g

def file_identity(path):
    if not path:return None
    try:
        p=Path(path);s=p.stat();return (str(p),s.st_mtime_ns,s.st_size)
    except (OSError,ValueError):return None

@lru_cache(maxsize=16)
def image_surface(identity,size,fit):
    if not identity:return Image.new('RGBA',size)
    try:
        with Image.open(identity[0]) as src:
            src=ImageOps.exif_transpose(src).convert('RGBA')
            if fit=='Fill':return ImageOps.fit(src,size,Image.Resampling.LANCZOS)
            if fit=='Stretch':return src.resize(size,Image.Resampling.LANCZOS)
            src=ImageOps.contain(src,size,Image.Resampling.LANCZOS)
            out=Image.new('RGBA',size);out.alpha_composite(src,((size[0]-src.width)//2,(size[1]-src.height)//2));return out
    except (OSError,ValueError):return Image.new('RGBA',size)

@lru_cache(maxsize=16)
def image_mask(identity,size,channel):
    if not identity:return Image.new('L',size,255)
    try:
        with Image.open(identity[0]) as src:
            alpha='A' in src.getbands() or 'transparency' in src.info
            m=src.convert('RGBA').getchannel('A') if channel=='Alpha' or channel=='Auto' and alpha else src.convert('L')
            return m.resize(size,Image.Resampling.LANCZOS)
    except (OSError,ValueError):return Image.new('L',size,255)

def apply_mask(im,l):
    kind=l['layer_mask']
    if kind=='None':return im
    w,h=im.size;inset=max(0,min(l['mask_inset'],(min(w,h)-1)//2));b=(inset,inset,w-1-inset,h-1-inset);m=Image.new('L',im.size);d=ImageDraw.Draw(m)
    if kind=='Image':
        region=(max(1,w-2*inset),max(1,h-2*inset));m.paste(image_mask(file_identity(l['mask_image']),region,l['mask_channel']),(inset,inset))
    elif kind=='Ellipse':d.ellipse(b,fill=255)
    elif kind=='Rounded':d.rounded_rectangle(b,radius=min(l['radius'],(b[2]-b[0])//2,(b[3]-b[1])//2),fill=255)
    elif kind=='Polygon':
        try:pts=[(inset+float(x)*(w-1-2*inset)/100,inset+float(y)*(h-1-2*inset)/100) for x,y in (p.split(',') for p in l['mask_points'].split(';'))];d.polygon(pts,fill=255)
        except (ValueError,TypeError):d.rectangle(b,fill=255)
    else:d.rectangle(b,fill=255)
    if l['mask_feather']:m=m.filter(ImageFilter.GaussianBlur(l['mask_feather']))
    if l['mask_invert']:m=ImageOps.invert(m)
    im.putalpha(ImageChops.multiply(im.getchannel('A'),m));return im

@lru_cache(maxsize=24)
def glass_overlay(size,style,r,highlight,rim_amount):
    w,h=size;b=(0,0,w-1,h-1);sheen=Image.new('RGBA',size);d=ImageDraw.Draw(sheen);peak=round(highlight*1.8)
    for y in range(h):
        amt=peak*(1-y/max(1,h-1))**(3 if style=='Clear' else 1.7)
        if style=='Prism':
            for x in range(w):
                t=x/max(1,w-1);d.point((x,y),fill=(round(120+135*t),round(225-95*t),255,round(amt*(.4+.6*t))))
        else:d.line((0,y,w-1,y),fill=(255,255,255,round(amt)))
    rim=Image.new('RGBA',size);ImageDraw.Draw(rim).rounded_rectangle(b,r,outline=(255,255,255,round(rim_amount*2.55)),width=1)
    mask=Image.new('L',size);ImageDraw.Draw(mask).rounded_rectangle(b,r,fill=255);return Image.alpha_composite(sheen,rim),mask

def glass(back,l):
    w,h=back.size;style=l['glass_style'];r=min(l['radius'],w//2,h//2)
    a=back.filter(ImageFilter.GaussianBlur(l['blur']))
    if style=='Smoked':a=ImageEnhance_local(a,.55)
    tint=Image.new('RGBA',(w,h),ImageColor.getcolor(l['fill'],'RGBA')[:3]+(round(l['tint']*2.55),));a=Image.alpha_composite(a,tint)
    sheen,mask=glass_overlay((w,h),style,r,l['glass_highlight'],l['glass_rim'])
    a=Image.alpha_composite(a,sheen);a.putalpha(mask);return a

def ImageEnhance_local(im,factor):
    from PIL import ImageEnhance
    return ImageEnhance.Brightness(im).enhance(factor)

def composite(im,a,l,x,y):
    if l['rotation'] and l['rotation_pivot']=='Center':
        x-=round((a.width-l['w'])/2);y-=round((a.height-l['h'])/2)
    if l['shadow_strength']:
        pad=max(2,l['shadow_blur']*3);m=Image.new('L',(a.width+pad*2,a.height+pad*2));m.paste(a.getchannel('A'),(pad,pad));m=m.filter(ImageFilter.GaussianBlur(l['shadow_blur']));m=m.point(lambda p:round(p*l['shadow_strength']/100));s=Image.new('RGBA',m.size,l['shadow_color']);s.putalpha(m);im.alpha_composite(s,(x-pad+l['shadow_x'],y-pad+l['shadow_y']))
    blend=BLENDS.get(l['blend_mode'])
    if not blend:im.alpha_composite(a,(x,y));return
    left,top,right,bottom=max(0,x),max(0,y),min(im.width,x+a.width),min(im.height,y+a.height)
    if right<=left or bottom<=top:return
    fg=a.crop((left-x,top-y,right-x,bottom-y));bg=im.crop((left,top,right,bottom))
    mixed=blend(bg.convert('RGB'),fg.convert('RGB')).convert('RGBA');mixed.putalpha(fg.getchannel('A'));im.alpha_composite(mixed,(left,top))

def typography(im,l,s,font,col):
    if l['text_case']=='Uppercase':s=s.upper()
    elif l['text_case']=='Lowercase':s=s.lower()
    w,h=im.size;d=ImageDraw.Draw(im);gap=l['text_line_gap'];spacing=l['spacing'];outline=l['outline'];maxlines=1 if l['text_layout']=='Single line' else l['text_lines']
    def length(s,ft):
        return d.textlength(s,font=ft)+max(0,len(s)-1)*spacing
    def split(s,ft):
        if maxlines==1:return [' '.join(s.splitlines())]
        lines=[]
        for paragraph in s.split('\n'):
            current=''
            for word in paragraph.split():
                candidate=(current+' '+word).strip()
                if current and length(candidate,ft)>w-4:lines.append(current);current=word
                else:current=candidate
                while len(current)>1 and length(current,ft)>w-4:
                    n=len(current)-1
                    while n>1 and length(current[:n],ft)>w-4:n-=1
                    lines.append(current[:n]);current=current[n:]
            lines.append(current)
        return lines
    for sz in range(l['size'],max(5,min(l['size'],l['text_min_size']))-1,-1):
        ft=font(l['font'],sz);lines=split(s,ft);b=d.textbbox((0,0),'Ag',font=ft);line_h=b[3]-b[1]+outline*2
        if len(lines)<=maxlines and len(lines)*line_h+(len(lines)-1)*gap<=h and max((length(t,ft) for t in lines),default=0)<=w-4:break
    lines=lines[:max(1,min(maxlines,(h+gap)//max(1,line_h+gap)))];total=len(lines)*line_h+(len(lines)-1)*gap
    y=0 if l['text_vertical']=='Top' else h-total if l['text_vertical']=='Bottom' else (h-total)//2
    for line in lines:
        if length(line,ft)>w-4:
            while line and length(line+'…',ft)>w-4:line=line[:-1]
            line+='…'
        width=length(line,ft);x=2 if l['align']=='Left' else w-width-2 if l['align']=='Right' else (w-width)/2
        bbox=d.textbbox((0,0),line,font=ft);yy=y-bbox[1]+outline
        if l['shadow']:d.text((x+l['shadow'],yy+l['shadow']),line,font=ft,fill='#000000')
        if spacing:
            for ch in line:
                d.text((x,yy),ch,font=ft,fill=col,stroke_width=outline,stroke_fill=l['border']);x+=d.textlength(ch,font=ft)+spacing
        else:d.text((x,yy),line,font=ft,fill=col,stroke_width=outline,stroke_fill=l['border'])
        y+=line_h+gap

def palette(im):
    im=im.convert('RGB');im.thumbnail((160,160));q=im.quantize(colors=10);p=q.getpalette();vals=[tuple(p[i*3:i*3+3]) for n,i in sorted(q.getcolors(),reverse=True)]
    # Retain dominant and contrasting colors while removing near-duplicates.
    unique=[]
    for v in vals:
        if all(sum((a-b)**2 for a,b in zip(v,u))>24**2 for u in unique):unique.append(v)
    return ['#%02x%02x%02x'%v for v in unique]


ARTWORK_ROLES=('Fixed','Accent','Light ink','Dark ink','Dark surface','Light surface')
@lru_cache(maxsize=12)
def file_palette(identity):
    if not identity:return {}
    try:
        with Image.open(identity[0]) as source:colors=palette(source)
    except (OSError,ValueError):return {}
    if not colors:return {}
    def rgb(c):return tuple(int(c[i:i+2],16) for i in (1,3,5))
    def mix(c,target,t):return '#%02x%02x%02x'%tuple(round(a*(1-t)+b*t) for a,b in zip(rgb(c),target))
    accent=max(colors,key=lambda c:max(rgb(c))-min(rgb(c)))
    return {'Accent':mix(accent,(255,255,255),.35),'Light ink':'#f6f5ee','Dark ink':'#182028','Dark surface':mix(colors[0],(5,8,14),.82),'Light surface':mix(colors[0],(248,245,237),.88)}

def resolve_artwork(c):
    ls=c.get('layers',[])
    if not any(l.get('artwork_role','Fixed')!='Fixed' for l in ls):return c
    p=file_palette(file_identity(c.get('media','')))
    if not p:return c
    return {**c,'layers':[{**l,('fill' if l.get('kind') in ('Shape','Glass','Polygon') else 'color'):p[l['artwork_role']]} if l.get('artwork_role') in p else l for l in ls]}
