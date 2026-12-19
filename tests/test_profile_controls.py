"""Interactive profile controls: actual Qt mouse, keys, typed value, saved config,
and the existing physical-LCD trial request. Run with PySide6 installed."""
import sys,tempfile,types,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication,QComboBox,QStyleOptionSlider,QStyle
from PySide6.QtCore import Qt,QPoint,QEvent,QPointF
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from profile_ui import Profiles
from profile_rules import default_config,effective
from sentinel_runtime import safe_json,read_json
from velocity_runtime import effective_playback
from velocity_render import FrameRenderer
app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
from ui_utils import ScrollOnlyWheel
wheel_guard=ScrollOnlyWheel(app);app.installEventFilter(wheel_guard)
style=Path(__file__).resolve().parents[1].joinpath('studio.py').read_text().split("app.setStyleSheet('''",1)[1].split("''')",1)[0];app.setStyleSheet(style)
with tempfile.TemporaryDirectory() as td:
 root=Path(td);cfg=default_config();cfg.update(enabled=True,custom_profiles=['WoW'],designs={'WoW':{'mode':'Dashboard','background':'#ffffff','layers':[]},'Gaming':{'mode':'Dashboard','background':'#ffffff','layers':[]}})
 safe_json(root/'profiles.json',cfg)
 c={'mode':'Dashboard','background':'#ffffff','layers':[],'fps':6,'performance_mode':'Gaming saver'}
 mode=QComboBox();mode.addItems(['Dashboard','Media','Media + stats'])
 ui=Profiles(root,c,types.SimpleNamespace(),mode,lambda:None,lambda:None);ui.resize(1800,945);ui.show();app.processEvents()
 ui.slot.setCurrentText('WoW');f=ui.profile_fps;b=ui.profile_brightness
 assert f.override() is None and b.override() is None and f.value()==6 and b.value()==100
 # User input rather than merely assigning values through Python.
 QTest.mouseClick(f.plus,Qt.LeftButton);assert f.value()==7 and f.override()==7
 f.slider.setFocus();QTest.keyClick(f.slider,Qt.Key_Right);assert f.value()==8
 # Mouse click a different part of the real slider track.
 QTest.mouseClick(b.slider,Qt.LeftButton,pos=QPoint(4,b.slider.height()//2));assert b.value()<100 and b.override() is not None
 # Drag a real slider handle with mouse pressed.
 opt=QStyleOptionSlider();b.slider.initStyleOption(opt)
 handle=b.slider.style().subControlRect(QStyle.CC_Slider,opt,QStyle.SC_SliderHandle,b.slider).center()
 QTest.mousePress(b.slider,Qt.LeftButton,pos=handle);dest=QPoint(b.slider.width()//3,handle.y())
 QApplication.sendEvent(b.slider,QMouseEvent(QEvent.MouseMove,QPointF(dest),Qt.NoButton,Qt.LeftButton,Qt.NoModifier))
 QTest.mouseRelease(b.slider,Qt.LeftButton,pos=dest);assert 20<b.value()<60,b.value()
 b.value_box.selectAll();QTest.keyClicks(b.value_box,'37');QTest.keyClick(b.value_box,Qt.Key_Return);assert b.value()==37 and b.override()==37
 f.value_box.selectAll();QTest.keyClicks(f.value_box,'11');QTest.keyClick(f.value_box,Qt.Key_Return);assert f.value()==11 and f.override()==11
 ui.save()
 saved=read_json(root/'profiles.json');assert saved['overrides']['WoW']=={'fps':11,'brightness':37},saved
 scene=effective(c,saved,'WoW');assert scene['fps']==11 and scene['display_brightness']==37
 im,_=FrameRenderer().update(None,scene);assert im.getpixel((0,0))==(94,94,94)
 # Trial passes identical values to the engine and leaves the saved design alone.
 ui.try_selected();q=read_json(root/'try-lcd.json');assert q['scene']['fps']==11 and q['scene']['display_brightness']==37
 assert read_json(root/'profiles.json')['overrides']['WoW']=={'fps':11,'brightness':37}
 # Distinct overrides for another profile and gaming saver explicit override.
 ui.slot.setCurrentText('Gaming');assert f.override() is None and b.override() is None
 QTest.mouseClick(f.plus,Qt.LeftButton);QTest.mouseClick(f.plus,Qt.LeftButton);ui.save()
 saved=read_json(root/'profiles.json');assert effective_playback(effective(c,saved,'Gaming'),'Gaming')['fps']==8
 ui.slot.setCurrentText('WoW');assert f.value()==11 and b.value()==37
 QTest.mouseClick(b.reset_button,Qt.LeftButton);ui.save();assert 'brightness' not in read_json(root/'profiles.json')['overrides']['WoW']
 assert read_json(root/'profiles.json')['overrides']['WoW']['fps']==11 and b.value()==100
 if '--screenshot' in sys.argv:ui.grab().save('/tmp/profile-controls-0162.png')
 ui.close()
 # No override: keep the existing power-saving behavior
 assert effective_playback(dict(fps=11,performance_mode='Gaming saver'),'Gaming')['fps']==5
print('Qt slider mouse, keyboard, +/- buttons, exact typing, profile persistence, default reset, software dim, trial scene, priority and explicit FPS override passed.')
