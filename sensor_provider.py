"""Private local hardware readings; no HTTP unless explicitly selecting legacy."""
from __future__ import annotations
import json,os,queue,subprocess,threading,urllib.request
import external_process as external
from pathlib import Path
from sentinel_runtime import read_json,CREATE_FLAGS
BASE=Path(__file__).resolve().parent
LIMIT=4*1024*1024
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def helper_path():
    # Source app and frozen one-folder app both package this directory alongside app data.
    p=BASE/'sensor-helper'/'TowerLCD.Sensors.exe'
    return p if p.is_file() else None

def provider_mode(root):
    v=(read_json(Path(root)/'sensor-provider.json',{}) or {}).get('mode','private')
    return v if v in ('private','legacy','off') else 'private'

def legacy_tree(opener=None):
    # Fixed local-only endpoint with no proxy or redirects; never discover LAN IPs.
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open
    with opener('http://127.0.0.1:8085/data.json',timeout=2) as r:
        raw=r.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('Sensor response too large')
    tree=json.loads(raw)
    if not isinstance(tree,dict):raise ValueError('Invalid sensor data')
    return tree

class PrivateReader:
    """One child process per active sensor lease. Bound responses and timeouts."""
    def __init__(self,path=None,popen=external.popen,timeout=3,startup_timeout=12):
        self.path=path;self.popen=popen;self.timeout=timeout;self.startup_timeout=startup_timeout
        self.proc=None;self.responses=None;self.thread=None
    def _start(self):
        path=self.path or helper_path()
        if not path:raise RuntimeError('Integrated hardware monitor is not installed.')
        proc=self.popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                        cwd=str(Path(path).parent),creationflags=CREATE_FLAGS,bufsize=0)
        responses=queue.Queue(maxsize=1)
        self.proc=proc;self.responses=responses
        def reader():
            try:
                # Buffered stream supports bounded lines even if child misbehaves.
                import io
                stream=io.BufferedReader(proc.stdout)
                while True:
                    data=stream.readline(LIMIT+1)
                    if not data or len(data)>LIMIT or not data.endswith(b'\n'):
                        raise ValueError('Hardware monitor closed or returned an invalid response')
                    responses.put_nowait(data)
            except Exception as e:
                try:responses.put_nowait(e)
                except queue.Full:pass
        self.thread=threading.Thread(target=reader,daemon=True);self.thread.start()
    def read(self):
        first=self.proc is None
        try:
            if first:self._start()
            self.proc.stdin.write(b'sample\n');self.proc.stdin.flush()
            item=self.responses.get(timeout=self.startup_timeout if first else self.timeout)
            if isinstance(item,Exception):raise item
            reply=json.loads(item)
            if not isinstance(reply,dict) or not reply.get('ok') or reply.get('protocol')!=1:
                raise RuntimeError(str(reply.get('error','Invalid sensor protocol'))[:180] if isinstance(reply,dict) else 'Invalid sensor response')
            tree=reply.get('tree')
            if not isinstance(tree,dict):raise ValueError('Invalid hardware tree')
            meta={'source':'Integrated (private)','elevated':bool(reply.get('elevated')),'warnings':reply.get('warnings',[])}
            return tree,meta
        except queue.Empty:
            self.close();raise TimeoutError('Integrated hardware monitor did not respond.') from None
        except Exception:
            self.close();raise
    def close(self):
        proc=self.proc
        self.proc=None;self.responses=None
        if not proc:return
        try:proc.stdin.close()
        except OSError:pass
        try:proc.wait(timeout=.8)
        except subprocess.TimeoutExpired:
            try:proc.terminate();proc.wait(timeout=1)
            except (OSError,subprocess.TimeoutExpired):
                try:proc.kill();proc.wait(timeout=1)
                except (OSError,subprocess.TimeoutExpired):pass
        if self.thread:self.thread.join(timeout=.2)
        try:proc.stdout.close()
        except OSError:pass
class SensorProvider:
    def __init__(self,root,reader=None,opener=None):
        self.root=Path(root);self.reader=reader or self._reader();self.opener=opener;self.mode=None
    @staticmethod
    def _reader():
        from bridge_runtime import bridge_info,BridgeReader
        info=bridge_info()
        return BridgeReader(info) if info else PrivateReader()
    def read(self):
        mode=provider_mode(self.root)
        if mode!=self.mode:self.reader.close();self.mode=mode
        if mode=='off':raise RuntimeError('Additional hardware monitoring is disabled.')
        if mode=='legacy':return legacy_tree(self.opener),{'source':'Legacy localhost HTTP'}
        return self.reader.read()
    def close(self):self.reader.close()
