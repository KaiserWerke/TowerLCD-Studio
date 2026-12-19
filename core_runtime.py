"""Demand-based, single-owner sensor telemetry and bounded performance metrics."""
import os,time,math
from collections import deque
from pathlib import Path
from sentinel_runtime import read_json,safe_json

DEMAND_TTL=4.
SNAPSHOT_TTL=5.

class SensorChannel:
    """Worker-side publisher. The GUI never polls LibreHardwareMonitor itself."""
    def __init__(self,root,token,clock=time.monotonic,wall=time.time):
        self.root=Path(root);self.token=token;self.clock=clock;self.wall=wall
        self.next_check=-1.;self.demand=False;self.seq=0
    def requested(self):
        now=self.clock()
        if now>=self.next_check:
            self.next_check=now+.5
            try:self.demand=0<=self.wall()-(self.root/'studio-sensors.request').stat().st_mtime<DEMAND_TTL
            except OSError:self.demand=False
        return self.demand
    def publish(self,readings,units,meta,health):
        if not self.requested():return
        self.seq+=1
        # Transfer only the latest sample; Studio builds its own bounded history.
        safe_json(self.root/'sensor-snapshot.json',dict(pid=os.getpid(),token=self.token,seq=self.seq,
            updated=self.wall(),readings=readings,units=units,meta=meta,health=health))

class StudioMonitor:
    """GUI-side subscription with a renewable lease and stale-data rejection.
    No network, hardware calls, external process or sampling thread."""
    def __init__(self,root,clock=time.monotonic,wall=time.time):
        self.root=Path(root);self.clock=clock;self.wall=wall;self.active=False;self.next_poll=-1.;self.next_lease=-1.;self.last_sample=None
        self.request=self.root/'studio-sensors.request';self.clear('Connecting')
    def clear(self,state):
        self.readings={};self.history={};self.units={};self.meta={};self.values=[None]*4
        self.health={'state':state};self.snapshot=({}, {}, {});self.last_sample=None
    def set_active(self,active):
        if not active:
            if self.active:
                try:self.request.unlink(missing_ok=True)
                except OSError:pass
                self.clear('Inactive')
            self.active=False;self.next_lease=self.next_poll=-1.;return
        self.active=True;now=self.clock()
        if now>=self.next_lease:
            self.next_lease=now+1.
            try:self.request.touch()
            except OSError:pass
        if now<self.next_poll:return
        self.next_poll=now+.5
        guard=read_json(self.root/'sentinel-status.json',{}) or {}
        d=read_json(self.root/'sensor-snapshot.json',{}) or {}
        valid=(guard.get('token') and d.get('token')==guard.get('token') and d.get('pid')==guard.get('worker_pid') and isinstance(d.get('seq'),int)
               and 0<=self.wall()-guard.get('updated',0)<SNAPSHOT_TTL and 0<=self.wall()-d.get('updated',0)<SNAPSHOT_TTL)
        if not valid:
            self.clear('Waiting for sensor worker');return
        stamp=(d['token'],d['seq'])
        if stamp==self.last_sample:return
        if self.last_sample and self.last_sample[0]!=stamp[0]:self.history={}
        self.last_sample=stamp
        self.readings=d.get('readings',{});self.units=d.get('units',{});self.meta=d.get('meta',{});self.health=d.get('health',{})
        self.history={k:(self.history.get(k,[])+[self.readings.get(k)])[-600:] for k in set(self.history)|set(self.readings)}
        self.values=[self.readings.get(k) for k in ('CPU temperature','CPU load','GPU temperature','GPU load')]
        self.snapshot=(self.readings,self.history,self.units)
    def close(self):self.set_active(False)

class FrameTimings:
    def __init__(self,max_samples=120):
        self.samples=deque(maxlen=max_samples);self.overruns=0;self.loops=0
    def record(self,decode,render,usb,total,budget):
        self.samples.append(tuple(max(0,x)*1000 for x in (decode,render,usb,total)))
        self.loops+=1
        if total>budget+.001:self.overruns+=1
    def metrics(self):
        if not self.samples:return {}
        def percentile(i):
            a=sorted(x[i] for x in self.samples);return round(a[max(0,math.ceil(len(a)*.95)-1)],2)
        return dict(decode_p95_ms=percentile(0),render_p95_ms=percentile(1),usb_p95_ms=percentile(2),
                    work_p95_ms=percentile(3),deadline_overruns=self.overruns,frame_loops=self.loops,timing_samples=len(self.samples))

class ProcessTotals:
    """Measure supervisor descendants plus a validated, independently opened Studio.
    Values are CPU percent in logical-core units, summed working sets (not unique RAM).
    """
    def __init__(self,root,process,ps,clock=time.monotonic,script=None):
        self.root=Path(root);self.process=process;self.ps=ps;self.clock=clock;self.known={};self.script=os.path.normcase(os.path.abspath(script)) if script else None
    def owned(self,p):
        if self.script is None or p.pid==self.process.pid:return True
        try:
            name=p.name().lower().removesuffix('.exe')
            if name in ('ffmpeg','ffprobe','towerlcd.sensors'):return True
            return any(os.path.normcase(os.path.abspath(x))==self.script for x in p.cmdline()[:3])
        except (self.ps.Error,OSError,ValueError):return False
    def sample(self):
        ps=self.ps;procs={}
        try:
            for p in [self.process]+self.process.children(recursive=True):
                if self.owned(p):procs[p.pid]=p
        except (ps.Error,OSError):return {}
        try:
            d=read_json(self.root/'studio-process.json',{}) or {};p=ps.Process(int(d['pid']))
            if abs(p.create_time()-float(d['created']))<.01 and self.owned(p):
                for q in [p]+p.children(recursive=True):
                    if self.owned(q):procs[q.pid]=q
        except (KeyError,TypeError,ValueError,ps.Error,OSError):pass
        known={};cpu=ram=0.;count=valid_cpu=0;roles={}
        for pid,p in procs.items():
            try:
                ident=(pid,p.create_time());old=self.known.get(ident)
                if old is None:p.cpu_percent(None)
                else:p=old;cpu+=p.cpu_percent(None);valid_cpu+=1
                mb=p.memory_info().rss/2**20;ram+=mb;count+=1;known[ident]=p
                key='FFmpeg' if p.name().lower().removesuffix('.exe') in ('ffmpeg','ffprobe') else 'TowerLCD'
                roles[key]=round(roles.get(key,0.)+mb,2)
            except (ps.Error,OSError):pass
        self.known=known
        return dict(updated=time.time(),cpu_pct=round(cpu,2) if valid_cpu else None,rss_mb=round(ram,1) if count else None,
                    processes=count,measured_cpu_processes=valid_cpu,ffmpeg_rss_mb=roles.get('FFmpeg',0.))
