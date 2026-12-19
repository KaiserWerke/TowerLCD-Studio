"""Regression: updater must never treat a target-path argument as Studio."""
import os,subprocess,sys,tempfile,time
from pathlib import Path
SRC=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SRC))
from sentinel_runtime import stop_installed
with tempfile.TemporaryDirectory() as td:
    target=Path(td)/'tower.py';target.write_text('import time;time.sleep(120)')
    other=Path(td)/'other.py';other.write_text('import time;time.sleep(120)')
    unrelated=subprocess.Popen([sys.executable,str(other),'--engine',str(target)])
    editor=None;worker=None
    try:
        # Exercise the actual CLI that was incorrectly matching itself.
        r=subprocess.run([sys.executable,str(SRC/'sentinel_runtime.py'),'--stop-installed',str(target)],capture_output=True,text=True,timeout=10)
        assert r.returncode==0,r.stdout+r.stderr
        assert unrelated.poll() is None
        worker=subprocess.Popen([sys.executable,str(target),'--worker'])
        editor=subprocess.Popen([sys.executable,str(target)])
        time.sleep(.25)
        r=subprocess.run([sys.executable,str(SRC/'sentinel_runtime.py'),'--stop-installed',str(target)],capture_output=True,text=True,timeout=10)
        assert r.returncode==1 and 'Close TowerLCD Studio' in r.stdout,r.stdout+r.stderr
        assert worker.poll() is None and editor.poll() is None and unrelated.poll() is None
        editor.terminate();editor.wait(timeout=5)
        # Reap our mock child while the separate updater waits for it.
        updater=subprocess.Popen([sys.executable,str(SRC/'sentinel_runtime.py'),'--stop-installed',str(target)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        worker.wait(timeout=5)
        stdout,stderr=updater.communicate(timeout=10)
        assert updater.returncode==0,stdout+stderr
        assert unrelated.poll() is None
        print('Updater CLI ignores its own target argument and unrelated Python processes, correctly detects an open editor, and stops the actual installed worker.')
    finally:
        for proc in (editor,worker,unrelated):
            if proc and proc.poll() is None:proc.terminate();proc.wait(timeout=5)
