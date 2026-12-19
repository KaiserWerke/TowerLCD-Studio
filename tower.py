import ctypes, json, os, sys, time, io, subprocess, shutil, logging, threading
from pathlib import Path
if __name__=='__main__' and '--recovery' in sys.argv:
    from assurance_recovery import run
    run(Path(os.environ['LOCALAPPDATA'])/'TowerLCD')
    raise SystemExit(0)
if __name__=='__main__' and '--self-test' in sys.argv:
    from release_selftest import run
    raise SystemExit(run(sys.argv[sys.argv.index('--self-test')+1]))
if __name__=='__main__' and ('--engine' in sys.argv or '--tray' in sys.argv):
    from sentinel_runtime import supervisor,watch_parent
    root=Path(os.environ['LOCALAPPDATA'])/'TowerLCD';root.mkdir(exist_ok=True)
    if '--engine' in sys.argv:supervisor(root,__file__)
    else:
        watch_parent(int(sys.argv[sys.argv.index('--parent')+1]),float(sys.argv[sys.argv.index('--parent-created')+1]))
        from sentinel_ui import tray_main
        tray_main(root,__file__)
    raise SystemExit(0)
from logging.handlers import RotatingFileHandler
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageOps, ImageDraw, ImageFont
import urllib.request, psutil
from display_devices import make_device,read_target,heartbeat,delivered,PHYSICAL,VIRTUAL,is_virtual,output_scene,target_size
from sentinel_runtime import save_config,HealthReporter,watch_parent,single_instance,atomic_json,read_json,latest_saved
ROOT=Path(os.environ['LOCALAPPDATA'])/'TowerLCD'; ROOT.mkdir(exist_ok=True)
CONFIG=ROOT/'settings.json'
logging.basicConfig(handlers=[RotatingFileHandler(ROOT/('playback.log' if '--worker' in sys.argv else 'studio.log'),maxBytes=500000,backupCount=2)],level=logging.INFO,format='%(asctime)s %(message)s')
def load():
    if not CONFIG.exists():return {}
    data=read_json(CONFIG)
    if data is None:
        # Read-only fallback for reopening Studio after a damaged settings file.
        # The engine never silently overwrites it; restore or Apply intentionally.
        logging.warning('Settings invalid; loading latest backup into Studio for review')
        return latest_saved(ROOT,'settings.json')
    return data
def save(c):
    save_config(CONFIG,c)
