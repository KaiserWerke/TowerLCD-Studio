"""Pure, cached music widgets shared by Designer, gallery, trial and playback."""
import math,re
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFilter,ImageChops,ImageEnhance
KINDS=('Album artwork','Music text','Music progress')
FIELDS=('Title','Artist','Album','Player','Elapsed','Remaining','Duration','Status')
ROLES=('Fixed','Accent','Accent on light','Light ink','Dark ink','Muted light','Muted dark','Dark surface','Light surface')
DEFAULTS=dict(music_field='Title',music_fit='Contain',music_art_x=0,music_art_y=0,music_flip_x=False,music_flip_y=False,
              music_dim=0,music_lines=2,music_min_size=11,music_case='Original',music_empty='Hide',
              music_palette='Fixed',music_progress_style='Bar',music_vertical='Center')
def active_track(track):
    return track if track and (track.get('state')=='Playing' or track.get('demo')) else {}
def art_key(track):
    return (track.get('art',''),bool(track.get('demo')),track.get('sample_art',''),bool(track.get('title')))
@lru_cache(maxsize=12)
def artwork(key):
    path,demo,sample,has_title=key
    if demo:
        from nexus_music import sample_cover
        return sample_cover(sample)
    if path:
        try:
            with Image.open(path) as im:
                im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((480,480));return im
        except (OSError,ValueError):pass
    im=Image.new('RGB',(256,256),'#212631');d=ImageDraw.Draw(im)
    d.ellipse((18,18,237,237),fill='#111620',outline='#586578',width=2)
    for r in (100,89,78,67,56):d.ellipse((128-r,128-r,128+r,128+r),outline='#313c4f',width=1)
    d.ellipse((89,89,167,167),fill='#9cb2c5');d.ellipse((120,120,136,136),fill='#111620')
    return im
def _hex(c):return '#%02x%02x%02x'%tuple(max(0,min(255,round(x))) for x in c)
def _mix(c,target,t):return tuple(a*(1-t)+b*t for a,b in zip(c,target))
def _luma(c):return .2126*c[0]+.7152*c[1]+.0722*c[2]
@lru_cache(maxsize=12)
def palette(key):
    im=artwork(key).resize((48,48)).quantize(colors=12).convert('RGB')
    samples=im.getcolors(2304) or [(1,(118,145,188))]
    candidates=[(n,c) for n,c in samples if 28<_luma(c)<235] or samples
    _,dominant=max(samples,key=lambda nc:nc[0]);_,hue=max(candidates,key=lambda nc:(max(nc[1])-min(nc[1]))*(.4+math.sqrt(nc[0]/2304)))
    if max(hue)-min(hue)<22:hue=(138,164,194)
    # Limit dark surface brightness and ensure accents are readable on it.
    bright=_mix(hue,(255,255,255),max(0,(166-_luma(hue))/max(1,255-_luma(hue))))
    dark=_mix(hue,(0,0,0),max(0,1-77/max(1,_luma(hue))))
    return {'Accent':_hex(bright),'Accent on light':_hex(dark),'Light ink':'#f8f7f2','Dark ink':'#151820',
            'Muted light':_hex(_mix(hue,(221,224,232),.72)),'Muted dark':_hex(_mix(hue,(48,50,60),.82)),
            'Dark surface':_hex(_mix(dominant,(5,8,14),.86)),'Light surface':_hex(_mix(dominant,(248,245,237),.88))}
def resolve_colors(c,track):
    if c.get('music_accent','Artwork')!='Artwork':return c
    ls=c.get('layers',[]);bg=c.get('music_background_role','Fixed')
    if bg=='Fixed' and not any(l.get('music_palette','Fixed')!='Fixed' for l in ls):return c
    p=palette(art_key(track));result=dict(c)
    if bg in p:result['background']=p[bg]
    result['layers']=[{**l,('fill' if l.get('kind') in ('Shape','Glass','Polygon') else 'color'):p[l['music_palette']]} if l.get('music_palette') in p else l for l in ls]
    return result
