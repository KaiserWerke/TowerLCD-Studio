import os, math, time, threading
from datetime import datetime
from display_orientation import canvas_size
from clock_render import CLOCK_KINDS, DEFAULTS as CLOCK_DEFAULTS, draw_clock
from sensor_data import infer_unit
import music_widgets as mw
import designer_effects as fx
import spectrum as sp
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageColor
SIZE=(480,128)
SENSORS=['CPU temperature','CPU load','GPU temperature','GPU load']
KINDS=['Value','Text','Glass','Bar','Segments','Ring','Gauge','Line graph','Area graph','History bars','Shape','Media window','Crystal','Hex cells','Slanted segments','Ornament','Radial segments','Liquid','Matrix','Dual ring','Analog meter','Tachometer','Peak meter','Heat strip','Vertical bar','Dot field','Twin arc','Polygon','Rule','Image states']+CLOCK_KINDS+list(mw.KINDS)+list(sp.KINDS)+['Image']
def layer(kind='Value',**kw):
    return dict(dict({**CLOCK_DEFAULTS,**mw.DEFAULTS,**fx.DEFAULTS,**sp.DEFAULTS},kind=kind,name=kind,x=12,y=12,w=140,h=45,visible=True,locked=False,lock_position=False,lock_size=False,lock_appearance=False,opacity=100,rotation=0,color='#ffffff',track='#344052',fill='#101828',border='#ffffff',border_width=0,radius=10,blur=6,tint=45,font='segoeui.ttf',size=32,align='Left',prefix='',suffix='Auto',decimals=0,text='LABEL',sensor=SENSORS[0],minimum=0,maximum=100,thickness=5,segments=20,history=60,reactive=False,cool='#60d5ff',warm='#f5d45c',hot='#ff5050',warm_at=70,hot_at=85,outline=0,shadow=0,spacing=0,start_angle=-90,sweep=360,zoom=100,mask='Rectangle',feather=0,group='',glow=0,gradient=False,end_color='#ffffff',sensor2=SENSORS[3],points='0,0;100,0;100,100;0,100',images='',reverse=False,statistic='Current'),**kw)
def preset(name='Glass'):
    colors={'Minimal':'#ffffff','Glass':'#ffffff','Ice':'#64d5ff','Radeon':'#ff5065','Terminal':'#70ff9b','Luxury':'#e5c18a'}; a=colors.get(name,'#ffffff'); out=[]
    for i in range(2):
        x=12+i*240
        if name=='Glass': out.append(layer('Glass',name=['CPU glass','GPU glass'][i],x=x,y=8,w=216,h=112,border_width=1))
        out.extend([layer('Text',name=['CPU label','GPU label'][i],x=x+10,y=15,w=190,h=18,text=['CPU','GPU'][i],size=13,color=a),layer('Value',name=SENSORS[i*2],x=x+8,y=36,w=145,h=55,size=43,sensor=SENSORS[i*2],color=a),layer('Value',name=SENSORS[i*2+1],x=x+150,y=55,w=62,h=30,size=20,sensor=SENSORS[i*2+1],align='Right'),layer('Bar',name=['CPU bar','GPU bar'][i],x=x+10,y=102,w=196,h=6,sensor=SENSORS[i*2+1],color=a,radius=3)])
    return out
@lru_cache(maxsize=128)
def builtin_asset(path):
    with Image.open(Path(__file__).parent / path) as im: return im.convert('RGBA')
def font(name,size):
    # FreeType faces are not shared between concurrent independent renderers.
    return _font_cached(name,size,threading.get_ident())
@lru_cache(maxsize=256)
def _font_cached(name,size,thread_id):
    fallback={'segoeuil.ttf':'DejaVuSans-ExtraLight.ttf','segoeuib.ttf':'DejaVuSans-Bold.ttf','arialbd.ttf':'DejaVuSans-Bold.ttf','arialbi.ttf':'DejaVuSans-BoldOblique.ttf','bahnschrift.ttf':'DejaVuSansCondensed-Bold.ttf','consola.ttf':'DejaVuSansMono.ttf','consolab.ttf':'DejaVuSansMono-Bold.ttf','courbd.ttf':'DejaVuSansMono-Bold.ttf','georgia.ttf':'DejaVuSerif.ttf','georgiai.ttf':'DejaVuSerif-Italic.ttf','palab.ttf':'DejaVuSerif-Bold.ttf','palai.ttf':'DejaVuSerif-Italic.ttf','times.ttf':'DejaVuSerif.ttf','impact.ttf':'DejaVuSansCondensed-Bold.ttf','arial.ttf':'DejaVuSans.ttf'}
    for p in [str(Path(__file__).parent/'fonts'/name),name,str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/name),fallback.get(name,'DejaVuSans.ttf'),'DejaVuSans.ttf']:
        try:return ImageFont.truetype(p,max(1,size))
        except OSError:pass
    return ImageFont.load_default()
