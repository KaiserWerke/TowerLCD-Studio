"""Exercise actual Monitor retry and stale-reading clearing without a PC sensor."""
import io,json,os,sys,tempfile,time,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td
    stub=types.ModuleType('thermaltake_lcd');stub.ThermaltakeLcd=object;sys.modules['thermaltake_lcd']=stub
    import tower
    (tower.ROOT/'sensor-provider.json').write_text('{"mode":"legacy"}')
    available=[True]
    sensor={'Text':'AMD Ryzen','Children':[{'Text':'CPU Package','Value':'54 °C'}]}
    def fake_open(*args,**kwargs):
        if not available[0]:raise OSError('sensor offline')
        return io.BytesIO(json.dumps(sensor).encode())
    def eventually(fn,seconds=7):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if fn():return
            time.sleep(.05)
        raise AssertionError('Sensor state did not recover')
    with patch('sensor_provider.legacy_tree',lambda *_:json.load(fake_open())),patch('sensor_data.system_metrics',lambda *a:({'CPU load':13},None)):
        m=tower.Monitor()
        try:
            eventually(lambda:m.health['state']=='Connected' and m.readings.get('CPU temperature')==54)
            available[0]=False;m.wake.set()
            eventually(lambda:m.health['state']=='Reconnecting' and m.readings.get('CPU temperature') is None)
            assert m.readings['CPU load']==13
            available[0]=True
            eventually(lambda:m.health['state']=='Connected' and m.readings.get('CPU temperature')==54)
            m.set_active(False);assert not m.readings and m.health['state']=='Inactive'
        finally:m.close();m.thread.join(timeout=3)
    print('Actual Monitor: connected, cleared stale temperature during outage, retained independent CPU load, recovered, and suspended when inactive.')
