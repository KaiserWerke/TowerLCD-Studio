"""Pure geometry helpers; all coordinates are native LCD pixels."""
def bounds(layers):
    x=min(l['x'] for l in layers); y=min(l['y'] for l in layers)
    return x,y,max(l['x']+l['w'] for l in layers)-x,max(l['y']+l['h'] for l in layers)-y

def snap_axis(start, size, targets, tolerance=4):
    candidates=[(abs(t-p),t-p,t) for p in (start,start+size/2,start+size) for t in targets if abs(t-p)<=tolerance]
    if not candidates:return 0,None
    _,delta,guide=min(candidates);return delta,guide

def snap_move(box,dx,dy,others,tolerance=4,canvas=(480,128),grid=0,guides=None):
    x,y,w,h=box; W,H=canvas;xs=[0,W/2,W];ys=[0,H/2,H]
    for q in others:
        a,b,c,d=q['x'],q['y'],q['w'],q['h'];xs.extend((a,a+c/2,a+c));ys.extend((b,b+d/2,b+d))
    if guides:xs.extend(guides.get("x",[]));ys.extend(guides.get("y",[]))
    if grid:xs.extend(range(0,W+1,grid));ys.extend(range(0,H+1,grid))
    sx,gx=snap_axis(x+dx,w,xs,tolerance);sy,gy=snap_axis(y+dy,h,ys,tolerance)
    return round(dx+sx),round(dy+sy),gx,gy

def resize_items(items,box,width,height,proportional=False,canvas=(480,128)):
    from refine_runtime import update
    x,y,w,h=box; sx=max(1,width)/max(1,w);sy=max(1,height)/max(1,h)
    if proportional:sx=sy=min(sx,sy)
    for l,lx,ly,lw,lh,size in items:
        update(l,x=round(x+(lx-x)*sx),y=round(y+(ly-y)*sy),w=max(1,min(canvas[0],round(lw*sx))),h=max(1,min(canvas[1],round(lh*sy))))
        if l['kind'] in ('Text','Value','Clock text','Music text'):update(l,size=max(5,min(max(128,min(1024,canvas[1])),round(size*min(sx,sy)))))

def distribute(layers,axis):
    from refine_runtime import allowed_move
    dim='w' if axis=='x' else 'h'; ls=sorted((l for l in layers if allowed_move(l)),key=lambda l:l[axis]);
    if len(ls)<3:return
    gap=(ls[-1][axis]+ls[-1][dim]-ls[0][axis]-sum(l[dim] for l in ls))/(len(ls)-1);pos=ls[0][axis]
    for l in ls:l[axis]=round(pos);pos+=l[dim]+gap
