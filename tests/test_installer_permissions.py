"""Simulate Windows AccessDenied on waiting for a terminated process."""
import os,sys
from pathlib import Path
from unittest.mock import patch
import psutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import sentinel_runtime as sr

target=os.path.abspath('tower.py')
class Proc:
    def __init__(self,pid,role,denied=False,stuck=False):
        self.pid=pid
        self.info={'name':'python.exe','cmdline':['python.exe',target,role]}
        self.alive=True;self.denied=denied;self.stuck=stuck
        self.terminated=False
    def is_running(self):return self.alive
    def children(self,recursive=True):return []
    def terminate(self):
        self.terminated=True
        if not self.stuck:self.alive=False
    def wait(self,timeout):
        if self.denied:raise psutil.AccessDenied(self.pid)
        if self.alive:raise psutil.TimeoutExpired(timeout,self.pid)
        return 0

old=Proc(98401,'--engine',denied=True);worker=Proc(98402,'--worker')
unrelated=Proc(98403,'--engine');unrelated.info['cmdline']=['python.exe','some_other_app.py',target]
procs=[old,worker,unrelated]
with patch.object(psutil,'process_iter',lambda *_:[p for p in procs if p.alive]),patch.object(psutil,'pid_exists',lambda pid:any(p.pid==pid and p.alive for p in procs)):
    assert sr.stop_installed(target)
    assert old.terminated and worker.terminated and unrelated.alive
stuck=Proc(98404,'--engine',denied=True,stuck=True)
procs=[stuck,unrelated]
clock=iter(range(1000))
with patch.object(psutil,'process_iter',lambda *_:[p for p in procs if p.alive]),patch.object(psutil,'pid_exists',lambda pid:any(p.pid==pid and p.alive for p in procs)),patch.object(sr.time,'monotonic',lambda:next(clock)),patch.object(sr.time,'sleep',lambda _:None):
    try:
        sr.stop_installed(target)
        raise AssertionError('A process that is still alive must block replacement')
    except RuntimeError as e:
        assert '98404' in str(e) and 'Retry Setup normally' in str(e)
    assert stuck.alive and unrelated.alive
print('Denied wait after exit succeeds; denied wait on live process fails closed with PID and safe instructions; unrelated processes untouched.')