def rgba(c,a=255):return (*ImageColor.getrgb(c)[:3],max(0,min(255,int(a))))
def compose(im,c,vals,history=None,units=None,now=None,layer_cache=None,dependency_keys=None,compiled_layers=None,music=None,audio=None):
    now=now or datetime.now().astimezone()
    music=mw.active_track(music if music is not None else c.get('music_context'))
    if compiled_layers is None:c=fx.resolve_artwork(mw.resolve_colors(c,music))
    # No image adjustment is visible behind a dashboard; neutral filters need
    # not allocate and blend three extra full-screen buffers.
    canvas=canvas_size(c)
    dashboard=c.get('mode')=='Dashboard'
    if dashboard:
        im=Image.new('RGB',canvas,c.get('background','#101010'));source=im
    else:
        if im.mode!='RGB':im=im.convert('RGB')
        for key,enhancer in (('brightness',ImageEnhance.Brightness),('contrast',ImageEnhance.Contrast),('saturation',ImageEnhance.Color)):
            amount=c.get(key,100)
            if amount!=100:im=enhancer(im).enhance(amount/100)
        source=im
        if c.get('mode')=='Media':return ImageEnhance.Brightness(im).enhance(c.get('display_brightness',100)/100) if c.get('display_brightness',100)!=100 else im
        if any(l.get('kind')=='Media window' for l in c.get('layers',[]) if l.get('visible',True)):im=Image.new('RGB',canvas,c.get('background','#101010'))
    im=im.convert('RGBA'); readings=dict(zip(SENSORS,vals)) if not isinstance(vals,dict) else vals; history=history or {}; units=units or {}
    layers=compiled_layers if compiled_layers is not None else (c['layers'] if 'layers' in c else preset())
    for index,l in enumerate(layers):
        if not l.get('visible',True):continue
        if compiled_layers is None:l=layer(**l)
        x,y,w,h=[int(l[k]) for k in ('x','y','w','h')]; w=max(1,w);h=max(1,h); k=l['kind']; v=readings.get(l['sensor']); stat=l['statistic']; samples=[q for q in history.get(l['sensor'],[])[-max(2,l['history']):] if q is not None] if stat!='Current' and k=='Value' else []; v=({'Minimum':min,'Maximum':max,'Average':lambda a:sum(a)/len(a)}[stat](samples) if samples and stat in ('Minimum','Maximum','Average') else None) if stat!='Current' and k=='Value' else v; lo=l['minimum']; hi=max(lo+1,l['maximum']); f=0 if v is None else max(0,min(1,(v-lo)/(hi-lo))); col=l['color']; op=l['opacity']/100
        if l['reactive'] and v is not None:col=l['hot'] if v>=l['hot_at'] else l['warm'] if v>=l['warm_at'] else l['cool']
        cacheable=layer_cache is not None and k not in ('Glass','Media window')
        if cacheable:
            dep=dependency_keys[index];surface=layer_cache.get(index,dep)
            if surface is not None:
                fx.composite(im,surface,l,x,y);continue
        a=Image.new('RGBA',(w,h)); d=ImageDraw.Draw(a); bounds=(0,0,w-1,h-1); r=min(l['radius'],w//2,h//2); t=max(1,min(l['thickness'],w,h))
        if k in sp.KINDS:a=sp.draw(l,audio,w,h)
        elif k in mw.KINDS:a=mw.draw(l,music,w,h)
        elif k in CLOCK_KINDS:
            draw_clock(a,l,now,font)
        elif k=='Media window':
            from PIL import ImageOps
            if c.get('mode')!='Dashboard':
                z=max(1,l['zoom']/100); a=source.resize((max(1,int(w*z)),max(1,int(h*z))),Image.Resampling.LANCZOS).convert('RGBA'); a=a.crop(((a.width-w)//2,(a.height-h)//2,(a.width+w)//2,(a.height+h)//2)); mask=Image.new('L',(w,h)); md=ImageDraw.Draw(mask)
                if l['mask']=='Circle':md.ellipse(bounds,fill=255)
                elif l['mask']=='Hexagon':md.polygon([(w*.25,0),(w*.75,0),(w-1,h/2),(w*.75,h-1),(w*.25,h-1),(0,h/2)],fill=255)
                else:md.rounded_rectangle(bounds,r,fill=255)
                if l['feather']:mask=mask.filter(ImageFilter.GaussianBlur(l['feather']))
                a.putalpha(mask)
        elif k=='Polygon' or k=='Rule':
            try: pts=[(float(q.split(',')[0])*(w-1)/100,float(q.split(',')[1])*(h-1)/100) for q in l['points'].split(';')]
            except (ValueError,IndexError):pts=[(0,0),(w-1,h-1)]
            if k=='Polygon' and len(pts)>2:d.polygon(pts,fill=l['fill'],outline=col if l['border_width'] else None)
            elif len(pts)>1:d.line(pts,fill=col,width=t,joint='curve')
        elif k=='Image':a=fx.image_surface(fx.file_identity(l['image_path']),(w,h),l['image_fit']).copy()
        elif k=='Image states':
            paths=[p.strip() for p in l['images'].split('|') if p.strip()]
            if paths and v is not None:
                try:
                    from PIL import ImageOps
                    path=paths[round(f*(len(paths)-1))]
                    if path.startswith('asset:'):asset=builtin_asset(path[6:])
                    else:
                        with Image.open(path) as source_asset:asset=source_asset.convert('RGBA')
                    a=ImageOps.contain(asset,(w,h));tmp=Image.new('RGBA',(w,h));tmp.alpha_composite(a,((w-a.width)//2,(h-a.height)//2));a=tmp
                except (OSError,ValueError):pass
        elif k=='Analog meter':
            # Real needle angle, with scale ticks and independent foreground/background.
            cx=w/2;cy=h-7;rad=min(w*.47,h*.89);start=math.radians(205);end=math.radians(335)
            for j in range(21):
                angle=start+(end-start)*j/20; inn=rad*(.83 if j%5==0 else .92); outer=rad
                d.line((cx+inn*math.cos(angle),cy+inn*math.sin(angle),cx+outer*math.cos(angle),cy+outer*math.sin(angle)),fill=col if j<16 else l['hot'],width=2 if j%5==0 else 1)
            if v is not None:
                angle=start+(end-start)*f;d.line((cx,cy,cx+rad*.79*math.cos(angle),cy+rad*.79*math.sin(angle)),fill=l['hot'],width=t)
            d.ellipse((cx-4,cy-4,cx+4,cy+4),fill=col)
        elif k=='Tachometer':
            n=max(4,min(60,l['segments']));step=w/n
            for j in range(n):
                # Rising sweep, used for utilization, not fictional engine speed.
                height=max(4,int(h*(.22+.78*(j+1)/n)));x0=int(j*step);x1=max(x0,int((j+1)*step)-2)
                d.polygon([(x0,h-1),(x0+min(3,step/3),h-height),(x1,h-height),(x1,h-1)],fill=(l['hot'] if j>=n*.85 else col) if v is not None and j<n*f else l['track'])
        elif k=='Peak meter':
            n=max(4,min(80,l['segments']));step=w/n
            for j in range(n):
                x0=int(j*step);x1=max(x0,int((j+1)*step)-2);d.rectangle((x0,min(2,h-1),x1,max(min(2,h-1),h-3)),fill=(l['hot'] if j>=n*.85 else col) if j<n*f and v is not None else l['track'])
            samples=[q for q in history.get(l['sensor'],[])[-l['history']:] if q is not None]
            if samples:
                peak=max(0,min(1,(max(samples)-lo)/(hi-lo)));px=min(w-2,max(0,int(peak*(w-1))));d.line((px,0,px,h-1),fill=l['border'],width=2)
        elif k=='Heat strip':
            samples=history.get(l['sensor'],[])[-max(2,l['history']):]; n=max(1,len(samples)); cc=ImageColor.getrgb(l['cool']);hh=ImageColor.getrgb(l['hot'])
            for j,q in enumerate(samples):
                if q is None:continue
                t0=max(0,min(1,(q-lo)/(hi-lo)));col0=tuple(int(a+(b-a)*t0) for a,b in zip(cc,hh)); d.rectangle((int(j*w/n),0,max(int(j*w/n),int((j+1)*w/n)-1),h-1),fill=col0)
        elif k=='Vertical bar':
            n=max(1,min(h,l['segments']));step=h/n
            for j in range(n):
                y0=h-int((j+1)*step);y1=max(y0,h-int(j*step)-2);d.rectangle((0,y0,w-1,y1),fill=col if j<n*f and v is not None else l['track'])
        elif k=='Dot field':
            cols=max(1,min(w//3,l['segments']));rows=max(1,h//6);sx=w/cols;sy=h/rows
            for j in range(cols*rows):
                xx=(j%cols)*sx;yy=(rows-1-j//cols)*sy;d.ellipse((xx+1,yy+1,xx+max(1,sx-2),yy+max(1,sy-2)),fill=col if j<cols*rows*f and v is not None else l['track'])
        elif k=='Twin arc':
            for inset,val,c2 in [(1,v,col),(t+4,readings.get(l['sensor2']),l['end_color'])]:
                b=(inset,inset,w-1-inset,h-1-inset)
                if b[2]>b[0] and b[3]>b[1]:
                    d.arc(b,l['start_angle'],l['start_angle']+l['sweep'],fill=l['track'],width=t)
                    if val is not None:d.arc(b,l['start_angle'],l['start_angle']+l['sweep']*max(0,min(1,(val-lo)/(hi-lo))),fill=c2,width=t)
        elif k=='Ornament':
            d.line([(0,h-1),(0,0),(w-1,0)],fill=col,width=t);d.polygon([(w-1,0),(w-5,4),(w-9,0)],fill=col)
        elif k in ('Crystal','Hex cells','Slanted segments'):
            n=max(1,l['segments']); step=w/n
            for i in range(n):
                x0=i*step; x1=(i+1)*step-2; mid=(x0+x1)/2
                pts=[(mid,0),(x1,h/2),(mid,h-1),(x0,h/2)] if k=='Crystal' else [(x0,h*.25),(mid,0),(x1,h*.25),(x1,h*.75),(mid,h-1),(x0,h*.75)] if k=='Hex cells' else [(x0+step*.25,0),(x1,0),(x1-step*.25,h-1),(x0,h-1)]
                d.polygon(pts,fill=col if i<n*f else l['track'])
        elif k=='Glass' and l['glass_style']!='Classic':
            a=fx.glass(im.crop((x,y,x+w,y+h)),l);d=ImageDraw.Draw(a)
        elif k=='Glass':
            a=im.crop((x,y,x+w,y+h)).filter(ImageFilter.GaussianBlur(l['blur'])); a=Image.alpha_composite(a,Image.new('RGBA',(w,h),rgba(l['fill'],l['tint']*2.55))); mask=Image.new('L',(w,h)); ImageDraw.Draw(mask).rounded_rectangle(bounds,r,fill=255);a.putalpha(mask);d=ImageDraw.Draw(a)
        elif k=='Shape':d.rounded_rectangle(bounds,r,fill=l['fill'])
        elif k=='Value' and l['font'] in ('LCD Seven Segment','LCD Dot Matrix'):
            unit=units.get(l['sensor'],infer_unit(l['sensor'])) if l['suffix']=='Auto' else l['suffix']; unit='°' if unit=='°C' else unit;s='—' if v is None else l['prefix']+f"{v:.{l['decimals']}f}"+unit
            digits={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg','—':'g'}
            dot={'0':('111','101','101','101','111'),'1':('010','110','010','010','111'),'2':('111','001','111','100','111'),'3':('111','001','111','001','111'),'4':('101','101','111','001','001'),'5':('111','100','111','001','111'),'6':('111','100','111','101','111'),'7':('111','001','010','010','010'),'8':('111','101','111','101','111'),'9':('111','101','111','001','111'),'—':('000','000','111','000','000')}
            dh=min(h-6,l['size']);dw=min(dh*.56,(w-5)/max(1,len(s))*.81);step=dw*1.22;xx=3 if l['align']=='Left' else max(2,w-step*len(s)-2) if l['align']=='Right' else (w-step*len(s))/2;yy=(h-dh)/2;thick=max(1,dh*.095)
            for ch in s:
                if ch in digits and l['font']=='LCD Seven Segment':
                    coords={'a':(xx+thick,yy,xx+dw-thick,yy),'g':(xx+thick,yy+dh/2,xx+dw-thick,yy+dh/2),'d':(xx+thick,yy+dh,xx+dw-thick,yy+dh),'f':(xx,yy+thick,xx,yy+dh/2-thick),'b':(xx+dw,yy+thick,xx+dw,yy+dh/2-thick),'e':(xx,yy+dh/2+thick,xx,yy+dh-thick),'c':(xx+dw,yy+dh/2+thick,xx+dw,yy+dh-thick)}
                    for seg,xy in coords.items():d.line(xy,fill=col if seg in digits[ch] else rgba(l['track'],90),width=max(1,int(thick)))
                elif ch in dot:
                    for row,pat in enumerate(dot[ch]):
                        for j,z in enumerate(pat):
                            px=xx+j*dw/3;py=yy+row*dh/5;d.rectangle((px,py,px+max(0,dw/3-2),py+max(0,dh/5-2)),fill=col if z=='1' else rgba(l['track'],70))
                else:d.text((xx,yy),ch,font=font('consola.ttf',max(7,int(min(dh*.6,dw*1.45)))),fill=col)
                xx+=step
        elif k in ('Value','Text') and l['text_layout']!='Legacy':
            unit=units.get(l['sensor'],infer_unit(l['sensor'])) if l['suffix']=='Auto' else l['suffix'];s=l['text'].replace('{time}',now.strftime('%H:%M')).replace('{date}',now.strftime('%a %d %b')) if k=='Text' else l['prefix']+('—' if v is None else f"{v:.{l['decimals']}f}"+unit);fx.typography(a,l,s,font,col)
        elif k in ('Value','Text'):
            unit=units.get(l['sensor'],infer_unit(l['sensor'])) if l['suffix']=='Auto' else l['suffix']; s=l['text'].replace('{time}',now.strftime('%H:%M')).replace('{date}',now.strftime('%a %d %b')) if k=='Text' else l['prefix']+('—' if v is None else f"{v:.{l['decimals']}f}"+unit); sz=l['size'];ft=font(l['font'],sz); bb=d.textbbox((0,0),s,font=ft);
            while sz>6 and (bb[2]-bb[0]+max(0,len(s)-1)*l['spacing']>w-4 or bb[3]-bb[1]>h-2):
                sz-=1;ft=font(l['font'],sz);bb=d.textbbox((0,0),s,font=ft)
            tw=bb[2]-bb[0]+max(0,len(s)-1)*l['spacing']; xx=2 if l['align']=='Left' else (w-tw)/2 if l['align']=='Center' else w-tw-2; yy=(h-(bb[3]-bb[1]))/2-bb[1]
            def text(draw,dx,dy,fill,stroke=0):
                if not l['spacing']:draw.text((xx+dx,yy+dy),s,font=ft,fill=fill,stroke_width=stroke,stroke_fill=l['border']);return
                pos=xx+dx
                for ch in s:draw.text((pos,yy+dy),ch,font=ft,fill=fill,stroke_width=stroke,stroke_fill=l['border']);pos+=draw.textlength(ch,font=ft)+l['spacing']
            if l['glow']:
                halo=Image.new('RGBA',(w,h));text(ImageDraw.Draw(halo),0,0,col);a.alpha_composite(halo.filter(ImageFilter.GaussianBlur(l['glow'])))
            if l['shadow']:text(d,l['shadow'],l['shadow'],'#000000')
            text(d,0,0,col,l['outline'])
        elif k=='Radial segments':
            n=max(1,l['segments']); b=(t//2,t//2,w-1-t//2,h-1-t//2)
            if b[2]<b[0] or b[3]<b[1]:b=bounds
            for j in range(n):
                angle=l['start_angle']+j*l['sweep']/n; d.arc(b,angle,angle+l['sweep']/n*.72,fill=col if j<n*f else l['track'],width=t)
        elif k=='Liquid':
            d.rounded_rectangle(bounds,r,fill=l['track']); mask=Image.new('L',(w,h)); ImageDraw.Draw(mask).rounded_rectangle(bounds,r,fill=255)
            liquid=Image.new('RGBA',(w,h)); ld=ImageDraw.Draw(liquid); yy=h*(1-f)
            if f:ld.polygon([(0,h-1)]+[(j,max(0,min(h-1,yy+math.sin(j/max(1,w)*math.tau)*min(3,h*f/3)))) for j in range(w)]+[(w-1,h-1)],fill=col)
            from PIL import ImageChops
            liquid.putalpha(ImageChops.multiply(liquid.getchannel('A'),mask));a.alpha_composite(liquid)
        elif k=='Matrix':
            n=max(1,min(w,l['segments'])); rows=max(1,min(5,h//3))
            for j in range(n):
                for q in range(rows):
                    x0=j*w//n;y0=q*h//rows;d.rectangle((x0,y0,max(x0,(j+1)*w//n-2),max(y0,(q+1)*h//rows-2)),fill=col if j<n*f else l['track'])
        elif k=='Dual ring':
            for inset in (1,t+3):
                b=(inset,inset,w-1-inset,h-1-inset)
                if b[2]>b[0] and b[3]>b[1]:
                    d.arc(b,l['start_angle'],l['start_angle']+l['sweep'],fill=l['track'],width=t)
                    if f:d.arc(b,l['start_angle'],l['start_angle']+l['sweep']*f,fill=col,width=t)
        elif k=='Bar':
            d.rounded_rectangle(bounds,r,fill=l['track']);
            if f>0:d.rounded_rectangle((0,0,max(0,int((w-1)*f)),h-1),min(r,int(w*f)//2),fill=col)
        elif k=='Segments':
            n=max(1,l['segments']); step=w/n
            for i in range(n):d.rectangle((int(i*step),0,max(int(i*step),int((i+1)*step)-2),h-1),fill=col if i<n*f else l['track'])
        elif k in ('Ring','Gauge'):
            s=min(w,h)-2; b=((w-s)//2,(h-s)//2,(w+s)//2-1,(h+s)//2-1); start=l['start_angle']; sweep=l['sweep'] if k=='Ring' else min(270,l['sweep']);d.arc(b,start,start+sweep,fill=l['track'],width=t)
            if f:d.arc(b,start,start+sweep*f,fill=col,width=t)
            if k=='Gauge' and v is not None:
                ang=math.radians(start+sweep*f);d.line((w/2,h/2,w/2+math.cos(ang)*s*.38,h/2+math.sin(ang)*s*.38),fill=col,width=2)
        else:
            samples=history.get(l['sensor'],[])[-max(2,l['history']):]; pts=[(i*(w-1)/max(1,len(samples)-1),(h-1)*(1-max(0,min(1,(q-lo)/(hi-lo))))) for i,q in enumerate(samples) if q is not None]
            for j in range(1,4):d.line((0,h*j/4,w,h*j/4),fill=l['track'])
            if len(pts)>1:
                if k=='Area graph':d.polygon([(pts[0][0],h-1)]+pts+[(pts[-1][0],h-1)],fill=rgba(col,80))
                if k=='History bars':
                    for px,py in pts:d.line((px,py,px,h-1),fill=col,width=max(1,w//max(1,len(samples))-1))
                else:d.line(pts,fill=col,width=t)
        if l['border_width'] and k in ('Glass','Shape'):d.rounded_rectangle(bounds,r,outline=rgba(l['border'],150),width=l['border_width'])
        if l['gradient_mode']=='Off' and l['gradient'] and k in ('Text','Value','Clock text','Music text'):
            start=ImageColor.getrgb(col);end=ImageColor.getrgb(l['end_color']);g=Image.new('RGBA',(w,h));gd=ImageDraw.Draw(g)
            for j in range(h):gd.line((0,j,w,j),fill=tuple(round(u+(v-u)*j/max(1,h-1)) for u,v in zip(start,end)))
            g.putalpha(a.getchannel('A'));a=g
        a=fx.apply_gradient(a,l);a=fx.apply_mask(a,l)
        if op<1:a.putalpha(a.getchannel('A').point(lambda p:int(p*op)))
        if l['rotation']:a=a.rotate(-l['rotation'],resample=Image.Resampling.BICUBIC,expand=True)
        if cacheable:layer_cache.put(index,dep,a)
        fx.composite(im,a,l,x,y)
    im=im.convert('RGB');return ImageEnhance.Brightness(im).enhance(c.get('display_brightness',100)/100) if c.get('display_brightness',100)!=100 else im
