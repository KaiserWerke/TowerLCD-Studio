"""Live clock widgets shared by Studio, previews and the USB playback engine."""
import calendar
import math
from datetime import datetime, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from PIL import Image, ImageDraw, ImageFilter

CLOCK_KINDS = ['Clock text','Clock dial','Time progress','Binary clock','Calendar']
CLOCK_FONTS = ['LCD Seven Segment','LCD Dot Matrix','Split Flap','Nixie Tube']
ZONES = ['Local','UTC','America/New_York','America/Chicago','America/Denver','America/Los_Angeles',
         'Europe/London','Europe/Paris','Europe/Madrid','Asia/Tokyo','Asia/Hong_Kong','Asia/Seoul',
         'Australia/Sydney','America/Havana','Asia/Kolkata']
DEFAULTS = dict(clock_zone='Local',clock_format='%H:%M',clock_face='Index',clock_seconds=True,
                clock_period='Minute',clock_progress='Bar',clock_ghost=True,clock_caps=False,
                clock_week_start='Monday',clock_binary='BCD')

@lru_cache(maxsize=128)
def get_zone(name):
    if name=='Local':return None
    if name=='UTC':return timezone.utc
    try:return ZoneInfo(name)
    except (ZoneInfoNotFoundError,ValueError):return None

def local_time(now,zone):
    z=get_zone(zone)
    return now.astimezone(z)

ONES=['zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve',
      'thirteen','fourteen','fifteen','sixteen','seventeen','eighteen','nineteen']