class Monitor:
    """One-second sampling; coherent snapshots and an idle switch for pure media/clocks."""
    def __init__(self,active=True,channel=None):
        self.channel=channel;self.values=[None]*4;self.readings={};self.history={};self.units={};self.meta={}
        self.snapshot=({}, {}, {});self.stop=threading.Event();self.wake=threading.Event()
        self.lock=threading.Lock();self.active=active;self.generation=0;self.health={'state':'Connecting' if active else 'Inactive','last_ok':None,'sensor_count':0}
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def set_active(self,active):
        active=bool(active)
        with self.lock:
            if self.active==active:return
            self.active=active;self.generation+=1;self.health={**self.health,'state':'Connecting' if active else 'Inactive'}
            if not active:
                self.values=[None]*4;self.readings={};self.history={};self.units={};self.meta={}
                self.snapshot=({}, {}, {})
        self.wake.set()
    def run(self):
        from sensor_data import parse_lhm,system_metrics,SYSTEM_UNITS,BASE_UNITS
        from sensor_provider import SensorProvider,provider_mode
        provider=SensorProvider(ROOT)
        previous=None;last_generation=-1;history={};last_ok=None;failures=0;next_probe=0;last_mode=None
        while not self.stop.is_set():
            with self.lock:active=self.active;generation=self.generation
            if active:
                if generation!=last_generation:
                    previous=None;history={};psutil.cpu_percent(None);last_generation=generation;failures=0;next_probe=0
                try:
                    readings,previous=system_metrics(psutil,previous);units=dict(SYSTEM_UNITS,**BASE_UNITS);meta={}
                    from sensor_data import infer_unit
                    from nexus_sources import readings_from_sources
                    readings.update(readings_from_sources(ROOT));units.update({k:infer_unit(k) for k in readings})
                    for k in BASE_UNITS:readings.setdefault(k,None)
                    mode=provider_mode(ROOT)
                    if last_mode!=mode:provider.close();last_mode=mode;next_probe=0;failures=0;last_ok=None
                    sensor_state='Windows metrics only' if mode=='off' else 'Reconnecting';count=0;source_info={'source':{'private':'Integrated (private)','legacy':'Legacy localhost HTTP','off':'Windows only'}[mode]}
                    if mode!='off' and time.monotonic()>=next_probe:
                        try:
                            data,source_info=provider.read()
                            raw,raw_units,meta=parse_lhm(data);readings.update(raw);units.update(raw_units)
                            last_ok=time.time();failures=0;count=len(raw);sensor_state='Connected' if count else 'No hardware readings';next_probe=0
                        except Exception as exc:
                            source_info['sensor_error']=str(exc)[:180];failures+=1;next_probe=time.monotonic()+min(5,failures)
                    # Never retain old temperatures when the sensor endpoint drops.
                    # Independent system metrics continue on every cycle.
                    history={k:(history.get(k,[])+[readings.get(k)])[-600:] for k in set(history)|set(readings)}
                    with self.lock:
                        if self.active and self.generation==generation:
                            self.values=[readings.get(k) for k in BASE_UNITS];self.readings=readings;self.units=units;self.meta=meta;self.history=history
                            self.snapshot=(readings,history,units);self.health={'state':sensor_state,'last_ok':last_ok,'sensor_count':count,**source_info}
                            if self.channel:self.channel.publish(readings,units,meta,self.health)
                except Exception:logging.exception('Sensor sampling failed')
            else:provider.close()
            self.wake.wait(1);self.wake.clear()
        provider.close()
    def close(self):self.stop.set();self.wake.set()

def StudioMonitor():
    from core_runtime import StudioMonitor as Proxy
    return Proxy(ROOT)

