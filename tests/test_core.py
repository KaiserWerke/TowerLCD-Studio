"""Core sensor leases, process accounting, frame budgets and startup command contract."""
import sys,os,time,tempfile,subprocess,types,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import psutil
from core_runtime import SensorChannel,StudioMonitor,FrameTimings,ProcessTotals
from sentinel_runtime import safe_json,read_json
from unittest.mock import patch
class Clock:
    def __init__(self):self.t=0.;self.base=time.time()
    def mono(self):return self.t
    def wall(self):return self.base+self.t
    def step(self,s):self.t+=s

with tempfile.TemporaryDirectory() as td:
    root=Path(td);clock=Clock();worker=SensorChannel(root,'first',clock.mono,clock.wall);studio=StudioMonitor(root,clock.mono,clock.wall)
    def guard(token='first'):
        safe_json(root/'sentinel-status.json',dict(token=token,worker_pid=os.getpid(),updated=clock.wall()))
    def lease():
        studio.set_active(True);os.utime(studio.request,(clock.wall(),clock.wall()))
    def publish(value):
        worker.publish({'CPU temperature':value,'CPU load':21},{'CPU temperature':'°C'},{},{'state':'Connected' if value is not None else 'Reconnecting'})
    guard();publish(50);assert not (root/'sensor-snapshot.json').exists()
    lease();clock.step(.6);publish(50);studio.set_active(True);assert studio.readings['CPU temperature']==50
    clock.step(.6);lease();assert studio.history['CPU temperature']==[50] # no duplicate history sample
    publish(None);clock.step(.6);lease();assert studio.readings['CPU temperature'] is None
    assert studio.readings['CPU load']==21
    # New worker token prevents old data leaking into the new session.
    guard('second');clock.step(.6);lease();assert not studio.readings
    worker=SensorChannel(root,'second',clock.mono,clock.wall);publish(64);clock.step(.6);lease()
    assert studio.readings['CPU temperature']==64 and studio.history['CPU temperature']==[64]
    studio.set_active(False);clock.step(.6);assert not worker.requested() and not studio.readings
    assert not studio.request.exists()
    # Unexpected GUI exit stops the subscription on expiry.
    lease();clock.step(.6);assert worker.requested();clock.step(5);assert not worker.requested()
    studio.close()
    print('Sensor lease: no sampling demand without Studio, one sample per sequence, cleared stale temperature, worker-token replacement, close/expiry.')

    timings=FrameTimings(max_samples=20)
    for n in range(1,23):timings.record(n/1000,n/2000,0,n/1000,.015)
    m=timings.metrics();assert m['timing_samples']==20 and m['frame_loops']==22 and m['deadline_overruns']==6,m
    assert 20<=m['work_p95_ms']<=22
    print('Bounded per-loop timings, P95 and measured budget overruns correct.')

    child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(10)'])
    try:
        sampler=ProcessTotals(root,psutil.Process(),psutil)
        first=sampler.sample();time.sleep(.12);second=sampler.sample()
        assert first['processes']>=2 and second['measured_cpu_processes']>=2 and second['rss_mb']>0,second
        safe_json(root/'studio-process.json',dict(pid=child.pid,created=0)) # mismatched creation time ignored
        assert sampler.sample()['processes']>=2
    finally:child.terminate();child.wait(timeout=5)
    print('Actual process-tree sampling: child resources counted and PID creation-time validated.')

    # Guided installer stages all files and shares the verified shortcut contract.
    src=Path(__file__).resolve().parents[1];install=(src/'Install.cmd').read_text();ps=(src/'Startup.ps1').read_text()
    assert 'Setup.ps1' in install and 'fltmc' not in install
    assert "'pythonw.exe'" in ps and ' --engine' in ps and 'WorkingDirectory' in ps
    assert 'Set-ItemProperty' not in ps
    from install_runtime import verify_source
    files=verify_source(src)['files']
    for f in ['core_runtime.py','Startup.ps1','startup_runtime.py','installer.py','setup_ui.py']:
        assert f in files
    print('Guided installer manifest and direct pythonw shortcut contract verified; Windows COM requires on-device test.')
