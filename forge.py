"""Bounded FFmpeg/Pillow media optimization; non-destructive output copies."""
import os,shutil,subprocess,time,json,threading,math,uuid
import external_process as external
from pathlib import Path
from startup_runtime import resolve_tool
from PIL import Image,ImageOps
EXTS={'.png','.jpg','.jpeg','.gif','.webp','.bmp','.mp4','.webm','.mov','.mkv','.avi','.m4v'}
FLAGS=0x08000000 if os.name=='nt' else 0
def probe(path):
    try:
        with Image.open(path) as im:
            frames=getattr(im,'n_frames',1);duration=0
            if frames>1:
                for i in range(min(frames,10000)):im.seek(i);duration+=max(10,im.info.get('duration',100))/1000
            return dict(width=im.width,height=im.height,duration=duration,still=frames==1,frames=frames,format=im.format)
    except (OSError,ValueError):pass
    exe=resolve_tool('ffprobe')
    if not exe:raise RuntimeError('FFprobe not found (included with full FFmpeg).')
    p=external.run([exe,'-v','error','-select_streams','v:0','-show_entries','stream=width,height,duration:format=duration,format_name','-of','json',str(path)],capture_output=True,timeout=12,creationflags=FLAGS,check=True);j=json.loads(p.stdout);s=j['streams'][0];fmt=j.get('format',{});duration=s.get('duration') or fmt.get('duration') or 0
    try:duration=float(duration)
    except (ValueError,TypeError):duration=0
    return dict(width=int(s['width']),height=int(s['height']),duration=duration,still=False,frames=None,format=fmt.get('format_name','Video'))
def thumb(path,size=(220,105)):
    try:
        with Image.open(path) as im:im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail(size);return im.copy()
    except (OSError,ValueError):pass
    ff=resolve_tool('ffmpeg')
    if not ff:return None
    import io
    try:
        p=external.run([ff,'-nostdin','-v','error','-threads','1','-i',str(path),'-frames:v','1','-vf',f'scale={size[0]}:{size[1]}:force_original_aspect_ratio=decrease','-f','image2pipe','-vcodec','png','pipe:1'],capture_output=True,timeout=8,creationflags=FLAGS,check=True)
        with Image.open(io.BytesIO(p.stdout)) as im:return im.convert('RGB')
    except (OSError,ValueError,subprocess.SubprocessError):return None
def crop_box(w,h,left,top,right,bottom):
    if left+right>=98 or top+bottom>=98:raise ValueError('Crop must retain at least 2% of width and height.')
    return (round(w*left/100),round(h*top/100),w-round(w*right/100),h-round(h*bottom/100))
def framing_filter(size,fit):
    w,h=size
    if fit=='Stretch':return f'scale={w}:{h}:flags=lanczos'
    if fit=='Contain':return f'scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black'
    return f'scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}'
def make_copy(src,dst,opts,cancel=None):
    src,dst=Path(src),Path(dst);meta=probe(src);w,h=meta['width'],meta['height'];size=(int(opts['width']),int(opts['height']))
    from display_geometry import valid_size
    if not valid_size(size):raise ValueError('Display dimensions exceed supported limits.')
    left,top,right,bottom=[int(opts.get(k,0)) for k in ('left','top','right','bottom')];x,y,x2,y2=crop_box(w,h,left,top,right,bottom);fit=opts.get('fit','Fill')
    if meta['still']:
        with Image.open(src) as s:
            im=ImageOps.exif_transpose(s).convert('RGB');x,y,x2,y2=crop_box(im.width,im.height,left,top,right,bottom);im=im.crop((x,y,x2,y2))
            if fit=='Stretch':im=im.resize(size,Image.Resampling.LANCZOS)
            elif fit=='Contain':
                im=ImageOps.contain(im,size,Image.Resampling.LANCZOS);bg=Image.new('RGB',size,'black');bg.paste(im,((size[0]-im.width)//2,(size[1]-im.height)//2));im=bg
            else:im=ImageOps.fit(im,size,Image.Resampling.LANCZOS)
            im.save(dst,'PNG',optimize=True)
        return
    ff=resolve_tool('ffmpeg')
    if not ff:raise RuntimeError('FFmpeg is required.')
    start=max(0,float(opts.get('start',0)));end=float(opts.get('end',0)) or (meta['duration'] if meta['duration'] else start+30)
    if meta['duration']>0:end=min(end,meta['duration'])
    if end<=start:raise ValueError('End must be later than start.')
    loop=opts.get('loop','Forward');speed=max(.25,min(4,float(opts.get('speed',100))/100));fps=max(2,min(12,int(opts.get('fps',8))));duration=end-start
    if duration>180:raise ValueError('Trim the source to 180 seconds or less per optimized clip.')
    if loop!='Forward' and duration/speed>30:raise ValueError('Reverse and ping-pong require at most 30 seconds of output before repetition.')
    # Scale and reduce frame rate BEFORE reverse buffering. Limit reverse memory.
    f=f'trim=start={start:.4f}:end={end:.4f},setpts=(PTS-STARTPTS)/{speed:.5f},crop={max(1,x2-x)}:{max(1,y2-y)}:{x}:{y},fps={fps},{framing_filter(size,fit)},setsar=1'
    args=[ff,'-y','-nostdin','-v','error','-threads','2','-i',str(src),'-an','-filter_complex_threads','1','-filter_threads','1']
    if loop=='Ping-pong':graph=f'[0:v]{f},split[a][b];[b]reverse,setpts=PTS-STARTPTS[r];[a][r]concat=n=2:v=1:a=0[v]'
    else:graph=f'[0:v]{f}'+(',reverse,setpts=PTS-STARTPTS' if loop=='Reverse' else '')+'[v]'
    if dst.suffix.lower()=='.gif':
        graph+=';[v]split[s0][s1];[s0]palettegen=max_colors=192[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3[out]'
        args+=['-filter_complex',graph,'-map','[out]','-loop','0',str(dst)]
    else:
        quality=max(16,min(38,int(opts.get('crf',24))))
        args+=['-filter_complex',graph,'-map','[v]','-c:v','libx264','-preset','veryfast','-crf',str(quality),'-pix_fmt','yuv420p' if all(n%2==0 for n in size) else 'yuv444p','-movflags','+faststart',str(dst)]
    import tempfile
    with tempfile.TemporaryFile() as log:
        proc=external.popen(args,stdout=subprocess.DEVNULL,stderr=log,creationflags=FLAGS);deadline=time.monotonic()+180
        try:
            while proc.poll() is None:
                if cancel is not None and cancel.is_set():raise RuntimeError('Canceled')
                if time.monotonic()>deadline:raise RuntimeError('Optimization timed out')
                time.sleep(.07)
            if proc.returncode!=0:
                log.seek(0);raise RuntimeError(log.read(1500).decode(errors='replace') or 'FFmpeg optimization failed')
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    if not dst.is_file() or not dst.stat().st_size:raise RuntimeError('No optimized file produced')