def engine(token=''):
    from contextlib import ExitStack,nullcontext
    from assurance_runtime import safe_state,set_safe_mode
    from profile_rules import Runtime
    from lcd_trial import Trial
    from nexus_music import MusicMonitor
    from nexus_sources import Sources
    from home_runtime import FrameMirror
    from core_runtime import SensorChannel
    mirror=FrameMirror(ROOT,token);trial=Trial(ROOT,observer=mirror.frame)
    from velocity_runtime import ConfigReader,effective_playback,PerformanceStats
    from velocity_render import needs_sensors
    from display_orientation import projected
    from media_pipeline import media_identity,SharedMediaCache
    ctypes.windll.kernel32.CreateMutexW.restype=ctypes.c_void_p
    ctypes.windll.kernel32.CloseHandle.argtypes=[ctypes.c_void_p]
    mutex=ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\TowerLCDPlaybackV1')
    if not mutex:raise OSError('Cannot acquire playback mutex')
    if ctypes.windll.kernel32.GetLastError()==183:
        ctypes.windll.kernel32.CloseHandle(mutex);return
    from spectrum import AudioMonitor,needs_audio
    audio=AudioMonitor(ROOT);runtime=Runtime(ROOT,psutil);music=MusicMonitor(ROOT);sources=Sources(ROOT);sensor_channel=SensorChannel(ROOT,token);monitor=Monitor(active=False,channel=sensor_channel);reader=ConfigReader(CONFIG)
    stats=PerformanceStats(ROOT,psutil.Process());health=HealthReporter(ROOT,token);health.monitor=monitor;media_cache=SharedMediaCache();health.media_cache=media_cache;failures=0;risk_failures=0;seen_frames=(0,0);previous=None;previous_name='';connections=ExitStack();active_lcd=None
    target=None
    def close_output():
        nonlocal active_lcd
        try:connections.close()
        finally:
            active_lcd=None;health.connection_closed()
    def open_output():
        nonlocal active_lcd
        if active_lcd is None:
            health.pulse('Connecting LCD' if target==PHYSICAL else 'Opening virtual LCD',True)
            active_lcd=connections.enter_context(make_device(target))
            health.connection_opened()
        return active_lcd
    health.pulse('Starting',True)
    try:
        while True:
            try:
                if safe_state(ROOT)['active']:
                    close_output();monitor.set_active(False);audio.set_active(False)
                    health.pulse('Paused');time.sleep(.5);continue
                selected=read_target(ROOT)
                if selected!=target:
                    close_output();previous=None;previous_name='';failures=0
                    trial.last_payload=None;trial.last_scene={};trial.last_name=''
                    target=selected;health.set_target(target);mirror.set_target(target);seen_frames=(0,0)
                health.pulse('Loading settings');base=reader.read();name,c=runtime.resolve(base,music.snapshot,monitor.snapshot[0]);c={**c,"display_size":list(target_size(target))};health.profile=name
                if not base.get('enabled',True) or not c.get('fps') or (not c.get('media') and c.get('mode') not in ('Dashboard','Music')):
                    close_output();previous=None;monitor.set_active(sensor_channel.requested());audio.set_active(False)
                    pending=trial.poll()
                    if pending and not pending.get('cancel'):
                        try:
                            panel=open_output()
                            try:
                                trial.show(pending,panel,monitor,health,c,lambda:reader.read() is not base or read_target(ROOT)!=target)
                            finally:close_output()
                        except Exception as exc:
                            trial.report(pending,'Failed',error=str(exc)[:180]);logging.exception('Idle trial failed')
                    health.error='';health.error_type='';health.retry_in=0;health.pulse('Paused' if not base.get('enabled',True) else 'Waiting for design');stats.report(name,c,None,0,status='Stopped',force=stats.last_status!='Stopped');time.sleep(.5);continue
                c=effective_playback(c,name);scene=projected(c);scene_sensors=needs_sensors(scene);monitor.set_active(scene_sensors or runtime.needs_thermal() or sensor_channel.requested());audio.set_active(needs_audio(scene))
                media=c.get('media','') if c.get('mode') not in ('Dashboard','Music') else ''
                media_stamp=media_identity(media) if media else None;next_media_check=time.monotonic()+.5;next_activity_check=0.;activity_matches=True;next_target_check=0.;target_matches=True
                # Parse configurations only on file changes. A profile switch or an
                # effective settings change still interrupts the active session.
                def unchanged():
                    nonlocal next_media_check,next_activity_check,activity_matches,next_target_check,target_matches
                    if time.monotonic()>=next_target_check:
                        next_target_check=time.monotonic()+.25;target_matches=read_target(ROOT)==target
                    if not target_matches:return False
                    monitor.set_active(scene_sensors or runtime.needs_thermal() or sensor_channel.requested())
                    if media and time.monotonic()>=next_media_check:
                        next_media_check=time.monotonic()+.5
                        if media_identity(media)!=media_stamp:return False
                    now=reader.read()
                    if now is not base:return False
                    if time.monotonic()>=next_activity_check:
                        next_activity_check=time.monotonic()+.2
                        new_name,new_c=runtime.resolve(now,music.snapshot,monitor.snapshot[0]);new_c={**new_c,"display_size":c["display_size"]}
                        activity_matches=new_name==name and effective_playback(new_c,new_name)==c
                    return activity_matches
                def try_override(panel):
                    pending=trial.poll()
                    if pending and not pending.get('cancel'):
                        duration=trial.show(pending,panel,monitor,health,scene,lambda:reader.read() is not base or read_target(ROOT)!=target)
                        slides=getattr(runtime,'playlist',None)
                        if slides and slides.deadline is not None and name.startswith('Slide '):slides.deadline+=duration
                        return True
                    return False
                blend_from=previous if name.startswith('Slide ') and previous_name.startswith('Slide ') and previous_name!=name else None
                # Keep the exclusive native HID session across Apply, automatic
                # profile changes, music, and playlists. Compatibility retains
                # the old per-design connection policy for ordinary scenes.
                keep=(c.get('performance_mode','Adaptive')!='Compatibility' or
                      name.startswith('Slide ') or scene.get('mode')=='Music')
                if not keep:close_output()
                panel=open_output()
                previous=play(scene,monitor,unchanged,name,lcd_factory=lambda:nullcontext(panel),stats=stats,health=health,media_cache=media_cache,blend_from=blend_from,try_override=try_override,trial=trial,music=music,audio=audio,mirror=mirror,reuse_connection=True)
                if not keep:close_output()
                previous_name=name;failures=0;risk_failures=0
            except Exception as exc:
                close_output();previous=None;previous_name=''
                mirror.invalidate()
                # Retry a fresh session, never keep replaying on a failed handle.
                current_frames=(health.frames,health.virtual_frames)
                if current_frames!=seen_frames:failures=0;risk_failures=0;seen_frames=current_frames
                failures+=1;delay=min(15,2**min(4,failures-1));health.failed(exc,delay)
                logging.exception('Playback failed; retrying in %s seconds',delay);monitor.set_active(sensor_channel.requested())
                # Recoverable USB disconnect/busy errors and media failures continue
                # normal reconnects. Repeated invalid config/render errors stop
                # expensive custom playback without overwriting the user's design.
                risk_failures=risk_failures+1 if health.error_type in ('Configuration','Playback') else 0
                if risk_failures>=3:
                    try:set_safe_mode(ROOT,True,'Invalid playback configuration' if health.error_type=='Configuration' else 'Repeated render failures')
                    except OSError:logging.exception('Could not persist safe mode')
                stats.report('',{},None,0,status='Retrying',force=True)
                end=time.monotonic()+delay
                while time.monotonic()<end:
                    monitor.set_active(sensor_channel.requested());health.retry_in=max(0,round(end-time.monotonic()));health.pulse('Retrying')
                    # Respond to a newly saved design or Pause during retry.
                    try:
                        if reader.read() is not locals().get('base') or read_target(ROOT)!=target:break
                    except Exception:pass
                    time.sleep(.5)
    finally:
        close_output();runtime.close();audio.close();music.close();sources.close();monitor.close();ctypes.windll.kernel32.CloseHandle(mutex)

