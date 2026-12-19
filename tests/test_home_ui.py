"""Full Studio smoke test, Home quick controls, live frame and saved shortcuts."""
import sys,time,tempfile,types,io,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QApplication,QMainWindow,QListWidget,QLabel
from PIL import Image
from sentinel_runtime import safe_json,read_json
from profile_rules import default_config
from home_runtime import FrameMirror,request_frame
from home_ui import ControlCenter
from display_orientation import install_design
from presets import build
import studio
class Monitor:
    def __init__(self):
        self.readings={'CPU temperature':48,'GPU temperature':55,'CPU load':16,'GPU load':29};self.history={k:[x] for k,x in self.readings.items()};self.units={};self.meta={};self.snapshot=(self.readings,self.history,self.units)
    def set_active(self,x):pass
    def close(self):pass
with tempfile.TemporaryDirectory() as td:
    root=Path(td);config=root/'settings.json'
    bg,layers=build('Minimal OLED');c=dict(mode='Dashboard',background=bg,layers=layers,media='',fps=8,enabled=True,preset_name='Minimal OLED')
    safe_json(config,c);safe_json(root/'profiles.json',dict(default_config(),enabled=True,custom_profiles=['WoW'],designs={'WoW':dict(mode='Dashboard',background='#ffffff',layers=[],preset_name='WoW test')}))
    safe_json(root/'presets-v06.json',dict(favorites=['built:Minimal OLED','built:Studio Monitor'],custom={},versions={}))
    core=types.SimpleNamespace(ROOT=root,CONFIG=config,load=lambda:read_json(config,{}),save=lambda data:safe_json(config,data),launch=lambda:None,Monitor=Monitor)
    now=time.time();safe_json(root/'sentinel-status.json',dict(token='test',pid=os.getpid(),worker_pid=os.getpid(),updated=now));safe_json(root/'engine-health.json',dict(token='test',pid=os.getpid(),updated=now,last_ack=now,profile='WoW',sensors={'state':'Connected'}))
    safe_json(root/'performance.json',dict(updated=now,engine_cpu=.4,engine_rss_mb=31,usb_fps=8,timing_samples=20,work_p95_ms=3.2,frame_loops=20,deadline_overruns=1))
    safe_json(root/'process-totals.json',dict(updated=now,supervisor_pid=os.getpid(),cpu_pct=1.2,rss_mb=130,processes=4,ffmpeg_rss_mb=18))
    safe_json(root/'profile-status.json',dict(profile='WoW',updated=now,enabled=True,actual={'profile':'WoW','fps':8,'brightness':42}))
    from designer_render import compose
    im=compose(Image.new('RGB',(480,128)),c,{'CPU temperature':48,'GPU temperature':55,'CPU load':16,'GPU load':29})
    buf=io.BytesIO();im.save(buf,'JPEG');request_frame(root);FrameMirror(root,'test').frame(buf.getvalue(),dict(c,display_brightness=42),'WoW')
    error=[]
    orig=QApplication.exec
    def check():
        try:
            app=QApplication.instance();w=next(x for x in app.topLevelWidgets() if isinstance(x,QMainWindow));w.showNormal();w.resize(2180,1200);app.processEvents()
            h=w.findChild(ControlCenter);assert h and h.isVisible();h.tick();app.processEvents()
            assert h.active.text()=='WoW' and 'Minimal OLED' in h.now.text() and not h.preview.pix.isNull(),h.now.text()
            assert h.lists['favorites'].count()==2
            assert h.labels['TowerLCD total'].text()=='1.2% / 130.0 MB'
            assert not h.gallery._cards
            h.select_active();assert h.scope.currentData()=='WoW'
            h.fps.setValue(11);h.brightness.setValue(37);h.save_quick()
            assert read_json(root/'profiles.json')['overrides']['WoW']=={'fps':11,'brightness':37}
            assert read_json(config)['fps']==8
            h.scope.setCurrentIndex(0);h.fps.setValue(6);h.brightness.setValue(80);h.save_quick()
            assert read_json(config)['fps']==6 and read_json(config)['display_brightness']==80
            # Toggle saved flags without applying the editable draft.
            h.toggle('profiles',False);h.toggle('music',False);assert not read_json(root/'profiles.json')['enabled'] and not read_json(config)['music_enabled']
            assert not h.profile_page.enabled.isChecked() and not h.music_page.checks['music_enabled'].isChecked()
            h.toggle('playlist',True);assert not read_json(config).get('playlist_enabled')
            h.toggle_play();assert not read_json(config)['enabled'];h.toggle_play();assert read_json(config)['enabled']
            h.reconnect();assert read_json(root/'restart-request.json').get('token')
            # Try doesn't write the manual configuration; apply does, and records recent.
            h.lists['favorites'].setCurrentRow(1);h.shortcut('favorites',False)
            assert read_json(root/'try-lcd.json')['name']=='Studio Monitor';assert read_json(config)['preset_name']=='Minimal OLED'
            h.shortcut('favorites',True);assert read_json(config)['preset_name']=='Studio Monitor';assert read_json(root/'home-recents.json')['items'][0]['name']=='Studio Monitor'
            h.lists['recent'].setCurrentRow(0);h.shortcut('recent',False);assert read_json(root/'try-lcd.json')['name']=='Studio Monitor'
            h.jump('Designer');app.processEvents();assert not h.isVisible()
            h.jump('Home');app.processEvents();assert h.isVisible()
            h.jump('Presets');app.processEvents();assert h.gallery._cards
            from PySide6.QtTest import QTest
            g=h.gallery
            def wait_gallery(n):
                end=time.monotonic()+20
                while (g._total!=n or len(g._cards)!=n) and time.monotonic()<end:QTest.qWait(30)
                assert g._total==n and len(g._cards)==n,g.count_label.text()
            wait_gallery(262)
            g.collection.setCurrentText('All presets');wait_gallery(345);assert not hasattr(g,'next')
            g.collection.setCurrentText('Curated presets')
            g.search.setText('Minimal OLED');wait_gallery(1)
            g.search.clear()
            from curated_presets import RETIRED
            retired=next(iter(RETIRED));g.search.setText(retired);QTest.qWait(350);assert all(not any(l.text() in (retired,retired+" · archived variant") for l in card.findChildren(QLabel)) for card in g._cards)
            g.data['favorites'].append('built:'+retired);g.collection.setCurrentText('Favorites');wait_gallery(1);assert any(any(l.text() in (retired,retired+" · archived variant") for l in card.findChildren(QLabel)) for card in g._cards)
            g.collection.setCurrentText('All presets');g.search.clear()
            from PySide6.QtWidgets import QPushButton,QSlider
            def btn(name):return next(b for b in w.findChildren(QPushButton) if b.text()==name)
            h.jump('Editor');app.processEvents()
            zoom=next(q for q in w.findChildren(QSlider) if q.isVisible() and q.maximum()==300)
            zoom.setValue(174);assert g.c['media_zoom']==174
            btn('Undo framing').click();assert g.c['media_zoom']==100 and zoom.value()==100
            btn('Redo framing').click();assert g.c['media_zoom']==174 and zoom.value()==174
            btn('Hide sidebar').click();assert btn('Show sidebar').isVisible();btn('Show sidebar').click()
            from refine_ui import ColorEditor,LiveFullscreen
            from PySide6.QtGui import QColor
            color=ColorEditor(w,QColor('#123456'));color.hex.setText('#aabbcc');assert color.from_hex() and color.color.name()=='#aabbcc'
            color.rgb[0].setValue(255);assert color.color.red()==255
            now=time.time();safe_json(root/'sentinel-status.json',dict(token='test',pid=os.getpid(),worker_pid=os.getpid(),updated=now));request_frame(root);FrameMirror(root,'test').frame(buf.getvalue(),c,'WoW');full=LiveFullscreen(w,root);full.refresh();assert not full.pix.isNull();full.done(0)
            from forge_ui import ForgePage
            from PIL import Image
            Image.new('RGB',(64,48),'red').save(root/'library'/'test.png')
            h.jump('Media');app.processEvents()
            forge=w.findChild(ForgePage);assert forge.list.count()==1
            forge.sort.setCurrentText('File size');assert forge.list.count()==1
            h.jump('Designer');app.processEvents()
            g.designer.layers[0]['lock_position']=True;g.designer.refresh(0)
            assert g.designer.layers[0]['lock_position']
            print('Refine UI: continuous gallery/filter, archived favorite, real framing undo/redo, sidebar, color editor, live mirror, media sorting and lock state passed.')

            h.jump('Music');app.processEvents();h.music_page.tick();assert h.music_page.gallery.count()>0
            h.jump('Settings');app.processEvents()
            from PySide6.QtTest import QTest
            from PySide6.QtWidgets import QComboBox
            theme=next(q for q in w.findChildren(QComboBox) if q.findText('Follow Windows')>=0)
            theme.setCurrentText('Light');assert read_json(root/'workspace-prefs.json')['theme']=='Light'
            assert '#f5f6f8' in app.styleSheet()
            theme.setCurrentText('Follow Windows');assert read_json(root/'workspace-prefs.json')['theme']=='Follow Windows'
            theme.setCurrentText('Dark')
            QTest.qWait(1100)
            now=time.time()
            safe_json(root/'sentinel-status.json',dict(token='test',pid=os.getpid(),worker_pid=os.getpid(),updated=now))
            safe_json(root/'engine-health.json',dict(token='test',pid=os.getpid(),updated=now,last_ack=now,profile='WoW'))
            safe_json(root/'performance.json',dict(updated=now,timing_samples=20,work_p95_ms=3.2,frame_loops=20))
            QTest.qWait(1100)
            assert any('P95 work 3.2 ms' in q.text() for q in w.findChildren(QLabel))
            from sentinel_ui import Diagnostics
            import sentinel_ui
            original=sentinel_ui.shortcut
            sentinel_ui.shortcut=lambda root,repair:dict(ok=True,state='Mock shortcut repaired' if repair else 'Mock shortcut valid')
            try:
                h.jump('Diagnostics');app.processEvents();diag=w.findChild(Diagnostics);diag.refresh();QTest.qWait(100);diag.refresh()
                assert 'Mock shortcut valid' in diag.startup_label.text()
                diag.check_startup(True);QTest.qWait(100);diag.refresh();assert 'Mock shortcut repaired' in diag.startup_label.text()
            finally:sentinel_ui.shortcut=original
            from device_ui import DevicesPage
            from display_devices import read_target,VIRTUAL,PHYSICAL
            import device_ui
            device_ui.detect_physical=lambda:('Not detected','Mock device unavailable')
            h.jump('Devices');app.processEvents();dev=w.findChild(DevicesPage)
            dev.target.setCurrentIndex(dev.target.findData(VIRTUAL));dev.apply.click();assert read_target(root)==VIRTUAL
            assert read_json(config)['preset_name']=='Studio Monitor'
            now=time.time();safe_json(root/'sentinel-status.json',dict(token='test',pid=os.getpid(),worker_pid=os.getpid(),updated=now));safe_json(root/'engine-health.json',dict(token='test',pid=os.getpid(),updated=now,output_target=VIRTUAL,last_virtual_frame=now,virtual_frames=1))
            request_frame(root);mirror=FrameMirror(root,'test');mirror.set_target(VIRTUAL);mirror.frame(buf.getvalue(),c,'Virtual test')
            h.jump('Home');app.processEvents();h.status_cache=None;h.tick();assert 'no USB traffic' in h.frame_note.text(),h.frame_note.text()
            full=LiveFullscreen(w,root);full.refresh();assert not full.pix.isNull() and 'Virtual LCD' in full.status.text();full.done(0)
            h.jump('Devices');app.processEvents();dev.target.setCurrentIndex(dev.target.findData(PHYSICAL));dev.apply.click();assert read_target(root)==PHYSICAL
            # Universal: choose a real saved native resolution, edit it independently,
            # then open a SECOND saved workspace without switching the foreground output.
            from display_orientation import canvas_size
            from auxiliary_ui import AuxiliaryDisplay
            dev.width_box.setValue(801);dev.height_box.setValue(481);dev.custom()
            wide=dev.target.currentData();assert wide=='virtual-801x481'
            dev.apply.click();assert read_target(root)==wide
            assert canvas_size(g.c)==(801,481) and read_json(config)['display_size']==[801,481]
            h.jump('Designer');app.processEvents();assert '801 × 481' in g.designer.foot.text()
            g.designer.layers[0]['name']='Wide workspace draft'
            h.jump('Devices');app.processEvents();dev.target.setCurrentIndex(dev.target.findData(PHYSICAL));dev.selection_changed()
            dev.open_auxiliary();QTest.qWait(500)
            extra=next(d for d in w.findChildren(AuxiliaryDisplay) if d.isVisible())
            assert not extra.pix.isNull() and extra.pix.width()==480 and read_target(root)==wide
            extra.reject();QTest.qWait(100)
            dev.apply.click();assert read_target(root)==PHYSICAL and canvas_size(g.c)==(480,128)
            dev.target.setCurrentIndex(dev.target.findData(wide));dev.apply.click()
            assert g.designer.layers[0]['name']=='Wide workspace draft' and read_json(config)['layers'][0]['name']!='Wide workspace draft'
            dev.target.setCurrentIndex(dev.target.findData(PHYSICAL));dev.apply.click();assert read_target(root)==PHYSICAL
            print('Custom odd resolution, native Designer, independent full-screen monitor, per-device draft isolation passed.')
            print('Dark / Light / Follow Windows, persistent output selector, virtual Home and full-screen mirror passed.')
            h.jump('Home');app.processEvents()
            if '--screenshot' in sys.argv:
                h.tick();app.processEvents();w.grab().save('/tmp/tower-home-ui.png')
            print('Studio Home integration, real status/frame, profile/global overrides, toggles, pause/resume/reconnect, favorite apply/try, recents, navigation passed.')
        except BaseException as e:
            import traceback;traceback.print_exc();error.append(e)
        finally:QApplication.instance().quit()
    def exec_with_checks(*a,**k):
        QTimer.singleShot(0,check)
        return orig()
    QApplication.exec=exec_with_checks
    try:studio.gui(core)
    finally:QApplication.exec=orig
    if error:raise error[0]
