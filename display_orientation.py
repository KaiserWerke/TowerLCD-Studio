"""Logical screen orientation and non-destructive automatic layout variants.
The Thermaltake USB protocol always receives a native 480x128 JPEG.
"""
import copy
from PIL import Image
from display_geometry import native_size,source_size,scale_layers,transform_offsets,valid_size,stack_columns

LANDSCAPE=(480,128)
PORTRAIT=(128,480)
ORIENTATIONS=('Landscape (0°)','Portrait (clockwise)','Landscape (180°)','Portrait (counterclockwise)')
DEFAULT=ORIENTATIONS[0]
FRAMING=('fit','rotation','media_zoom','media_x','media_y','media_mirror_x','media_mirror_y','media_resample','media_matte','media_speed','brightness','contrast','saturation')
DECOR={'Shape','Glass','Rule','Polygon','Ornament'}
ROUND={'Ring','Gauge','Radial segments','Twin arc','Dual ring','Clock dial'}
TEXT={'Text','Value','Clock text','Music text'}

def orientation(c):
    v=c.get('lcd_orientation',DEFAULT)
    return v if v in ORIENTATIONS else DEFAULT

def canvas_size(c):
    w,h=native_size(c)
    return (h,w) if orientation(c) in (ORIENTATIONS[1],ORIENTATIONS[3]) else (w,h)
def axis(c):
    w,h=canvas_size(c);return 'Portrait' if h>w else 'Landscape'

def usb_image(im,c):
    """Inverse of the physical case rotation. Preview remains upright."""
    o=orientation(c)
    if o==ORIENTATIONS[1]:im=im.transpose(Image.Transpose.ROTATE_90)
    elif o==ORIENTATIONS[2]:im=im.transpose(Image.Transpose.ROTATE_180)
    elif o==ORIENTATIONS[3]:im=im.transpose(Image.Transpose.ROTATE_270)
    if im.size!=native_size(c):raise ValueError('Incorrect logical canvas for selected display transport')
    return im

def box(ls):
    x=min(l.get('x',0) for l in ls);y=min(l.get('y',0) for l in ls)
    return x,y,max(1,max(l.get('x',0)+l.get('w',1) for l in ls)-x),max(1,max(l.get('y',0)+l.get('h',1) for l in ls)-y)

def clip_rect(l,W,H):
    # Existing custom layers can extend beyond the original canvas. Keep a
    # usable editable rectangle in the generated variant.
    l['x']=max(0,min(W-1,int(l['x'])));l['y']=max(0,min(H-1,int(l['y'])))
    l['w']=max(1,min(W-l['x'],int(l['w'])));l['h']=max(1,min(H-l['y'],int(l['h'])))
    return l