def play(c,monitor,unchanged,name,lcd_factory=None,clock=time.monotonic,sleep=time.sleep,stats=None,decoder_factory=None,health=None,media_cache=None,blend_from=None,try_override=None,trial=None,music=None,audio=None,mirror=None,reuse_connection=False):
    from velocity_render import FrameRenderer,needs_subsecond_ticks,needs_sensors,NATIVE_JPEG_CACHE_BYTES
    from spectrum import needs_audio
    from velocity_runtime import PerformanceStats,should_send
    from core_runtime import FrameTimings
    from media_pipeline import DecodedLoop,ENGINE_CACHE_BYTES,FramePacer
    from playlist import transition
    from nexus_music import render,live_position
    music_mode=c.get("mode")=="Music";layered_music=music_mode and c.get("music_editable");music_pixels=None;music_key=None
    render_config={**c,"mode":"Dashboard"} if layered_music else {**c,"mode":"Media","layers":[]} if music_mode else c
    fade_start=None;last_image=None;blending=blend_from is not None
    adaptive=c.get('performance_mode','Adaptive')!='Compatibility'
    renderer=FrameRenderer(adaptive=adaptive,native_media_cache=True);decoder=None;stream=None;sent=0
    factory=lcd_factory or (lambda:make_device(PHYSICAL))
    if stats is None:stats=PerformanceStats(ROOT,psutil.Process(),clock=clock)
    stats.previous=(0,0,0,0,0);stats.last=clock();stats.timings=FrameTimings()
    try:
        if health:health.pulse('Preparing slide' if blend_from is not None else ('Preparing design' if reuse_connection else ('Opening virtual LCD' if is_virtual(getattr(health,'target',PHYSICAL)) else 'Connecting LCD')),True)
        with factory() as lcd:
            logging.info('v1.0.0-beta.1 Playback scene; profile=%s mode=%s layers=%s policy=%s',name,c.get('mode'),len(c.get('layers',[])),c.get('performance_mode'))
            lastbeat=getattr(lcd,'last_heartbeat',clock()) if clock is time.monotonic else clock();lastsend=None;check_fps=min(c['fps'],4 if needs_sensors(c) else 2) if adaptive and not c.get('profile_fps_override') and not blending and c.get('mode')=='Dashboard' and not needs_subsecond_ticks(c) and not needs_audio(c) else c['fps'];pacer=FramePacer(check_fps,clock,sleep)
            if music_mode and not needs_audio(c) and not c.get('profile_fps_override'):check_fps=min(c['fps'],2 if adaptive else 4);pacer=FramePacer(check_fps,clock,sleep)
            if c.get('mode') not in ('Dashboard','Music'):
                decoder=decoder_factory(c,ENGINE_CACHE_BYTES if adaptive else 0) if decoder_factory else DecodedLoop(c,ENGINE_CACHE_BYTES if adaptive else 0,shared_cache=media_cache if adaptive else None)
                stream=decoder.frames()
            static_pacing=adaptive and not c.get('profile_fps_override') and not needs_subsecond_ticks(c) and not needs_audio(c) and not blending
            slow_still=False
            while unchanged():
                if try_override and try_override(lcd):
                    pacer.deadline=clock();lastbeat=clock();lastsend=None
                    if not unchanged():break
                if health:health.pulse('Decoding media' if stream is not None else 'Rendering')
                loop_start=clock();raw=next(stream) if stream is not None else None;decode_sec=clock()-loop_start
                if decoder and decoder.static and static_pacing and not slow_still:
                    pace=min(c['fps'],4 if needs_sensors(c) else 2);pacer=FramePacer(pace,clock,sleep);slow_still=True
                if music_mode and not layered_music:
                    position=live_position(music.snapshot) if music and c.get('music_progress') else None
                    key=int(position[0]) if position else -1
                    if music_pixels is None or key!=music_key:
                        music_pixels=render(c['music_track'],c,position).tobytes();music_key=key
                    raw=music_pixels
                # Decoder may block on startup; do not send stale content after a switch.
                if not unchanged():break
                readings,history,units=monitor.snapshot
                if health:health.pulse('Rendering')
                track=music.snapshot if music else c.get('music_track',{})
                # Cache only proven, short decoded loops which fit with JPEG headroom.
                # Long videos stream normally without polluting a second cache.
                renderer.loop_cache_enabled=bool(decoder and decoder.cache and len(decoder.cache)>1 and decoder.cache_bytes<=NATIVE_JPEG_CACHE_BYTES*.75)
                render_start=clock();im,changed=renderer.update(raw,render_config,readings,history,units,music=track,audio=audio.snapshot if audio else None)
                frame=im
                if blending:
                    if fade_start is None:fade_start=clock()
                    progress=(clock()-fade_start)/max(.2,c.get('slide_fade',.8))
                    frame=transition(blend_from,im,c.get('slide_transition','Crossfade'),progress)
                    blending=frame is not im;changed=True
                render_sec=clock()-render_start;usb_start=clock();now=clock()
                if now-lastbeat>=2 or (adaptive and not changed and lastsend is not None and now-lastsend>=1 and now-lastbeat>=1):
                    if health:health.pulse('Output heartbeat' if is_virtual(getattr(lcd,'output_target',PHYSICAL)) else 'USB heartbeat')
                    heartbeat(lcd);lastbeat=now
                if should_send(changed,adaptive,lastsend,now):
                    if health:health.pulse('Sending frame')
                    if frame is im:payload=renderer.to_jpeg(c.get('quality',65))
                    else:
                        from display_orientation import usb_image
                        out=io.BytesIO();usb_image(frame,c).save(out,'JPEG',quality=c.get('quality',65));payload=out.getvalue()
                    lcd.send_jpeg(payload,log_frame=False);sent+=1;lastsend=now;last_image=frame
                    if trial:trial.last_payload=payload;trial.last_scene=dict(c);trial.last_name=name
                    if health:delivered(health,lcd)
                    if mirror:mirror.frame(payload,c,name)
                if mirror:mirror.publish()
                stats.timings.record(decode_sec,render_sec,clock()-usb_start,clock()-loop_start,pacer.interval)
                if health:health.pulse('Playing')
                stats.report(name,c,renderer,sent,decoder)
                pacer.wait()
    finally:
        if stream is not None:stream.close()
        if decoder is not None:decoder.cancel()
    return last_image