def words(n):
    if n<20:return ONES[n]
    t=['','','twenty','thirty','forty','fifty'][n//10]
    return t if n%10==0 else t+'-'+ONES[n%10]

def formatted(dt,fmt,uppercase=False):
    values={'{hour}':str(dt.hour%12 or 12),'{day}':str(dt.day),'{month}':dt.strftime('%B'),
            '{weekday}':dt.strftime('%A'),'{hour_word}':words(dt.hour%12 or 12),
            '{minute_word}':('o’clock' if not dt.minute else 'oh '+words(dt.minute) if dt.minute<10 else words(dt.minute)),
            '{minute_of_day}':str(dt.hour*60+dt.minute),'{week}':str(dt.isocalendar().week),
            '{day_of_year}':str(dt.timetuple().tm_yday),'{zone}':dt.tzname() or 'Local'}
    for old,new in values.items():fmt=fmt.replace(old,new)
    try:s=dt.strftime(fmt)
    except (ValueError,OverflowError):s=fmt
    return s.upper() if uppercase else s

SEGS={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg','-':'g'}
DOTS={'0':('01110','10001','10011','10101','11001','10001','01110'),
'1':('00100','01100','00100','00100','00100','00100','01110'),
'2':('01110','10001','00001','00010','00100','01000','11111'),
'3':('11110','00001','00001','01110','00001','00001','11110'),
'4':('00010','00110','01010','10010','11111','00010','00010'),
'5':('11111','10000','10000','11110','00001','00001','11110'),
'6':('01110','10000','10000','11110','10001','10001','01110'),
'7':('11111','00001','00010','00100','01000','01000','01000'),
'8':('01110','10001','10001','01110','10001','10001','01110'),
'9':('01110','10001','10001','01111','00001','00001','01110')}

def fitted(draw,box,s,ft,size,color,font,align='Center',spacing=0,stroke=0,stroke_color=None):
    x,y,w,h=box;sz=max(6,min(int(size),int(h*1.6))); f=font(ft,sz)
    def metrics():
        bb=draw.textbbox((0,0),s,font=f,stroke_width=stroke)
        width=(bb[2]-bb[0] if not spacing else sum(draw.textlength(ch,font=f) for ch in s)+max(0,len(s)-1)*spacing+2*stroke)
        return bb,width
    bb,tw=metrics()
    while sz>6 and (tw>w-3 or bb[3]-bb[1]>h-2):
        sz-=1;f=font(ft,sz);bb,tw=metrics()
    xx=x+1 if align=='Left' else x+w-tw-1 if align=='Right' else x+(w-tw)/2
    yy=y+(h-(bb[3]-bb[1]))/2-bb[1]
    if spacing:
        for ch in s:
            draw.text((xx,yy),ch,font=f,fill=color,stroke_width=stroke,stroke_fill=stroke_color);xx+=draw.textlength(ch,font=f)+spacing
    else:draw.text((xx-bb[0],yy),s,font=f,fill=color,stroke_width=stroke,stroke_fill=stroke_color)

def digits(im,l,s,font):
    d=ImageDraw.Draw(im);w,h=im.size;kind=l['font'];col=l['color'];track=l['track']
    # Fit the entire row, reserving narrower slots for separators.
    ratios=[.30 if ch in ':.' else .42 if ch==' ' else .72 for ch in s]
    if not ratios or w<4 or h<5:return
    spacing=min(max(0,l['spacing']),max(0,(w-4)/(max(1,len(s))*3)));dh=min(h-4,max(1,l['size']),max(1,(w-4-max(0,len(s)-1)*spacing)/sum(ratios)));total=dh*sum(ratios)+max(0,len(s)-1)*spacing
    if dh<8:return
    xx=2 if l['align']=='Left' else w-total-2 if l['align']=='Right' else (w-total)/2;yy=(h-dh)/2
    for ch,ratio in zip(s,ratios):
        step=dh*ratio;left=xx+step*.05;right=xx+step*.95;top=yy+dh*.035;bottom=yy+dh*.965;cx=(left+right)/2;cy=(top+bottom)/2
        if ch in ':.' :
            r=max(1,dh*.045)
            for dy in ([.29,.71] if ch==':' else [.90]):d.ellipse((cx-r,yy+dh*dy-r,cx+r,yy+dh*dy+r),fill=col)
        elif ch==' ':pass
        elif kind=='LCD Seven Segment' and ch in SEGS:
            t=max(1,dh*.085);g=t*.75
            def horiz(y):
                return [(left+t,y),(left+t*1.7,y-t/2),(right-t*1.7,y-t/2),(right-t,y),(right-t*1.7,y+t/2),(left+t*1.7,y+t/2)]
            def vert(x,a,b):
                return [(x,a),(x+t/2,a+t*.6),(x+t/2,b-t*.6),(x,b),(x-t/2,b-t*.6),(x-t/2,a+t*.6)]
            for seg,p in {'a':horiz(top+t/2),'g':horiz(cy),'d':horiz(bottom-t/2),'f':vert(left+t/2,top+t,cy-g),'b':vert(right-t/2,top+t,cy-g),'e':vert(left+t/2,cy+g,bottom-t),'c':vert(right-t/2,cy+g,bottom-t)}.items():
                if seg in SEGS[ch] or l['clock_ghost']:d.polygon(p,fill=col if seg in SEGS[ch] else track)
        elif kind=='LCD Dot Matrix' and ch in DOTS:
            q=min((right-left)/5,(bottom-top)/7);x0=cx-q*2.5;y0=cy-q*3.5
            for j,row in enumerate(DOTS[ch]):
                for i,v in enumerate(row):
                    if v=='1' or l['clock_ghost']:
                        x=x0+i*q;y=y0+j*q;d.ellipse((x,y,x+max(0,q*.78),y+max(0,q*.78)),fill=col if v=='1' else track)
        elif kind=='Split Flap':
            d.rounded_rectangle((left,top,right,bottom),radius=max(1,int(dh*.045)),fill=l['fill'],outline=track,width=1)
            fitted(d,(left,top,right-left,bottom-top),ch,'arialbd.ttf',dh*.97,col,font)
            d.line((left,cy,right,cy),fill=track,width=max(1,int(dh*.025)))
            for x in (left+1,right-2):d.rectangle((x-1,cy-2,x+1,cy+2),fill=track)
        elif kind=='Nixie Tube':
            d.rounded_rectangle((left,top,right,bottom),radius=max(1,int(step*.42)),fill=l['fill'],outline=track,width=1)
            d.line((left+3,top+dh*.25,left+3,bottom-dh*.2),fill=track,width=1)
            light=Image.new('RGBA',(w,h));fitted(ImageDraw.Draw(light),(left+2,top+3,right-left-4,bottom-top-8),ch,'segoeuil.ttf',dh*.87,col,font)
            im.alpha_composite(light.filter(ImageFilter.GaussianBlur(max(1,dh*.045))));im.alpha_composite(light)
            d.rectangle((left+step*.1,bottom-dh*.08,right-step*.1,bottom),fill=track)
        else:fitted(d,(left,top,right-left,bottom-top),ch,'consola.ttf',dh*.8,col,font)
        xx+=step+spacing

def dial(im,l,dt,font):
    d=ImageDraw.Draw(im);w,h=im.size;cx=(w-1)/2;cy=(h-1)/2;rad=max(1,min(w,h)/2-3);face=l['clock_face'];t=max(1,l['thickness']);ink=l['color'];accent=l['end_color'];track=l['track']
    def point(deg,r):
        a=math.radians(deg-90);return (cx+r*math.cos(a),cy+r*math.sin(a))
    if face=='Orbit':
        for j,(frac,col) in enumerate(((dt.hour%12/12+dt.minute/720,ink),(dt.minute/60+dt.second/3600,accent),(dt.second/60,l['hot']))):
            if j==2 and not l['clock_seconds']:continue
            rr=max(1,rad-(j*(t+3)));b=(cx-rr,cy-rr,cx+rr,cy+rr)
            d.arc(b,0,360,fill=track,width=t)
            if frac:d.arc(b,-90,-90+360*frac,fill=col,width=t)
        fitted(d,(cx-rad*.57,cy-rad*.25,rad*1.14,rad*.5),dt.strftime('%H:%M'),'consolab.ttf',rad*.43,ink,font)
        return
    if face!='Minimal':d.ellipse((cx-rad,cy-rad,cx+rad,cy+rad),outline=track,width=1)
    for i in range(60):
        major=i%5==0
        if not major and face in ('Minimal','Roman'):continue
        d.line((*point(i*6,rad*(.83 if major else .94)),*point(i*6,rad*.99)),fill=ink if major else track,width=2 if major else 1)
    if face in ('Arabic','Roman'):
        for i in range(1,13):
            if face=='Roman' and i not in (3,6,9,12):continue
            s=str(i) if face=='Arabic' else {3:'III',6:'VI',9:'IX',12:'XII'}[i];x,y=point(i*30,rad*.69)
            fitted(d,(x-rad*.2,y-rad*.13,rad*.4,rad*.26),s,l['font'],rad*.22,ink,font)
    hour=(dt.hour%12+dt.minute/60+dt.second/3600)*30;minute=(dt.minute+dt.second/60)*6
    for angle,length,width,c in ((hour,.52,t+1,ink),(minute,.77,t,accent)):
        d.line((*point(angle+180,rad*.09),*point(angle,rad*length)),fill=c,width=max(1,width))
    if l['clock_seconds']:d.line((*point(dt.second*6+180,rad*.18),*point(dt.second*6,rad*.91)),fill=l['hot'],width=1)
    d.ellipse((cx-2,cy-2,cx+2,cy+2),fill=accent)

def fraction(dt,period):
    seconds=dt.second+dt.microsecond/1e6;hour=(dt.minute*60+seconds)/3600;day=(dt.hour+hour)/24
    return {'Minute':seconds/60,'Hour':hour,'Day':day,'Week':(dt.weekday()+day)/7,'Year':(dt.timetuple().tm_yday-1+day)/(365+calendar.isleap(dt.year))}[period if period in ['Minute','Hour','Day','Week','Year'] else 'Minute']

def progress(im,l,dt):
    d=ImageDraw.Draw(im);w,h=im.size;f=fraction(dt,l['clock_period']);col=l['color'];track=l['track'];kind=l['clock_progress'];n=max(1,min(l['segments'],w));t=max(1,min(l['thickness'],w,h))
    if kind=='Ring':
        r=min(w,h)/2-2;b=(w/2-r,h/2-r,w/2+r,h/2+r)
        if r>0:
            d.arc(b,0,360,fill=track,width=t)
            if f:d.arc(b,-90,-90+f*360,fill=col,width=t)
    elif kind in ('Ticks','Dots'):
        for i in range(n):
            x0=i*w/n;x1=(i+1)*w/n;active=(i+1)/n<=f; c=col if active else track
            if kind=='Dots':
                r=max(.5,min((x1-x0)*.35,h*.4));x=(x0+x1)/2;y=h/2;d.ellipse((x-r,y-r,x+r,y+r),fill=c)
            else:d.rectangle((int(x0),0 if i%5==0 else h*.35,max(int(x0),int(x1)-2),h-1),fill=c)
    elif kind=='Vertical':
        d.rectangle((0,0,w-1,h-1),fill=track)
        if f>0:d.rectangle((0,h-max(1,int(h*f)),w-1,h-1),fill=col)
    else:
        d.rounded_rectangle((0,0,w-1,h-1),min(l['radius'],h//2),fill=track)
        if f>0:d.rounded_rectangle((0,0,max(0,int(w*f)-1),h-1),min(l['radius'],h//2,int(w*f)//2),fill=col)

def binary(im,l,dt,font):
    d=ImageDraw.Draw(im);w,h=im.size;bcd=l['clock_binary']=='BCD'
    values=[int(c) for c in dt.strftime('%H%M%S' if l['clock_seconds'] else '%H%M')] if bcd else [dt.hour,dt.minute]+([dt.second] if l['clock_seconds'] else [])
    rows=4 if bcd else 6;cw=w/len(values);rh=(h-13)/rows if h>20 else h/rows
    for i,value in enumerate(values):
        for j in range(rows):
            active=value&(1<<(rows-j-1));r=max(.5,min(cw*.31,rh*.34));x=(i+.5)*cw;y=(j+.5)*rh;d.rounded_rectangle((x-r,y-r,x+r,y+r),max(1,int(r*.32)),fill=l['color'] if active else l['track'])
        if h>20:fitted(d,(i*cw,h-13,cw,13),('H' if i<(2 if bcd else 1) else 'M' if i<(4 if bcd else 2) else 'S'),'consola.ttf',10,l['end_color'],font)

def month_calendar(im,l,dt,font):
    d=ImageDraw.Draw(im);w,h=im.size;start=0 if l['clock_week_start']=='Monday' else 6;c=calendar.Calendar(start)
    weeks=c.monthdayscalendar(dt.year,dt.month);rh=h/(len(weeks)+1);cw=w/7
    days=['M','T','W','T','F','S','S'] if start==0 else ['S','M','T','W','T','F','S']
    for i,s in enumerate(days):fitted(d,(i*cw,0,cw,rh),s,l['font'],min(l['size'],rh*.77),l['end_color'],font)
    for j,week in enumerate(weeks):
        for i,n in enumerate(week):
            if not n:continue
            x=i*cw;y=(j+1)*rh;active=n==dt.day
            if active and cw>=4 and rh>=4:d.rounded_rectangle((x+1,y+1,x+cw-2,y+rh-2),min(4,int(rh/4)),fill=l['end_color'])
            fitted(d,(x,y,cw,rh),str(n),l['font'],min(l['size'],rh*.83),l['fill'] if active else l['color'],font)

def draw_clock(im,l,now,font):
    if min(im.size)<5:return
    if l['clock_zone']!='Local' and get_zone(l['clock_zone']) is None:
        fitted(ImageDraw.Draw(im),(0,0,*im.size),'TZ unavailable','segoeui.ttf',15,l['color'],font)
        return
    dt=local_time(now,l['clock_zone']);k=l['kind']
    if k=='Clock text':
        s=formatted(dt,l['clock_format'],l['clock_caps']);s=l['prefix']+s+('' if l['suffix']=='Auto' else l['suffix'])
        if l['font'] in CLOCK_FONTS:
            if l['glow'] and l['font'] in ('LCD Seven Segment','LCD Dot Matrix'):
                lit=Image.new('RGBA',im.size);digits(lit,l,s,font);im.alpha_composite(lit.filter(ImageFilter.GaussianBlur(l['glow'])));im.alpha_composite(lit)
            else:digits(im,l,s,font)
        else:
            def draw(dst,offset=0,col=None):fitted(ImageDraw.Draw(dst),(offset,offset,im.width,im.height),s,l['font'],l['size'],col or l['color'],font,l['align'],l['spacing'],l['outline'],l['border'])
            if l['glow']:
                halo=Image.new('RGBA',im.size);draw(halo);im.alpha_composite(halo.filter(ImageFilter.GaussianBlur(l['glow'])))
            if l['shadow']:draw(im,l['shadow'],'#000000')
            draw(im)
    elif k=='Clock dial':dial(im,l,dt,font)
    elif k=='Time progress':progress(im,l,dt)
    elif k=='Binary clock':binary(im,l,dt,font)
    elif k=='Calendar':month_calendar(im,l,dt,font)
