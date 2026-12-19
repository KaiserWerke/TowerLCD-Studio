"""Local Spotify metadata via Windows GSMTC; no Spotify API or credentials."""
import asyncio, hashlib, io, time, threading, logging
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps, ImageStat, ImageColor, ImageFilter
from designer_render import font
from display_orientation import canvas_size,LANDSCAPE,PORTRAIT
from sentinel_runtime import safe_json

from music_design import STYLES as EDITABLE_STYLES,design_for,filtered
STYLES=('Editorial','Record sleeve','Gallery','Cinema')
PLAYER_POLICIES=('Spotify only','Music players','All media sessions')
DEFAULTS=dict(music_enabled=True,music_style='Editorial',music_priority='All activities',music_album=True,music_progress=False,music_accent='Artwork',music_players='Spotify only',music_editable=False,music_designs={})
SAMPLE=dict(title='Blue Hour',artist='The Midnight Atlas',album='After the Rain',demo=True,player='Spotify',duration=285,position=102,state='Playing',updated=0)

def is_spotify(app):
    app=str(app).casefold()
    return app=='spotify' or app.endswith('spotify.exe') or app.startswith('spotifyab.spotifymusic')

def player_name(app):
    raw=str(app or '');v=raw.casefold().replace('\\','/');base=v.rsplit('/',1)[-1]
    if is_spotify(raw):return 'Spotify'
    known=[(('applemusic.exe','itunes.exe'),('appleinc.applemusic','appleinc.itunes'),'Apple Music / iTunes'),
           (('musicbee.exe',),('musicbee',),'MusicBee'),(('foobar2000.exe',),('foobar2000',),'foobar2000'),
           (('tidal.exe',),('tidalmusic',),'TIDAL'),(('deezer.exe',),('deezer',),'Deezer'),
           (('amazon music.exe','amazonmusic.exe'),('amazon.com.amazonmusic',),'Amazon Music'),
           (('audirvana.exe',),('audirvana',),'Audirvana'),(('qobuz.exe',),('qobuz',),'Qobuz'),
           (('music.ui.exe',),('microsoft.zunemusic',),'Windows Media Player')]
    for exes,prefixes,name in known:
        if base in exes or any(v.startswith(p) for p in prefixes):return name
    return ''
def allowed(app,policy):
    if policy=='All media sessions':return bool(app)
    if policy=='Music players':return bool(player_name(app))
    return is_spotify(app)
def session_label(app):
    return player_name(app) or str(app).replace('\\','/').rsplit('/',1)[-1].rsplit('!',1)[0][:60]
def scene_for(base,track,name):
    if not base.get('enabled',True) or not base.get('music_enabled',True) or track.get('state')!='Playing' or not track.get('title'):return None
    if track.get('app') and not allowed(track['app'],base.get('music_players','Spotify only')):return None
    if base.get('music_priority')=='Desktop / idle only' and name not in ('Desktop','Manual','Idle'):return None
    stable={k:track.get(k,'') for k in ('title','artist','album','art','player','app','sample_art')}
    if track.get('demo'):stable['demo']=True
    edit=base.get('music_editable',False) or base.get('music_style','Editorial') not in STYLES
    scene={**base,'fps':base.get('fps',5),'mode':'Music','media':'','layers':[],'axis_variants':{},'music_track':stable,'brightness':100,'contrast':100,'saturation':100}
    if edit:
        scene.update(filtered(design_for(base),base));scene.update(mode='Music',music_editable=True)
    return scene

def sample_cover(sample=""):
    im=Image.new('RGB',(256,256));d=ImageDraw.Draw(im)
    if sample=='Crimson':
        d.rectangle((0,0,255,255),fill='#2b191e');d.ellipse((36,28,220,212),fill='#c14743');d.polygon([(0,190),(130,70),(255,190),(255,255),(0,255)],fill='#5d252d');d.rectangle((0,225,255,255),fill='#e2b17b');return im
    if sample=='Jade':
        d.rectangle((0,0,255,255),fill='#d7d0bc');d.ellipse((32,25,224,217),fill='#477765');d.polygon([(0,135),(128,30),(255,135),(128,242)],fill='#172d30');d.ellipse((90,88,166,164),fill='#e6cda2');return im
    for y in range(256):
        t=y/255;d.line((0,y,255,y),fill=(int(12+93*t),int(22+34*t),int(49+35*t)))
    d.ellipse((75,38,181,144),fill='#ffb68c')
    for poly,col in [([(0,174),(62,95),(127,172),(184,107),(256,180),(256,256),(0,256)],'#384c65'), ([(0,209),(80,153),(154,220),(256,150),(256,256),(0,256)],'#202f49'), ([(0,228),(94,207),(178,237),(256,195),(256,256),(0,256)],'#0d192e')]:d.polygon(poly,fill=col)
    return im

