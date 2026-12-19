"""Real Qt setup assistant logic in offscreen test mode."""
import sys,tempfile,time,types,io,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication,QDialog
from PySide6.QtTest import QTest
from setup_ui import SetupDialog,first_run_needed,sensors_status,available_starters
from sentinel_runtime import atomic_json,read_json
from display_devices import VIRTUAL,PHYSICAL,read_target
from display_orientation import ORIENTATIONS,canvas_size
app=QApplication.instance() or QApplication([])
assert len(available_starters())>=3
with tempfile.TemporaryDirectory() as td:
    root=Path(td);core=types.SimpleNamespace(ROOT=root,save=lambda data:atomic_json(root/'settings.json',data))
    assert first_run_needed(root)
    data={'connected':True,'count':10,'values':{'CPU temperature':52.2,'GPU temperature':57.1,'CPU load':12,'GPU load':34},'meta':{'GPU temperature':'/RTX 4070'}}
    d=SetupDialog(None,core,True,detect=lambda:('Not detected','Test'),probe=lambda:data)
    d.show();QTest.qWait(180);d.poll()
    assert d.output.currentData()==VIRTUAL and '52°C' in d.values.text() and '57°C' in d.values.text()
    d.rotation.setCurrentText(ORIENTATIONS[1]);d.advance();d.advance()
    assert not d.preview.pixmap().isNull()
    d.advance()
    assert d.result()==QDialog.Accepted and not first_run_needed(root)
    cfg=read_json(root/'settings.json')
    assert read_target(root)==VIRTUAL and cfg['mode']=='Dashboard' and cfg['enabled'] is True and canvas_size(cfg)==(128,480)
    # Existing assistant is informational and cannot modify current output/settings.
    prior=(root/'settings.json').read_bytes()
    existing=SetupDialog(None,core,False,detect=lambda:('Detected','Mock HID'),probe=lambda:data)
    existing.show();QTest.qWait(150);existing.advance();existing.advance()
    assert existing.result()==QDialog.Accepted and (root/'settings.json').read_bytes()==prior and read_target(root)==VIRTUAL
    print('Qt first-run: actual starter preview, native portrait, virtual fallback, sensor data, saved design and read-only existing assistant.')
with tempfile.TemporaryDirectory() as td:
    root=Path(td);core=types.SimpleNamespace(ROOT=root,save=lambda d:atomic_json(root/'settings.json',d))
    d=SetupDialog(None,core,True,detect=lambda:('Detected','Ready'),probe=lambda:{'connected':False,'error':'offline'})
    d.show();QTest.qWait(200);d.poll();assert d.output.currentData()==PHYSICAL
    d.reject();assert not (root/'settings.json').exists()
    (root/'settings.json').write_text('{broken');assert not first_run_needed(root)
    print('Detected physical selection, cancel and corrupt-existing-settings protection.')
sample={'Text':'AMD Ryzen','Children':[{'Text':'CPU Package','Value':'47 °C'}]}
assert sensors_status(lambda url,timeout:io.BytesIO(json.dumps(sample).encode()))['values']['CPU temperature']==47
assert sensors_status(lambda url,timeout:io.BytesIO(b'no json'))['connected'] is False
print('Local sensor probe: actual parsed readings; malformed response is not treated as connected.')
