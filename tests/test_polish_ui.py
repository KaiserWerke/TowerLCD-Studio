"""Windows build preflight: real Qt, simulated workspace only, no hardware or user files."""
import os,sys,tempfile,time,copy,types
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication,QFormLayout
from PySide6.QtTest import QTest
from designer_render import layer
from designer_ui import Designer
from preset_gallery import Gallery
from presets import CATALOG
import appearance
from unittest.mock import patch
import preset_gallery
from sentinel_runtime import read_json
app=QApplication.instance() or QApplication([])
def wait_for(condition,seconds=20):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if condition():return
        QTest.qWait(30)
    assert condition(),'Workspace update timed out'
with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td;root=Path(td)
    c={'mode':'Dashboard','background':'#101010','layers':[layer('Text',name='CPU label'),layer('Value',name='GPU value')]}
    monitor=types.SimpleNamespace(readings={},history={},units={},meta={})
    designer=Designer(c,monitor);designer.resize(1300,800);designer.show();QTest.qWait(50)
    before=copy.deepcopy(designer.layers)
    designer.layer_search.setText('gpu');designer.find_layer();assert designer.list.currentRow()==1
    designer.property_search.setText('opacity');QTest.qWait(30)
    f=designer._property_form
    assert any(f.isRowVisible(i) for i in range(f.rowCount()))
    assert any(not f.isRowVisible(i) for i in range(f.rowCount()))
    designer.property_search.setText('no such property xyz');assert not designer.property_empty.isHidden()
    designer.property_search.clear();assert all(f.isRowVisible(i) for i in range(f.rowCount()))
    assert designer.layers==before
    calls=[]
    gallery=Gallery(root,designer,c,lambda *a:calls.append(a),lambda:calls.append('apply'))
    gallery.resize(1400,850);gallery.show();gallery.collection.setCurrentText('All presets')
    wait_for(lambda:len(gallery._cards)==len(CATALOG))
    wait_for(lambda:any(not row[1].pix.isNull() for row in gallery._job_cards.values()))
    gallery.search.setText('Minimal OLED');wait_for(lambda:gallery._total==1 and len(gallery._cards)==1)
    wait_for(lambda:any(not row[1].pix.isNull() for row in gallery._job_cards.values()))
    gallery.search.setText('no such preset xyz');wait_for(lambda:gallery._total==0)
    gallery.clear_filters();wait_for(lambda:gallery._total==len(CATALOG))
    gallery.hide();QTest.qWait(50);assert not gallery._queue.outstanding()
    gallery.show();wait_for(lambda:len(gallery._cards)==len(CATALOG))
    for theme in ('Light','Dark'):appearance.apply(app,'QWidget{font-size:14px}',theme,115);QTest.qWait(50)
    assert not calls and not (root/'settings.json').exists() and designer.layers==before
    designer.save_preset_requested.connect(gallery.save_as_new)
    draft=copy.deepcopy(c)
    with patch.object(preset_gallery,'QInputDialog',types.SimpleNamespace(getText=lambda *a,**kw:('My edited dashboard',True))), patch.object(preset_gallery,'QMessageBox',types.SimpleNamespace(information=lambda *a:None,warning=lambda *a:(_ for _ in ()).throw(AssertionError(a)))):
        designer.save_preset_button.click()
    assert gallery.collection.currentText()=='My presets'
    assert 'My edited dashboard' in read_json(root/'presets-v06.json',{})['custom']
    assert c==draft and not calls and not (root/'settings.json').exists()
    wait_for(lambda:gallery._total==1 and len(gallery._cards)==1)
    gallery.close_previews();gallery.close();designer.close()
print('Polish Qt preflight: continuous gallery, background preview, search/reset, hide/resume, layers and property filtering, both themes; no playback writes.')