def position(track):
    from nexus_music import live_position
    # Explicit snapshot for offline demo/trials, estimated live position otherwise.
    if track.get('demo') or track.get('frozen'):
        try:return float(track['position']),float(track['duration'])
        except (KeyError,TypeError,ValueError):return None
    return live_position(track)
def time_string(t):
    t=max(0,int(t));return f'{t//60}:{t%60:02d}'
def field_value(l,track):
    f=l.get('music_field','Title')
    if f in ('Elapsed','Remaining','Duration'):
        p=position(track)
        if not p or p[1]<=0:return ''
        return time_string({'Elapsed':min(p[0],p[1]),'Remaining':max(0,p[1]-p[0]),'Duration':p[1]}[f])
    if f=='Status':return 'NOW PLAYING' if track.get('title') else ''
    if f=='Player':return str(track.get('player') or ('Spotify' if track.get('title') else ''))
    return str(track.get(f.lower()) or '')
def dependency(l,track):
    k=l['kind']
    if k=='Album artwork':return art_key(track)
    if k=='Music text':return field_value(l,track)
    if k=='Music progress':
        p=position(track)
        return (int(p[0]),round(p[1],1)) if p and p[1]>0 else None
    return None
def _fit_image(src,w,h,l):
    from PIL import Image
    fit=l['music_fit']
    if fit=='Fill':
        ratio=max(w/src.width,h/src.height);pic=src.resize((max(1,round(src.width*ratio)),max(1,round(src.height*ratio))),Image.Resampling.LANCZOS)
    elif fit=='Stretch':pic=src.resize((w,h),Image.Resampling.LANCZOS)
    else:pic=ImageOps.contain(src,(w,h),Image.Resampling.LANCZOS)
    zoom=max(.25,min(4,l['zoom']/100));pic=pic.resize((max(1,round(pic.width*zoom)),max(1,round(pic.height*zoom))),Image.Resampling.LANCZOS)
    if l['music_flip_x']:pic=ImageOps.mirror(pic)
    if l['music_flip_y']:pic=ImageOps.flip(pic)
    if l['blur']:pic=pic.filter(ImageFilter.GaussianBlur(l['blur']))
    if l['music_dim']:pic=ImageEnhance.Brightness(pic).enhance(1-l['music_dim']/100)
    a=Image.new('RGBA',(w,h));loc=((w-pic.width)//2+l['music_art_x'],(h-pic.height)//2+l['music_art_y']);a.paste(pic.convert('RGBA'),loc)
    mask=Image.new('L',(w,h));d=ImageDraw.Draw(mask);bounds=(0,0,w-1,h-1);r=min(l['radius'],w//2,h//2)
    if l['mask']=='Circle':d.ellipse(bounds,fill=255)
    elif l['mask']=='Hexagon':d.polygon([(w*.25,0),(w*.75,0),(w-1,h/2),(w*.75,h-1),(w*.25,h-1),(0,h/2)],fill=255)
    else:d.rounded_rectangle(bounds,r,fill=255)
    if l['feather']:mask=mask.filter(ImageFilter.GaussianBlur(l['feather']))
    a.putalpha(ImageChops.multiply(a.getchannel('A'),mask))
    if l['border_width']:
        d=ImageDraw.Draw(a)
        if l['mask']=='Circle':d.ellipse(bounds,outline=l['border'],width=l['border_width'])
        elif l['mask']=='Rectangle':d.rounded_rectangle(bounds,r,outline=l['border'],width=l['border_width'])
    return a
def _font_for(text,face,size):
    from designer_render import font
    # Prefer the user's chosen face; for CJK characters use a Windows system font.
    if re.search('[\u3040-\u30ff\u3400-\u9fff]',text):face='YuGothM.ttc'
    elif re.search('[\uac00-\ud7af]',text):face='malgun.ttf'
    return font(face,size)
def _text(a,l,track):
    d=ImageDraw.Draw(a);w,h=a.size;text=field_value(l,track)
    if not text:
        if l['music_empty']=='Hide':return a
        text='—'
    text=(l['prefix']+text+('' if l['suffix']=='Auto' else l['suffix'])).strip()
    if l['music_case']=='Uppercase':text=text.upper()
    elif l['music_case']=='Lowercase':text=text.lower()
    text=' '.join(text.split())[:1000];limit=max(1,min(8,l['music_lines']));maxsize=max(6,l['size']);minsize=min(maxsize,max(6,l['music_min_size']));space=l['spacing'];padding=2+max(l['outline'],l['shadow']);width=max(1,w-padding*2)
    def length(s,f):return d.textlength(s,font=f)+max(0,len(s)-1)*space
    def wrap(f):
        lines=[];line=''
        for word in text.split():
            test=(line+' '+word).strip()
            if line and length(test,f)>width:lines.append(line);line=word
            else:line=test
            if length(line,f)>width and len(line)>1:
                prefix=''
                for ch in line:
                    if prefix and length(prefix+ch,f)>width:lines.append(prefix);prefix=ch
                    else:prefix+=ch
                line=prefix
        if line:lines.append(line)
        return lines
    for sz in range(maxsize,minsize-1,-1):
        f=_font_for(text,l['font'],sz);lines=wrap(f);step=max(1,sz+l.get('text_line_gap',2) if l.get('text_layout','Legacy')!='Legacy' else round(sz*1.14))
        if len(lines)<=limit and (len(lines)-1)*step+sz<=h-2*padding and all(length(s,f)<=width for s in lines):break
    count=min(limit,max(1,(h-2*padding-sz)//max(1,step)+1));original=lines;lines=lines[:count]
    for i,s in enumerate(lines):
        if length(s,f)>width or (i==len(lines)-1 and len(original)>len(lines)):
            while s and length(s+'…',f)>width:s=s[:-1]
            lines[i]=s.rstrip()+'…'
    full=(len(lines)-1)*step+sz;yy=padding if l['music_vertical']=='Top' else h-padding-full if l['music_vertical']=='Bottom' else (h-full)//2
    def draw_at(draw,s,x,y,fill,stroke=0):
        if not space:draw.text((x,y),s,font=f,fill=fill,anchor='lt',stroke_width=stroke,stroke_fill=l['border']);return
        for ch in s:draw.text((x,y),ch,font=f,fill=fill,anchor='lt',stroke_width=stroke,stroke_fill=l['border']);x+=draw.textlength(ch,font=f)+space
    for i,s in enumerate(lines):
        width_s=length(s,f);x=padding if l['align']=='Left' else w-padding-width_s if l['align']=='Right' else (w-width_s)/2;y=yy+i*step
        if l['shadow']:draw_at(d,s,x+l['shadow'],y+l['shadow'],'#08090d')
        draw_at(d,s,x,y,l['color'],l['outline'])
    return a
def draw(l,track,w,h):
    a=Image.new('RGBA',(w,h));k=l['kind'];d=ImageDraw.Draw(a)
    if k=='Album artwork':
        if not track.get('title') and l['music_empty']=='Hide':return a
        return _fit_image(artwork(art_key(track)),w,h,l)
    if k=='Music text':return _text(a,l,track)
    p=position(track)
    if not p or p[1]<=0:return a
    f=max(0,min(1,p[0]/p[1]));r=min(l['radius'],w//2,h//2)
    if l['music_progress_style']=='Ring':
        t=max(1,min(l['thickness'],w//2,h//2));bb=(1,1,w-2,h-2);d.arc(bb,-90,270,fill=l['track'],width=t);d.arc(bb,-90,-90+360*f,fill=l['color'],width=t)
    elif l['music_progress_style']=='Segments':
        n=max(1,min(l['segments'],w//2));gap=2
        for i in range(n):
            x=round(i*w/n);x2=max(x,round((i+1)*w/n)-gap);d.rectangle((x,0,x2,h-1),fill=l['color'] if (i+1)/n<=f else l['track'])
    else:
        d.rounded_rectangle((0,0,w-1,h-1),r,fill=l['track'])
        if f>0:d.rounded_rectangle((0,0,max(0,round(w*f)-1),h-1),min(r,round(w*f)//2),fill=l['color'])
    return a
