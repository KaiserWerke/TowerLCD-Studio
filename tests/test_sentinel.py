"""Deterministic recovery, storage, stale-data and real decoder tests."""
import io,itertools,json,os,sys,tempfile,threading,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sentinel_runtime import *
from media_pipeline import DecodedLoop,SharedMediaCache,FRAME_BYTES
from test_velocity import FakeProcess,A,B

def policy_test():
    p=RestartPolicy(0,1000,timeout=30);p.started_worker(0,'new')
    for t in range(1,30):
        assert p.check(t,1000+t,True,{'token':'old','updated':1000+t}) is None
    assert p.check(30,1030,True,{'token':'old','updated':1030})=='Playback watchdog timeout'
    p.started_worker(30,'right')
    for t in range(31,80):
        assert p.check(t,1000+t,True,{'token':'right','updated':1000+t}) is None
    assert p.check(80,1080,True,{'token':'right','updated':1080},True)=='Manual reconnect'
    assert p.check(81,1081,False,None)=='Worker exited'
    assert p.check(82,1200,True,None)=='Resume / long system pause'
    assert p.check(100,1218,True,None)=='Resume / long system pause'
    assert p.check(101,1219,True,None,resumed=True)=='Resume from sleep'
    p.started_worker(100,'t')
    for t in range(101,131):
        assert p.check(t,1218+t-100,True,{'token':'t','updated':1219,'phase':'Paused'}) is None
    assert p.check(131,1249,True,{'token':'t','updated':1219})=='Playback watchdog timeout'
    print('Watchdog: stale session rejection, alive/exit, manual reconnect, suspend gaps and stalled heartbeat.')
def backup_test(tmp):
    root=Path(tmp);atomic_json(root/'settings.json',{'mode':'Dashboard','enabled':True,'layers':[{'x':5}]})
    first=backup_configs(root,3);assert first==backup_configs(root,3)
    atomic_json(root/'profiles.json',{'designs':{}})
    second=backup_configs(root,3);assert second!=first
    for i in range(5):
        atomic_json(root/'settings.json',{'mode':'Dashboard','enabled':True,'x':i});backup_configs(root,3);time.sleep(.002)
    assert len(list((root/'backups').glob('snapshot-*')))==3
    before=read_json(root/'settings.json');set_enabled(root,False);after=read_json(root/'settings.json')
    assert after=={**before,'enabled':False}
    set_enabled(root,True);assert read_json(root/'settings.json')==before
    request_restart(root);assert read_json(root/'restart-request.json')['token']
    (root/'settings.json').write_text('{broken');assert backup_configs(root) is None
    try:set_enabled(root,True);raise AssertionError('overwrote corrupt file')
    except ValueError:pass
    assert (root/'settings.json').read_text()=='{broken'
    choices=sorted((root/'backups').glob('snapshot-*'),reverse=True);safety=restore_snapshot(root,choices[0]);assert (safety/'settings.json').read_text()=='{broken'
    assert read_json(root/'settings.json')['mode']=='Dashboard'
    print('Backups: deduplication, retention, pre-write snapshot, preserved settings, invalid JSON protection.')
def health_test(tmp):
    root=Path(tmp);h=HealthReporter(root,'test');h.pulse('Connecting LCD',True)
    assert read_json(root/'engine-health.json')['phase']=='Connecting LCD'
    h.failed(RuntimeError('LCD not found'),4)
    d=read_json(root/'engine-health.json');assert d['error_type']=='LCD disconnected' and d['retries']==1
    h.ack();h.pulse('Playing',True);d=read_json(root/'engine-health.json')
    assert d['acknowledged_frames']==1 and d['error']=='' and d['last_ack']
    print('Health records: classified USB failure and successful acknowledgement recovery.')
def cache_test(tmp):
    p=Path(tmp)/'media.gif';p.write_bytes(b'test');c={'media':str(p),'mode':'Media'}
    cache=SharedMediaCache(FRAME_BYTES*2);opens=[]
    def opener(c):opens.append(1);return FakeProcess([A,B])
    def closer(p):p.stdout.close()
    for _ in range(2):
        loop=DecodedLoop(c,FRAME_BYTES*2,opener,closer,shared_cache=cache);g=loop.frames()
        assert list(itertools.islice(g,6))==[A,B]*3;g.close()
    assert len(opens)==1 and cache.hits==1 and cache.size==FRAME_BYTES*2
    p.write_bytes(b'changed media')
    loop=DecodedLoop(c,FRAME_BYTES*2,opener,closer,shared_cache=cache);g=loop.frames();list(itertools.islice(g,6));g.close()
    assert len(opens)==2 and cache.size<=cache.max_bytes
    class BlockedProcess:
        def __init__(self):self.stop=threading.Event();self.stdout=self
        def read(self,n):self.stop.wait(3);return b''
        def kill(self):self.stop.set()
        def poll(self):return 0
        def close(self):pass
    loop=DecodedLoop(c,opener=lambda _:BlockedProcess(),closer=lambda p:p.close(),read_timeout=.15);g=loop.frames();t=time.monotonic()
    try:next(g);raise AssertionError('stalled decoder not interrupted')
    except RuntimeError as e:assert 'stalled' in str(e)
    assert time.monotonic()-t<1
    print('Cache: reuse across sessions, changed-file invalidation, bounded LRU, stalled media read interrupted.')
if __name__=='__main__':
    policy_test()
    with tempfile.TemporaryDirectory() as td:backup_test(td)
    with tempfile.TemporaryDirectory() as td:health_test(td)
    with tempfile.TemporaryDirectory() as td:cache_test(td)