def launch():
    guard=read_json(ROOT/'sentinel-status.json',{}) or {}
    try:
        if 0<=time.time()-guard.get('updated',0)<4 and psutil.pid_exists(int(guard.get('pid',0))):return
    except (TypeError,ValueError):pass
    from app_launch import app_command
    subprocess.Popen(app_command(__file__,'--engine'),creationflags=0x08000000,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def gui():
    c=load(); w=tk.Tk(); w.title('Tower LCD | Setup'); w.geometry('560x420'); w.configure(padx=20,pady=15)
    media=tk.StringVar(value=c.get('media','')); fps=tk.IntVar(value=c.get('fps',5)); quality=tk.IntVar(value=c.get('quality',65)); rotation=tk.IntVar(value=c.get('rotation',0)); fit=tk.StringVar(value=c.get('fit','Fill'))
    ttk.Label(w,text='Tower LCD',font=('Segoe UI',22)).pack(anchor='w'); ttk.Label(w,text='Choose once. Playback runs in the background.').pack(anchor='w',pady=(0,12))
    ttk.Entry(w,textvariable=media).pack(fill='x'); ttk.Button(w,text='Browse image / GIF / video',command=lambda: media.set(filedialog.askopenfilename() or media.get())).pack(anchor='w',pady=5)
    mode=tk.StringVar(value=c.get('mode','Media'))
    for label,var,values in [('Display mode',mode,['Media','Media + stats','Dashboard']),('FPS',fps,[2,3,5,8,10,12]),('JPEG quality',quality,[40,50,65,75,85]),('Rotation',rotation,[0,90,180,270]),('Fit',fit,['Fill','Contain'])]:
        r=ttk.Frame(w); r.pack(fill='x',pady=3); ttk.Label(r,text=label).pack(side='left'); ttk.Combobox(r,textvariable=var,values=values,state='readonly',width=12).pack(side='right')
    def apply():
        if mode.get()!='Dashboard' and not Path(media.get()).is_file(): messagebox.showerror('Media','Choose a valid file'); return
        source=Path(media.get()); dest=ROOT/('media'+source.suffix.lower());
        if not source.is_file(): dest=''
        elif source.parent.resolve()!=ROOT.resolve():
            temp=ROOT/('incoming'+source.suffix.lower()); shutil.copy2(source,temp); dest=ROOT/(str(time.time_ns())+source.suffix.lower()); temp.replace(dest)
        else: dest=source
        save(dict(media=str(dest),fps=fps.get(),quality=quality.get(),rotation=rotation.get(),fit=fit.get(),mode=mode.get(),enabled=True)); media.set(str(dest)); launch(); messagebox.showinfo('Saved','Playback requested. Close this window; playback continues. Check playback.log if the LCD does not update.')
    r=ttk.Frame(w); r.pack(fill='x',pady=12); ttk.Button(r,text='Save and play',command=apply).pack(side='left'); ttk.Button(r,text='Stop playback',command=lambda: save(dict(load(),enabled=False))).pack(side='left',padx=8); ttk.Button(r,text='Open logs',command=lambda: os.startfile(ROOT)).pack(side='right'); w.mainloop()
if __name__=='__main__':
    if '--worker' in sys.argv:
        watch_parent(int(sys.argv[sys.argv.index('--parent')+1]),float(sys.argv[sys.argv.index('--parent-created')+1]));engine(sys.argv[sys.argv.index('--token')+1])
    else:
        recovery_needed=False
        with single_instance('TowerLCDStudioV1') as acquired:
            if not acquired:atomic_json(ROOT/'show-studio.json',{'request':time.time_ns()})
            else:
                try:
                    import studio
                    studio.gui(sys.modules[__name__])
                except Exception:
                    logging.exception('Studio could not open; offering independent recovery')
                    recovery_needed=True
        if recovery_needed:
            # Start outside the Studio instance guard so the recovery window
            # can hold that guard itself before changing configuration.
            from app_launch import app_command
            subprocess.Popen(app_command(__file__,'--recovery'),creationflags=0x08000000)