def cover(track):
    if track.get('demo'):return sample_cover(track.get('sample_art',''))
    try:
        with Image.open(track.get('art','')) as src:return ImageOps.exif_transpose(src).convert('RGB')
    except Exception:
        im=Image.new('RGB',(256,256),'#20232c');d=ImageDraw.Draw(im)
        d.ellipse((22,22,234,234),fill='#11131a')
        for r in (95,84,72,61,50):d.ellipse((128-r,128-r,128+r,128+r),outline='#383d48',width=1)
        d.ellipse((91,91,165,165),fill='#788b9e');d.ellipse((121,121,135,135),fill='#141921')
        return im

def fit_text(d,txt,x,y,maxw,maxsize,color,face='segoeuib.ttf',minsize=11,align='left'):
    txt=' '.join(str(txt or '').split())
    for size in range(maxsize,minsize-1,-1):
        f=font(face,size)
        if d.textlength(txt,font=f)<=maxw:break
    if d.textlength(txt,font=f)>maxw:
        while txt and d.textlength(txt+'…',font=f)>maxw:txt=txt[:-1]
        txt+='…'
    if align=='center':x+=(maxw-d.textlength(txt,font=f))/2
    d.text((x,y),txt,font=f,fill=color,anchor='lt')
    return size

def render(track,c,position=None):
    W,H=canvas_size(c);portrait=H>W;style=c.get('music_style','Editorial')
    if (W,H) not in (LANDSCAPE,PORTRAIT):
        from designer_render import compose
        track=dict(track)
        if position:track.update(position=position[0],duration=position[1],frozen=True)
        design=filtered(design_for(c),c)
        return compose(Image.new('RGB',(W,H)),design,{},music=track)
    src=cover(track);r,g,b=ImageStat.Stat(src.resize((16,16))).mean[:3]
    accent=tuple(int(135+v*.46) for v in (r,g,b)) if c.get('music_accent','Artwork')=='Artwork' else (220,224,235)
    bg=tuple(int(9+v*.13) for v in (r,g,b));muted='#c4c9d2';white='#fffefb'
    im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
    title=track.get('title') or 'Unknown track';artist=track.get('artist') or 'Unknown artist';album=track.get('album','') if c.get('music_album',True) else ''
    def art(x,y,n):
        pic=ImageOps.contain(src,(n,n),Image.Resampling.LANCZOS);im.paste(pic,(x+(n-pic.width)//2,y+(n-pic.height)//2))
    def progress(x,y,w):
        if position is None or not c.get('music_progress'):return
        pos,total=position
        if total<=0:return
        d.rounded_rectangle((x,y,x+w,y+3),2,fill='#48505a');d.rounded_rectangle((x,y,x+max(1,int(w*min(1,max(0,pos/total)))),y+3),2,fill=accent)
    if portrait:
        def wrap(txt,y,limit,size,face,col):
            words=str(txt or '').split();lines=[];line='';f=font(face,size)
            for word in words:
                attempt=(line+' '+word).strip()
                if d.textlength(attempt,font=f)<=110 or not line:line=attempt
                else:lines.append(line);line=word
            if line:lines.append(line)
            for i,ln in enumerate(lines[:limit]):
                if i==limit-1 and len(lines)>limit:ln+='…'
                fit_text(d,ln,9,y+i*(size+4),110,size,col,face=face,align='center')
            return y+min(limit,len(lines))*(size+4)
        if style=='Gallery':
            # White paper / museum-label treatment.
            im=Image.new('RGB',(W,H),'#e6dfd0');d=ImageDraw.Draw(im)
            d.rectangle((0,0,127,27),fill='#14171d')
            fit_text(d,(track.get('player') or 'Spotify').upper(),9,8,110,12,'#e6dfd0',face='consola.ttf',align='center');art(4,44,120)
            d.line((10,188,118,188),fill='#202127',width=2)
            y=wrap(title,215,3,23,'georgia.ttf','#15171c')
            y=wrap(artist,y+14,3,17,'segoeuib.ttf','#34383c')
            wrap(album,y+12,3,14,'georgiai.ttf','#434955')
        elif style=='Record sleeve':
            im=Image.new('RGB',(W,H),'#0b1019');d=ImageDraw.Draw(im)
            art(7,9,114);d.line((9,135,119,135),fill=accent,width=2)
            fit_text(d,'SIDE A',9,153,110,14,accent,face='consola.ttf',align='center')
            y=wrap(title,188,3,25,'bahnschrift.ttf',white)
            y=wrap(artist,y+10,3,16,'segoeui.ttf',muted)
            wrap(album,y+10,2,13,'consola.ttf',accent)
            if y<325:
                d.ellipse((48,373,80,405),outline=accent,width=2);d.ellipse((61,386,67,392),fill=accent)
        elif style=='Cinema':
            im=Image.blend(ImageOps.fit(src,(W,H)).filter(ImageFilter.GaussianBlur(20)),Image.new('RGB',(W,H),'#070a10'),.76);d=ImageDraw.Draw(im)
            fit_text(d,'NOW PLAYING',9,35,110,12,accent,face='consola.ttf',align='center')
            y=wrap(title,77,3,24,'georgia.ttf',white)
            y=wrap(artist,y+9,2,16,'segoeui.ttf',muted)
            art(5,230,118);d.rectangle((4,229,123,348),outline=accent)
            wrap(album,373,3,14,'georgiai.ttf',white)
        else:
            d.rectangle((12,20,115,22),fill=accent);fit_text(d,'NOW PLAYING',9,40,110,12,accent,face='consola.ttf',align='center')
            art(8,79,112)
            y=wrap(title,217,3,24,'segoeuib.ttf',white)
            y=wrap(artist,y+12,3,17,'segoeui.ttf',muted)
            wrap(album,y+12,3,14,'segoeui.ttf',accent)
        progress(12,453,104)
    elif style=='Record sleeve':
        # Split editorial columns surrounding a central, uncropped album sleeve.
        im=Image.new('RGB',(W,H),'#0b1019');d=ImageDraw.Draw(im)
        art(184,8,112);d.line((175,8,175,119),fill='#4b5261');d.line((304,8,304,119),fill='#4b5261')
        fit_text(d,'SIDE A  /  TRACK',12,11,152,12,accent,face='consola.ttf')
        def column(txt,x,y,limit,size,face,col):
            f=font(face,size);lines=[];line=''
            for word in str(txt or '').split():
                test=(line+' '+word).strip()
                if line and d.textlength(test,font=f)>154:lines.append(line);line=word
                else:line=test
            if line:lines.append(line)
            for i,ln in enumerate(lines[:limit]):
                if i==limit-1 and len(lines)>limit:ln+='…'
                fit_text(d,ln,x,y+i*(size+3),154,size,col,face=face)
        column(title,12,35,3,23,'bahnschrift.ttf',white)
        fit_text(d,'ARTIST',315,11,154,12,accent,face='consola.ttf')
        column(artist,315,33,2,17,'segoeuib.ttf',white)
        if album:
            d.line((315,76,468,76),fill='#4b5261')
            column(album,315,87,2,13,'consola.ttf',muted)
        progress(12,123,456)
    elif style=='Gallery':
        im=Image.new('RGB',(W,H),'#e6dfd0');d=ImageDraw.Draw(im);d.line((10,10,470,10),fill='#252c35',width=2);art(374,15,102);fit_text(d,title,14,25,345,32,'#15171c',face='georgia.ttf');fit_text(d,artist,15,66,343,19,'#34383c',face='segoeui.ttf')
        fit_text(d,album,15,96,343,15,'#465366',face='georgiai.ttf');progress(15,119,343)
    elif style=='Cinema':
        im=Image.blend(ImageOps.fit(src,(W,H)).filter(ImageFilter.GaussianBlur(24)),Image.new('RGB',(W,H),'#070a10'),.74);d=ImageDraw.Draw(im)
        art(10,10,108);d.rectangle((9,9,118,118),outline=accent);fit_text(d,'NOW PLAYING',136,10,328,12,accent,face='consola.ttf')
        fit_text(d,title,136,32,328,33,white,face='georgia.ttf');fit_text(d,artist,136,75,328,18,muted,face='segoeui.ttf');fit_text(d,album,136,100,328,14,accent,face='segoeui.ttf');progress(136,120,328)
    else:
        art(8,8,112);d.rectangle((132,8,135,119),fill=accent);fit_text(d,(track.get('player') or 'Spotify').upper()+'  •  NOW PLAYING',146,9,321,12,accent,face='segoeuib.ttf')
        fit_text(d,title,146,31,322,34,white);fit_text(d,artist,146,74,321,19,muted,face='segoeui.ttf');fit_text(d,album,146,101,321,14,accent,face='segoeui.ttf');progress(146,120,321)
    return im

class MusicMonitor:
    def __init__(self,root):
        self.root=Path(root);self.snapshot={'state':'Connecting'};self.stop=threading.Event();self.last_publish=0;self.published={}
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def publish(self,track):
        track={**track,'updated':time.time()};self.snapshot=track
        identity={k:track.get(k) for k in ('state','title','artist','album','art','app','detail','player')}
        now=time.monotonic()
        if identity!=getattr(self,'published',{}) or now-getattr(self,'last_publish',0)>=3:
            self.published=identity;self.last_publish=now;safe_json(self.root/'music-status.json',track)
    async def artwork(self,props):
        from winrt.windows.storage.streams import DataReader
        ref=props.thumbnail
        if ref is None:return ''
        stream=await asyncio.wait_for(ref.open_read_async(),3);reader=None
        try:
            size=int(stream.size)
            if not 0<size<=8*1024*1024:return ''
            reader=DataReader(stream.get_input_stream_at(0))
            loaded=await asyncio.wait_for(reader.load_async(size),3);data=bytearray(loaded);reader.read_bytes(data)
            with Image.open(io.BytesIO(data)) as im:
                im.thumbnail((320,320));im=im.convert('RGB');out=io.BytesIO();im.save(out,'PNG')
            raw=out.getvalue();cache=self.root/'music-art';cache.mkdir(exist_ok=True)
            p=cache/(hashlib.sha256(raw).hexdigest()[:24]+'.png')
            if not p.exists():p.write_bytes(raw)
            for old in sorted(cache.glob('*.png'),key=lambda p:p.stat().st_mtime,reverse=True)[12:]:
                if old!=p:old.unlink(missing_ok=True)
            return str(p)
        finally:
            if reader:reader.close()
            stream.close()
    async def poll(self,manager,status):
        from sentinel_runtime import read_json
        cfg=read_json(self.root/'settings.json',{}) or {};policy=cfg.get('music_players','Spotify only')
        sessions=list(manager.get_sessions())
        selected=[s for s in sessions if allowed(s.source_app_user_model_id,policy)]
        try:current=manager.get_current_session();preferred=current.source_app_user_model_id if current else ''
        except Exception:preferred=''
        # Current eligible player wins, then Spotify, then other eligible sessions.
        selected.sort(key=lambda s:(s.source_app_user_model_id!=preferred,not is_spotify(s.source_app_user_model_id)))
        for s in selected:
            try:
                info=s.get_playback_info()
                if info is None or info.playback_status!=status.PLAYING:continue
                props=await asyncio.wait_for(s.try_get_media_properties_async(),3)
                if not props.title:continue
            except Exception:continue
            app=s.source_app_user_model_id
            track=dict(state='Playing',title=props.title,artist=props.artist,album=props.album_title,art='',app=app,player=session_label(app))
            last=self.snapshot
            ident=tuple(track.get(k) for k in ('app','title','artist','album'))
            same=all(track.get(k)==last.get(k) for k in ('app','title','artist','album'))
            if not hasattr(self,'cover_cache'):self.cover_cache={}
            track['art']=last.get('art','') if same else self.cover_cache.get(ident,'')
            if track['art'] and not Path(track['art']).is_file():track['art']=''
            now=time.monotonic()
            if not same:self.publish(track)
            if not track['art'] and (not same or now-getattr(self,'last_art_try',-100)>10):
                self.last_art_try=now
                try:
                    track['art']=await self.artwork(props)
                    if track['art']:
                        self.cover_cache[ident]=track['art']
                        while len(self.cover_cache)>12:self.cover_cache.pop(next(iter(self.cover_cache)))
                except Exception:logging.debug('Media thumbnail unavailable',exc_info=True)
            try:
                if s.get_playback_info().playback_status!=status.PLAYING:continue
                timeline=s.get_timeline_properties()
                start=timeline.start_time.total_seconds();end=timeline.end_time.total_seconds()
                pos=timeline.position.total_seconds()-start
                if end>start:
                    dt=timeline.last_updated_time
                    if dt.tzinfo:pos+=max(0,min(30,time.time()-dt.timestamp()))
                    track.update(position=max(0,min(end-start,pos)),duration=end-start)
            except Exception:pass
            return track
        return {'state':'Paused' if selected else ('Waiting for Spotify' if policy=='Spotify only' else 'Waiting for music player')}
    async def loop(self,manager_class,status):
        manager=None
        while not self.stop.is_set():
            try:
                if manager is None:manager=await asyncio.wait_for(manager_class.request_async(),4)
                self.publish(await self.poll(manager,status))
            except Exception as e:
                manager=None;self.publish({'state':'Unavailable','detail':str(e)[:180]})
            await asyncio.sleep(1.2)
    def run(self):
        try:
            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager,GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
        except ImportError as e:
            self.publish({'state':'Unavailable','detail':'Windows media-session components are missing. Run the Nexus installer.'});return
        asyncio.run(self.loop(Manager,Status))
    def close(self):self.stop.set()

def live_position(track):
    try:
        duration=float(track['duration']);return (max(0,min(duration,float(track['position'])+max(0,min(5,time.time()-track['updated'])))),duration)
    except (KeyError,TypeError,ValueError):return None