def reflow_landscape(layers):
    """Arrange original styled components into stacked bands, not a rotated bitmap.

    Backgrounds remain backgrounds; compact overlapping components retain their
    relative placement. Wide semantic widgets and media get their own bands.
    All original layers are preserved, apart from splitting a wide time readout
    into separate editable hour/minute(/second) layers.
    """
    if not layers:return []
    ls=copy.deepcopy(layers);groups={};back=[];decor=[]
    def add(key,i,l):groups.setdefault(key,[]).append((i,l))
    for i,l in enumerate(ls):
        k=l.get('kind');x,y,w,h=[l.get(q,0) for q in ('x','y','w','h')];cx=x+w/2
        if (k in ('Shape','Glass','Media window','Album artwork') and w>=440 and h>=100):
            l.update(x=0,y=0,w=128,h=480);back.append((i,l));continue
        if k in DECOR:
            decor.append((i,l));continue
        if k in ('Media window','Album artwork'):
            add(('media',i),i,l);continue
        if w>=205:
            if k=='Text' and h<=30 and y<17:key=('top',i)
            elif k=='Text' and h<=30 and y+h>=110:key=('bottom',i)
            else:key=('wide',i)
            add(key,i,l)
        else:add(('column',max(0,min(3,int(cx//120)))),i,l)
    if not groups:
        # Decorative-only custom layout: transpose the region proportions.
        for i,l in decor:
            l.update(x=round(l['x']*128/480),y=round(l['y']*480/128),w=max(1,round(l['w']*128/480)),h=max(1,round(l['h']*480/128)));back.append((i,clip_rect(l,128,480)))
        return [l for _,l in sorted(back)]
    # Assign small decorative layers to their best overlapping semantic block.
    # Broad bars / panels are mapped behind the content and do not consume a band.
    def overlap(a,b):
        x,y,w,h=box([a]);X,Y,W,H=box(b)
        return max(0,min(x+w,X+W)-max(x,X))*max(0,min(y+h,Y+H)-max(y,Y))
    structs={k:[l for _,l in v] for k,v in groups.items()}
    for i,l in decor:
        x,y,w,h=[l.get(q,0) for q in ('x','y','w','h')]
        if w>=400:
            # Full-width separators and glass regions become portrait-wide.
            l.update(x=round(x*128/480),y=round(y*480/128),w=max(1,round(w*128/480)),h=max(1,round(h*480/128)));back.append((i,clip_rect(l,128,480)));continue
        best=max(structs,key=lambda k:(overlap(l,structs[k]),-abs(x+w/2-(box(structs[k])[0]+box(structs[k])[2]/2))))
        groups[best].append((i,l))
    def order(k):
        if k[0]=='top':return (-1000,k[1])
        if k[0]=='bottom':return (1000,k[1])
        a,b,w,h=box(structs[k]);return (a+w/2,b)
    keys=sorted(groups,key=order)
    # Establish relative band heights. Larger clock/analogue widgets and art
    # receive extra space, labels and separators get a compact band.
    weights=[]
    for k in keys:
        orig=structs[k];x,y,w,h=box(orig);types={l.get('kind') for l in orig}
        if types&{'Media window','Album artwork'}:weight=138
        elif types&ROUND:weight=max(95,h)
        elif len(orig)==1 and orig[0].get('kind')=='Clock text' and w>=205 and orig[0].get('size',0)>=40:weight=max(100,h*1.5)
        elif types<={'Text','Clock text'} and max(l.get('size',0) for l in orig)<=22:weight=max(22,min(42,h))
        elif len(orig)==1 and types&{'Bar','Segments','Peak meter','Heat strip','Time progress'}:weight=max(18,min(56,h*1.4))
        else:weight=max(42,min(132,h))
        weights.append(weight)
    # Full-bleed media stays visible across the screen; otherwise use height well.
    full_media=any(l.get('kind')=='Media window' for _,l in back)
    total_height=352 if full_media and len(keys)<6 else 466
    gap=5 if len(keys)<13 else 2;available=total_height-gap*(len(keys)-1)
    heights=[max(1,round(available*w/sum(weights))) for w in weights]
    heights[-1]+=available-sum(heights)
    pos=(480-total_height)//2;out=[(i,clip_rect(l,128,480)) for i,l in back]
    # Full background layer z-order is retained; band geometry stays independent.
    for k,bh in zip(keys,heights):
        items=groups[k];orig=structs[k];x,y,w,h=box(orig);sx=116/w;sy=bh/h
        # Keep labels/readouts legible. Wide time strings use vertical digits.
        if len(orig)==1 and orig[0].get('kind')=='Clock text' and orig[0].get('clock_format') in ('%H:%M','%I:%M','%H:%M:%S','%I:%M %p') and orig[0].get('size',0)>=40 and w>=205:
            source=orig[0];parts=source['clock_format'].replace(' ',':').split(':')
            cell=max(1,bh//len(parts))
            ident=next(i for i,l in items if l is source)
            for i,l in items:
                if l is source:continue
                l.update(x=6,y=pos,w=116,h=bh);out.append((i,clip_rect(l,128,480)))
            for j,fmt in enumerate(parts):
                l=copy.deepcopy(source);l.update(name='Portrait '+source.get('name','Clock')+' '+str(j+1),clock_format=fmt,x=6,y=pos+j*cell,w=116,h=cell if j<len(parts)-1 else bh-cell*j,size=min(140,max(22,cell)),align='Center');out.append((ident+j*.01,clip_rect(l,128,480)))
        else:
            for i,l in items:
                lx,ly,lw,lh=[l.get(q,1) for q in ('x','y','w','h')]
                nx=6+round((lx-x)*sx);ny=pos+round((ly-y)*sy);nw=max(1,round(lw*sx));nh=max(1,round(lh*sy))
                if l.get('kind') in ROUND:
                    d=min(nw,nh);nx+=(nw-d)//2;ny+=(nh-d)//2;nw=nh=d
                if l.get('kind') in ('Media window','Album artwork'):
                    nx=6;ny=pos;nw=116;nh=bh
                l.update(x=nx,y=ny,w=nw,h=nh)
                if l.get('kind') in TEXT:
                    original=l.get('size',32);l['size']=max(9,min(140,round(original*min(max(sx,.65),max(sy,.65)))))
                elif l.get('kind')=='Calendar':l['size']=max(8,min(26,l.get('size',16)))
                out.append((i,clip_rect(l,128,480)))
        pos+=bh+gap
    return [l for _,l in sorted(out,key=lambda p:p[0])]

def reflow_portrait(layers):
    # Used only for a portrait-only imported/custom layout with no landscape
    # version. A saved landscape version is always restored verbatim instead.
    result=[]
    for l in copy.deepcopy(layers):
        x,y,w,h=[l.get(k,1) for k in ('x','y','w','h')]
        if w>=115 and h>=430:l.update(x=0,y=0,w=480,h=128)
        else:
            band=max(0,min(3,int((y+h/2)//120)))
            l.update(x=band*120+round(x*120/128),y=round((y-band*120)*128/120),w=max(1,round(w*120/128)),h=max(1,round(h*128/120)))
        result.append(clip_rect(l,480,128))
    return result

def layout_axis(c):return 'Portrait' if c.get('layout_axis')=='Portrait' else 'Landscape'

def variant(c):
    d=dict(layers=copy.deepcopy(c.get('layers',[])),background=c.get('background','#101010'),framing={k:copy.deepcopy(c[k]) for k in FRAMING if k in c})
    if 'layout_resolution' in c:d['layout_resolution']=list(source_size(c))
    return d

def projected(c):
    """Native-pixel logical layout; source designs are never mutated."""
    dst=axis(c);src=layout_axis(c);target=canvas_size(c);source=source_size(c)
    if src==dst and source==target:return c
    d=dict(c);policy=c.get('layout_policy','Responsive')
    if src!=dst:
        alt=(c.get('axis_variants') or {}).get(dst)
        if alt is not None:
            d.update(layers=alt.get('layers',[]),background=alt.get('background',c.get('background','#101010')),**alt.get('framing',{}))
            source=tuple(alt.get('layout_resolution') or (PORTRAIT if dst=='Portrait' else LANDSCAPE))
            if not valid_size(source):source=PORTRAIT if dst=='Portrait' else LANDSCAPE
        else:
            from designer_render import preset
            canonical=PORTRAIT if src=='Portrait' else LANDSCAPE
            ls=scale_layers(c.get('layers',preset() if c.get('mode')=='Dashboard' else []),source,canonical,'Responsive')
            d['layers']=(reflow_landscape if dst=='Portrait' else reflow_portrait)(ls)
            source=PORTRAIT if dst=='Portrait' else LANDSCAPE
            transform_offsets(d,source_size(c),source)
    # A narrow or square target benefits from vertically regrouping an ultrawide
    # original instead of leaving every label compressed into side-by-side strips.
    if src==dst=='Landscape' and source[0]/source[1]>=2.6 and target[0]/target[1]<=1.3 and policy=='Responsive' and source!=target:
        from designer_render import preset
        ls=d.get('layers',preset() if d.get('mode')=='Dashboard' else [])
        stacked=stack_columns(ls,source,target,d.get('mode'))
        if stacked is not None:
            d['layers']=stacked;transform_offsets(d,source,target);source=target
        else:
            ls=scale_layers(ls,source,LANDSCAPE,'Responsive');d['layers']=reflow_landscape(ls)
            transform_offsets(d,source,PORTRAIT);source=PORTRAIT
    if source!=target:
        from designer_render import preset
        d['layers']=scale_layers(d.get('layers',preset() if d.get('mode')=='Dashboard' else []),source,target,policy)
        transform_offsets(d,source,target,policy)
    d['layout_axis']=dst
    if 'display_size' in c or 'layout_resolution' in c:d['layout_resolution']=list(target)
    return d

def switch(c,new_orientation):
    new_orientation=new_orientation if new_orientation in ORIENTATIONS else DEFAULT
    src=layout_axis(c);d={**c,'lcd_orientation':new_orientation};dst=axis(d)
    if dst==src and source_size(c)==canvas_size(d):
        c['lcd_orientation']=new_orientation;return False
    variants=copy.deepcopy(c.get('axis_variants') or {})
    if src!=dst:variants[src]=variant(c)
    d['axis_variants']=variants;d=projected(d)
    c.setdefault('layers',[])[:]=copy.deepcopy(d.get('layers',[]))
    c.update(background=d.get('background','#101010'),lcd_orientation=new_orientation,layout_axis=dst,axis_variants=variants)
    if 'layout_resolution' in d:c['layout_resolution']=d['layout_resolution']
    for k in FRAMING:
        if k in d:c[k]=d[k]
    return True

def install_design(c,design):
    """Install an independent preset/profile into the existing editable list."""
    current=orientation(c);d=copy.deepcopy(design);d['lcd_orientation']=current
    # Output geometry is owned by the workspace, never by an imported design.
    d.pop('display_size',None);d.pop('layout_policy',None)
    if 'display_size' in c:d['display_size']=list(native_size(c))
    if 'layout_policy' in c:d['layout_policy']=c['layout_policy']
    d.setdefault('layout_axis','Landscape');d.setdefault('axis_variants',{})
    d['axis_variants'][layout_axis(d)]=variant(d)
    # Built-in layouts do not override the current artwork framing.
    keep_framing={k:c[k] for k in FRAMING if k in c and k not in d}
    d=projected(d)
    if not any(k in design for k in FRAMING):
        d.update(keep_framing)
        source_axis=layout_axis(design)
        source_framing={**keep_framing}
        if source_size(design)!=canvas_size(c):
            sw,sh=source_size(design)
            cw,ch=canvas_size(c)
            source_framing.update(media_x=round(c.get('media_x',0)*sw/cw),media_y=round(c.get('media_y',0)*sh/ch))
        d['axis_variants'][source_axis]['framing']=source_framing
    layers=c.setdefault('layers',[]);layers[:]=copy.deepcopy(d.get('layers',[]))
    for k,v in d.items():
        if k!='layers':c[k]=v
    c['layout_axis']=axis(c)
    if 'display_size' in c or 'layout_resolution' in d:c['layout_resolution']=list(canvas_size(c))
    else:c.pop('layout_resolution',None)
