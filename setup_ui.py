"""Guided first run and a read-only setup assistant for existing installations."""
import json,queue,threading,urllib.request
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QPixmap,QImage,QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QStackedWidget,QWidget,QGroupBox,QFormLayout,QMessageBox)
from display_devices import PHYSICAL,VIRTUAL,detect_physical,write_target,read_target,target_label
from display_orientation import ORIENTATIONS,DEFAULT,canvas_size,install_design
from sentinel_runtime import read_json,safe_json

# Existing editable catalog designs, not a second preset catalog.
STARTERS=('Minimal OLED','Studio Monitor','VFD Cyan','Railway Clock')
LHM_RELEASES='https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases'
PAWNIO_URL='https://pawnio.eu'

def available_starters():
    from preset_index import design_for
    return [(n,d) for n in STARTERS if (d:=design_for('built:'+n,{})) and d.get('mode')=='Dashboard']

def starter_config(design,orientation=DEFAULT):
    from media_pipeline import DEFAULTS
    c=dict(DEFAULTS,mode='Dashboard',fps=5,quality=75,enabled=True,media='',lcd_orientation=orientation,display_size=[480,128],layout_resolution=[480,128],layout_axis='Landscape',performance_mode='Adaptive',layers=[],music_enabled=True)
    install_design(c,design)
    return c

def sensors_status(opener=None,root=None):
    """Read the configured provider; never silently switch to a network endpoint."""
    import os
    from sensor_data import parse_lhm
    from sensor_provider import SensorProvider,legacy_tree
    root=Path(root or (Path(os.environ.get('LOCALAPPDATA',''))/'TowerLCD'))
    provider=SensorProvider(root)
    try:
        if opener is not None: data,info=legacy_tree(opener),{'source':'Legacy localhost HTTP'}
        else:
            # Reuse a verified worker lease when it exists; don't open a second hardware reader.
            import time
            guard=read_json(root/'sentinel-status.json',{}) or {}
            if guard.get('token') and 0<=time.time()-guard.get('updated',0)<5:
                deadline=time.monotonic()+22
                while time.monotonic()<deadline:
                    (root/'studio-sensors.request').touch()
                    snap=read_json(root/'sensor-snapshot.json',{}) or {}
                    if (snap.get('token')==guard.get('token') and snap.get('pid')==guard.get('worker_pid') and
                            0<=time.time()-snap.get('updated',0)<3 and snap.get('health',{}).get('state') in ('Connected','No hardware readings')):
                        vals=snap.get('readings',{});meta=snap.get('meta',{});health=snap.get('health',{})
                        return {'connected':health.get('sensor_count',0)>0,'count':health.get('sensor_count',0),'values':vals,'meta':{k:meta.get(k) for k in ('CPU temperature','GPU temperature')},'source':health.get('source','Sensor worker'),'elevated':health.get('elevated')}
                    time.sleep(.25)
                return {'connected':False,'count':0,'values':{},'error':'Playback worker did not supply additional hardware readings.'}
            data,info=provider.read()
        vals,_,meta=parse_lhm(data)
        return {'connected':bool(vals),'count':len(vals),'values':{k:vals.get(k) for k in ('CPU temperature','GPU temperature','CPU load','GPU load')},'meta':{k:meta.get(k) for k in ('CPU temperature','GPU temperature')},**info}
    except Exception as exc:return {'connected':False,'count':0,'values':{},'error':str(exc)[:160]}
    finally:provider.close()

def first_run_needed(root):
    p=Path(root)
    # Corrupt or recoverable settings must never be replaced by onboarding.
    return not (p/'settings.json').exists() and not (p/'draft-recovery.json').exists() and not (p/'device-workspaces.json').exists() and not (p/'setup-complete.json').exists() and not any((p/'backups').glob('snapshot-*/settings.json'))

