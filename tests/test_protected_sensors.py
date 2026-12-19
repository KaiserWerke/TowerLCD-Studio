"""Portable checks: fresh/stale/error samples, demand start, zero temperature rejection."""
import json,time,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bridge_runtime import BridgeReader
from sensor_data import parse_lhm
import sensor_provider as sp
from sentinel_runtime import atomic_json

tree={'Text':'Computer','Children':[{'Text':'AMD Ryzen 5 7600','HardwareId':'/amdcpu/0','Children':[
    {'Text':'Core (Tctl/Tdie)','Value':'47.625 °C','SensorId':'/amdcpu/0/temperature/2'},
    {'Text':'CPU Total','Value':'0 %','SensorId':'/amdcpu/0/load/0'},
    {'Text':'Package','Value':'44.5 W','SensorId':'/amdcpu/0/power/0'},
    {'Text':'Cores (Average)','Value':'4274 MHz','SensorId':'/amdcpu/0/clock/1'}]},
    {'Text':'AMD Radeon RX 7600 XT','HardwareId':'/gpu-amd/0','Children':[{'Text':'GPU Core','Value':'51 °C','SensorId':'/gpu-amd/0/temperature/0'}]}]}
with tempfile.TemporaryDirectory() as td:
    root=Path(td);snap=root/'snapshot.json';sid='S-1-5-21-1-2-3-1000'
    info={'snapshot':snap,'task':'TowerLCD Studio Sensors '+sid,'sid':sid};starts=[];signals=[];running=False
    def publish(**kw):
        atomic_json(snap,dict({'ok':True,'protocol':1,'elevated':True,'updated':time.time(),'tree':tree},**kw))
    def signal(s):
        assert s==sid;signals.append(s);return running
    def start(i):
        global running
        assert i==info;starts.append(i['task']);running=True;publish();return True
    reader=BridgeReader(info,signal,start,startup_timeout=1)
    with patch.object(sp,'legacy_tree',side_effect=AssertionError('No HTTP allowed')):
        provider=sp.SensorProvider(root,reader)
        for i in range(3):
            data,meta=provider.read()
            vals,_,_=parse_lhm(data)
            assert vals['CPU temperature']==47.625 and vals['GPU temperature']==51 and vals['CPU load']==0
            assert vals['CPU power']==44.5 and vals['CPU frequency']==4274 and meta['elevated']
        assert len(starts)==1
        for opts in ({'elevated':False},{'updated':time.time()-10},{'ok':False},{'protocol':99}):
            publish(**opts);assert reader.snapshot() is None
        snap.write_text('{"tree":');assert reader.snapshot() is None
        publish();n=len(signals);provider.close();assert len(signals)==n
    fails=BridgeReader(info,lambda s:False,lambda i:False,startup_timeout=1)
    try:fails.read();raise AssertionError('task start error ignored')
    except RuntimeError:pass
    for child in tree['Children'][0]['Children']:
        child['Value']='0 '+child['Value'].split(' ',1)[1]
    vals,_,_=parse_lhm(tree)
    assert 'CPU temperature' not in vals and 'CPU frequency' not in vals and 'CPU power' not in vals
    assert vals['CPU load']==0 and vals['GPU temperature']==51
print('Protected sensor bridge: demand start once, lease signalling, no HTTP, timestamp and elevation checks, invalid/missing temperatures rejected, real CPU zero-load preserved.')
