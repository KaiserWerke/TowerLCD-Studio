"""Portable supervisor subprocess integration test (mock worker, no hardware).
Worker crash, manual reconnect, foreign process safety, orphan cleanup.
"""
import json,os,subprocess,sys,tempfile,time
from pathlib import Path
import psutil
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from sentinel_runtime import request_restart,read_json
from assurance_runtime import set_safe_mode,safe_state

def until(fn,timeout=18):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        val=fn()
        if val:return val
        time.sleep(.15)
    raise AssertionError('Timed out waiting for supervisor state')

with tempfile.TemporaryDirectory() as td:
    root=Path(td);script=root/'mock_worker.py';script.write_text('''
import time,sys,os
from pathlib import Path
from sentinel_runtime import HealthReporter,supervisor,watch_parent
root=Path(__file__).parent
if '--engine' in sys.argv:supervisor(root,__file__)
elif '--tray' in sys.argv:pass
else:
    watch_parent(int(sys.argv[sys.argv.index('--parent')+1]),float(sys.argv[sys.argv.index('--parent-created')+1]))
    h=HealthReporter(root,sys.argv[sys.argv.index('--token')+1])
    while True:h.pulse('Playing');time.sleep(.1)
''')
    env={**os.environ,'PYTHONPATH':str(BASE)}
    proc=subprocess.Popen([sys.executable,str(script),'--engine'],env=env)
    unrelated=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])
    workers=[]
    def state():
        try:
            g=json.loads((root/'sentinel-status.json').read_text());h=json.loads((root/'engine-health.json').read_text())
            return g if g.get('worker_pid') and g.get('token')==h.get('token') else None
        except (OSError,ValueError):return None
    try:
        a=until(state);workers.append(a['worker_pid'])
        psutil.Process(a['worker_pid']).kill()
        def recovered():
            g=state()
            return g if g and g['worker_pid']!=a['worker_pid'] else None
        b=until(recovered);workers.append(b['worker_pid']);assert b['last_recovery']=='Worker exited'
        # Manual safe mode stops a real owned worker and persists on disk.
        set_safe_mode(root,True)
        until(lambda:(read_json(root/'sentinel-status.json',{}) or {}).get('state')=='Safe mode')
        assert not (read_json(root/'sentinel-status.json',{}) or {}).get('worker_pid')
        assert safe_state(root)['active']
        set_safe_mode(root,False)
        c=until(state);workers.append(c['worker_pid'])
        # Repeated early exits -> safe mode; do not repeatedly relaunch.
        for i in range(3):
            old=c['worker_pid'];psutil.Process(old).kill()
            if i<2:
                def next_worker():
                    g=state()
                    return g if g and g['worker_pid']!=old else None
                c=until(next_worker);workers.append(c['worker_pid'])
        until(lambda:(read_json(root/'sentinel-status.json',{}) or {}).get('state')=='Safe mode')
        assert safe_state(root)['reason']=='Repeated worker failures'
        time.sleep(2);assert not (read_json(root/'sentinel-status.json',{}) or {}).get('worker_pid')
        assert unrelated.poll() is None
        set_safe_mode(root,False);d=until(state);workers.append(d['worker_pid'])
        print('Real supervisor enters/exits manual safe mode, detects a real three-crash loop, holds stopped, resumes explicitly and leaves unrelated process untouched.')
    finally:
        proc.terminate();proc.wait(timeout=5)
        unrelated.terminate();unrelated.wait(timeout=5)
        # Mock worker parent guard exits when supervisor dies; a zombie is no longer running.
        until(lambda:all(not psutil.pid_exists(pid) or psutil.Process(pid).status()==psutil.STATUS_ZOMBIE for pid in workers),timeout=8)
        print('Parent-loss cleanup: no live mock playback workers remain.')