def initialize_first_run(core,target,design,orientation):
    """Only a genuinely new workspace may be initialized. Existing data is untouched."""
    if not first_run_needed(core.ROOT):raise RuntimeError('Studio already has a saved workspace. Change designs in Presets or Devices instead.')
    if target not in (PHYSICAL,VIRTUAL) or orientation not in ORIENTATIONS:raise ValueError('Unsupported first-run output.')
    cfg=starter_config(design,orientation)
    # The fresh editor is not constructed yet, and no design is sent until save.
    write_target(core.ROOT,target);core.save(cfg)
    safe_json(core.ROOT/'setup-complete.json',{'completed':True})
    return cfg

class SetupDialog(QDialog):
    def __init__(self,parent,core,fresh=False,detect=detect_physical,probe=sensors_status):
        super().__init__(parent);self.core=core;self.fresh=fresh;self.detect=detect;self.probe=probe;self.events=queue.Queue();self.checking=False;self.touched=False;self.detected=False
        self.setWindowTitle('Welcome to TowerLCD Studio' if fresh else 'TowerLCD setup assistant')
        self.resize(860,650);self.setMinimumSize(760,580)
        layout=QVBoxLayout(self);layout.setContentsMargins(24,20,24,20);layout.setSpacing(12)
        self.step=QLabel();self.step.setObjectName('muted');layout.addWidget(self.step);self.heading=QLabel();self.heading.setObjectName('heading');layout.addWidget(self.heading)
        self.sub=QLabel();self.sub.setObjectName('muted');self.sub.setWordWrap(True);layout.addWidget(self.sub)
        self.stack=QStackedWidget();layout.addWidget(self.stack,1)
        self.page1=QWidget();self.stack.addWidget(self.page1);v=QVBoxLayout(self.page1);v.setContentsMargins(0,8,0,0)
        box=QGroupBox('Your supported device');v.addWidget(box);b=QVBoxLayout(box)
        lab=QLabel('Thermaltake Tower 300 · 3.9-inch LCD · 480 × 128');lab.setStyleSheet('font-size:19px;font-weight:600');b.addWidget(lab)
        self.device_status=QLabel('Checking USB detection…');self.device_status.setWordWrap(True);b.addWidget(self.device_status)
        row=QHBoxLayout();b.addLayout(row);self.scan_button=QPushButton('Check connection again');self.scan_button.clicked.connect(self.scan);row.addWidget(self.scan_button);row.addStretch()
        hint=QLabel('If the LCD is not detected, check Windows Device Manager and the USB cable. Close TT RGB Plus or Kraken LCD Studio if they are using the LCD. Detection does not confirm that pixels are changing.');hint.setWordWrap(True);hint.setObjectName('muted');b.addWidget(hint)
        if fresh:
            form=QFormLayout();v.addLayout(form)
            self.output=QComboBox();self.output.addItem('Virtual LCD (practice without hardware)',VIRTUAL);self.output.addItem('Tower 300 physical LCD',PHYSICAL);self.output.currentIndexChanged.connect(lambda *_:setattr(self,'touched',True))
            form.addRow('Playback output',self.output)
            self.rotation=QComboBox();self.rotation.addItems(ORIENTATIONS);form.addRow('Case orientation',self.rotation)
        else:
            self.output=None;self.rotation=None;lab=QLabel('Currently selected: '+target_label(read_target(core.ROOT)));lab.setWordWrap(True);v.addWidget(lab)
            lab=QLabel('This assistant is read-only for an existing installation. Change your selected output in Devices or orientation from the main toolbar.');lab.setWordWrap(True);lab.setObjectName('muted');v.addWidget(lab)
        v.addStretch()
        self.page2=QWidget();self.stack.addWidget(self.page2);v=QVBoxLayout(self.page2);v.setContentsMargins(0,8,0,0)
        box=QGroupBox('CPU and GPU readings');v.addWidget(box);b=QVBoxLayout(box)
        self.sensor_status=QLabel('Checking local sensor service…');self.sensor_status.setWordWrap(True);b.addWidget(self.sensor_status)
        self.values=QLabel('CPU temperature: —    GPU temperature: —');self.values.setStyleSheet('font-size:18px;font-weight:600');self.values.setWordWrap(True);b.addWidget(self.values)
        self.sensor_hardware=QLabel('');self.sensor_hardware.setWordWrap(True);self.sensor_hardware.setObjectName('muted');b.addWidget(self.sensor_hardware)
        guide=QLabel('Integrated mode uses the protected sensor reader installed with one-time administrator approval. No web server, external LibreHardwareMonitor app or repeated prompt is required. Unsupported or unavailable readings appear as —. Legacy localhost mode remains optional.');guide.setWordWrap(True);b.addWidget(guide)
        buttons=QHBoxLayout();b.addLayout(buttons);download=QPushButton('Open official LibreHardwareMonitor releases');download.clicked.connect(lambda:QDesktopServices.openUrl(QUrl(LHM_RELEASES)));buttons.addWidget(download);download.hide();self.sensor_scan=QPushButton('Check readings again');self.sensor_scan.clicked.connect(self.scan);buttons.addWidget(self.sensor_scan);buttons.addStretch()
        other=QGroupBox('Media and startup');v.addWidget(other);ov=QVBoxLayout(other);self.tools=QLabel();self.tools.setWordWrap(True);ov.addWidget(self.tools)
        note=QLabel('Sensors are optional. You can use clocks, GIFs, and media without LibreHardwareMonitor. Windows CPU load and other system metrics are collected independently. Some CPUs need <a href="https://pawnio.eu">PawnIO (official driver site)</a> for low-level temperature readings. Studio does not install this driver automatically.');note.setTextFormat(Qt.RichText);note.setOpenExternalLinks(True);note.setWordWrap(True);note.setObjectName('muted');v.addWidget(note);v.addStretch()
        if fresh:
            self.page3=QWidget();self.stack.addWidget(self.page3);v=QVBoxLayout(self.page3);v.setContentsMargins(0,8,0,0)
            row=QHBoxLayout();v.addLayout(row);row.addWidget(QLabel('Starter design'));self.preset=QComboBox()
            self.starters=dict(available_starters())
            for name in self.starters:self.preset.addItem(name)
            row.addWidget(self.preset,1)
            self.preview=QLabel();self.preview.setAlignment(Qt.AlignCenter);self.preview.setMinimumHeight(265);self.preview.setStyleSheet('background:#080a0d;border:1px solid #404b5d;border-radius:12px');v.addWidget(self.preview,1)
            self.preview_note=QLabel('Illustrative preview with sample readings. Real values replace them once playback begins.');self.preview_note.setObjectName('muted');self.preview_note.setWordWrap(True);v.addWidget(self.preview_note)
            self.preset.currentTextChanged.connect(self.draw_preview);self.rotation.currentTextChanged.connect(self.draw_preview)
        nav=QHBoxLayout();layout.addLayout(nav)
        self.skip=QPushButton('Skip setup' if fresh else 'Close');self.skip.clicked.connect(self.reject);nav.addWidget(self.skip);nav.addStretch()
        self.back=QPushButton('Back');self.back.clicked.connect(lambda:self.goto(self.stack.currentIndex()-1));nav.addWidget(self.back)
        self.next=QPushButton('Continue');self.next.setObjectName('primary');self.next.clicked.connect(self.advance);nav.addWidget(self.next)
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(100);self.goto(0);self.scan()
    def goto(self,i):
        if not 0<=i<self.stack.count():return
        self.stack.setCurrentIndex(i);self.back.setEnabled(i>0)
        titles=('Connect your LCD','Check live readings','Choose your first design')
        desc=('Choose a real display or preview a virtual LCD without connecting hardware.','Check what Windows and the local sensor service can actually provide.','Choose any starter preset now. You can edit every layer later in Designer.')
        self.step.setText(f'Step {i+1} of {self.stack.count()}');self.heading.setText(titles[i]);self.sub.setText(desc[i]+(' Preview uses sample readings.' if i==2 else ''))
        self.next.setText(('Apply and open Studio' if self.fresh else 'Done') if i==self.stack.count()-1 else 'Continue')
        if i==2:self.draw_preview()
    def draw_preview(self,*_):
        if not self.fresh or not hasattr(self,'preview') or not self.starters:return
        from preset_gallery import thumbnail
        from display_orientation import projected
        c=starter_config(self.starters[self.preset.currentText()],self.rotation.currentText());c=projected(c)
        im=thumbnail(c.get('background','#101010'),c['layers'],'Dashboard',self.rotation.currentText(),(480,128)).convert('RGB')
        pix=QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy())
        self.preview.setPixmap(pix.scaled(690,285,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def scan(self):
        if self.checking:return
        self.checking=True;self.scan_button.setEnabled(False);self.sensor_scan.setEnabled(False)
        self.device_status.setText('Checking USB detection…');self.sensor_status.setText('Checking local sensor service…')
        root=self.core.ROOT
        def job():
            try:hw=self.detect()
            except Exception as e:hw=('Detection unavailable',str(e))
            self.events.put(('device',hw))
            try:readings=self.probe(root=root) if self.probe is sensors_status else self.probe()
            except Exception as e:readings={'connected':False,'error':str(e),'values':{}}
            self.events.put(('sensor',readings))
        threading.Thread(target=job,daemon=True).start()
        from startup_runtime import resolve_tool
        state=read_json(Path(root)/'startup-status.json',{}) or {}
        install=read_json(Path(root)/'install-state.json',{}) or {}
        startup='Disabled in setup' if install.get('startup') is False else state.get('state','Check or repair startup in Diagnostics.')
        self.tools.setText('FFmpeg: '+('available' if resolve_tool('ffmpeg',root) else 'missing')+' · FFprobe: '+('available' if resolve_tool('ffprobe',root) else 'missing')+'\nAutomatic startup: '+startup)
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='device':
                    state,detail=data;self.detected=state=='Detected';self.device_status.setText(state+' · '+detail)
                    self.device_status.setObjectName('diagnosticGood' if self.detected else 'diagnosticWarning')
                    self.device_status.style().unpolish(self.device_status);self.device_status.style().polish(self.device_status)
                    if self.fresh and not self.touched:
                        self.output.blockSignals(True);self.output.setCurrentIndex(self.output.findData(PHYSICAL if self.detected else VIRTUAL));self.output.blockSignals(False)
                elif kind=='sensor':
                    self.checking=False;self.scan_button.setEnabled(True);self.sensor_scan.setEnabled(True)
                    self.sensor_status.setText(f'Connected · {data.get("source","Sensor provider")} · {data.get("count",0)} readings returned' if data.get('connected') else 'Not connected · no local sensor data. '+data.get('error',''))
                    vals=data.get('values',{});fmt=lambda k,u:f'{vals[k]:.0f}{u}' if isinstance(vals.get(k),(float,int)) else '—'
                    self.values.setText('CPU  '+fmt('CPU temperature','°C')+'  /  '+fmt('CPU load','%')+'      GPU  '+fmt('GPU temperature','°C')+'  /  '+fmt('GPU load','%'))
                    meta=data.get('meta',{});details=' · '.join(str(v) for v in meta.values() if v)
                    if data.get('source','').startswith('Integrated') and data.get('elevated') is False and not all(isinstance(vals.get(k),(int,float)) for k in ('CPU temperature','GPU temperature')):details+=' · Some temperatures are unavailable to the standard-user reader.'
                    elif data.get('elevated') is True:details+=' · Protected sensor reader has administrator access.'
                    self.sensor_hardware.setText(details.strip(' ·'))
        except queue.Empty:pass
    def advance(self):
        i=self.stack.currentIndex()
        if i<self.stack.count()-1:self.goto(i+1);return
        if self.fresh:
            if self.output.currentData()==PHYSICAL and not self.detected:
                if QMessageBox.question(self,'LCD not detected','Windows has not confirmed the LCD. Apply to the physical output anyway? You can switch to Virtual LCD later.',QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes:return
            try:initialize_first_run(self.core,self.output.currentData(),self.starters[self.preset.currentText()],self.rotation.currentText())
            except Exception as e:QMessageBox.warning(self,'Could not save first design',str(e));return
        self.accept()

def first_run(parent,core):
    if not first_run_needed(core.ROOT):return
    dialog=SetupDialog(parent,core,True)
    if dialog.exec()!=QDialog.Accepted:safe_json(core.ROOT/'setup-complete.json',{'completed':False,'skipped':True})
