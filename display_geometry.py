"""Validated output geometry and native-pixel layout adaptation."""
import copy,math
DEFAULT_SIZE=(480,128)
# Bound native allocations and FFmpeg buffers. Odd dimensions are accepted.
MIN_SIDE=64
MAX_SIDE=1920
MAX_PIXELS=1_048_576
ROUND={'Ring','Gauge','Radial segments','Twin arc','Dual ring','Clock dial','Album artwork'}
PIXELS=('size','music_min_size','radius','thickness','border_width','blur','feather','outline','shadow','glow','spacing','mask_feather','glass_blur')

def valid_size(value):
    return (isinstance(value,(tuple,list)) and len(value)==2
            and all(type(n) is int and MIN_SIDE<=n<=MAX_SIDE for n in value)
            and value[0]*value[1]<=MAX_PIXELS)

def native_size(c):
    value=c.get('display_size',DEFAULT_SIZE)
    return tuple(value) if valid_size(value) else DEFAULT_SIZE

def scale_layers(layers,source,dest,policy='Responsive'):
    """Transform editable rectangles, not raster pixels. Preserve layer order.
    Responsive fills the new grid, but preserves the aspect of dial/art widgets.
    Proportional preserves the original design geometry with centered margins.
    Stretch fills all normalized rectangles (glyphs are still rendered natively).
    """
    if tuple(source)==tuple(dest):return copy.deepcopy(layers)
    sw,sh=source;dw,dh=dest;sx=dw/sw;sy=dh/sh
    if policy=='Proportional':
        sx=sy=min(sx,sy)
        ox=(dw-sw*sx)/2;oy=(dh-sh*sy)/2
    else:ox=oy=0
    scalar=min(sx,sy)
    type_scale=min(2*scalar,math.sqrt(sx*sy)) if policy=='Responsive' else scalar
    out=[]
    for original in layers:
        l=copy.deepcopy(original)
        x,y,w,h=[l.get(k,1) for k in ('x','y','w','h')]
        nx=round(x*sx+ox);ny=round(y*sy+oy)
        nw=max(1,round((x+w)*sx+ox)-nx);nh=max(1,round((y+h)*sy+oy)-ny)
        if policy=='Responsive' and l.get('kind') in ROUND and w>0 and h>0 and not (l.get('kind')=='Album artwork' and w>=sw*.9 and h>=sh*.9):
            # Avoid stretched dials and square album art.
            aspect=w/h;aw=min(nw,max(1,round(nh*aspect)));ah=min(nh,max(1,round(nw/aspect)))
            nx+=(nw-aw)//2;ny+=(nh-ah)//2;nw,nh=aw,ah
        l.update(x=nx,y=ny,w=nw,h=nh)
        for key in PIXELS:
            v=l.get(key)
            if isinstance(v,(float,int)) and not isinstance(v,bool):
                n=round(v*(type_scale if key in ('size','music_min_size') and l.get('kind') in ('Text','Value','Clock text','Music text','Calendar') else scalar))
                if v>0:n=max(1,n)
                l[key]=n
        out.append(l)
    return out

def transform_offsets(c,source,dest,policy='Responsive'):
    ratio=min(dest[0]/source[0],dest[1]/source[1])
    for i,key in enumerate(('media_x','media_y')):
        if key in c:c[key]=round(c[key]*(ratio if policy=='Proportional' else dest[i]/source[i]))

def source_size(c):
    from display_orientation import layout_axis,LANDSCAPE,PORTRAIT
    fallback=PORTRAIT if layout_axis(c)=='Portrait' else LANDSCAPE
    value=c.get('layout_resolution')
    return tuple(value) if valid_size(value) else fallback

def stack_columns(layers,source,dest,mode):
    """For clear two-column instruments, move complete groups into two rows.
    Unlike global normalization, CPU/GPU labels stay with their own graphs.
    Return None for ambiguous compositions (centered art, wide headings, etc.).
    """
    sw,sh=source;dw,dh=dest;mid=sw//2
    decorative={'Shape','Glass','Rule','Polygon','Ornament'}
    def background(l):
        return l.get('kind') in decorative|{'Media window','Album artwork'} and l.get('w',0)>=sw*.88 and l.get('h',0)>=sh*.8
    def semantic(l):
        k=l.get('kind')
        return k not in decorative and not background(l) and not (k=='Media window' and mode=='Dashboard')
    content=[l for l in layers if semantic(l) and l.get('visible',True)]
    if any(l.get('x',0)<mid-sw*.04 and l.get('x',0)+l.get('w',0)>mid+sw*.04 for l in content):return None
    counts=[sum(1 for l in content if int(l.get('x',0)+l.get('w',0)/2>=mid)==side) for side in (0,1)]
    if min(counts)<2:return None
    result=[]
    for original in layers:
        l=copy.deepcopy(original);x,y,w,h=[l.get(k,1) for k in ('x','y','w','h')]
        if background(l) or (l.get('kind')=='Media window' and mode=='Dashboard'):
            result.extend(scale_layers([l],source,dest,'Responsive'));continue
        if l.get('kind') in decorative and abs(x+w/2-mid)<sw*.025 and w<sw*.025 and h>sh*.45:
            l.update(x=round(y*dw/sh),y=dh//2,w=max(1,round(h*dw/sh)),h=max(1,round(w*dh/sw)))
            if l.get('kind')=='Rule':l['points']='0,0;100,0'
            result.append(l);continue
        side=int(x+w/2>=mid);left=mid if side else 0;bandstart=dh//2 if side else 0
        width=sw-mid if side else mid;height=dh-bandstart if side else dh//2
        l['x']=x-left
        l=scale_layers([l],(width,sh),(dw,height),'Responsive')[0];l['y']+=bandstart
        result.append(l)
    return result
