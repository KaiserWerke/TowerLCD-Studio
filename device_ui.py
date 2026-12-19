"""Output profiles, native resolution and read-only physical enumeration."""
import threading,time,math
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,QPushButton,QGroupBox,QMessageBox,QSpinBox)
from display_devices import DEVICES,PHYSICAL,VIRTUAL,detect_physical,read_target,device_spec,target_label,target_size,virtual_target,is_virtual
from display_geometry import MAX_PIXELS,MAX_SIDE,MIN_SIDE
from device_workspace import workspaces,remove_workspace,switch_workspace
from sentinel_runtime import read_json,request_restart
from sentinel_ui import status_data,summary

class DevicesPage(QWidget):
    def __init__(self,core,open_live,switcher=None,open_independent=None):
        super().__init__();self.core=core;self.root=Path(core.ROOT);self.switcher=switcher;self.open_live=open_live;self.open_independent=open_independent;self.result=None;self.pending=False;self.next_scan=0
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(12)
        box=QGroupBox('Display workspaces');v=QVBoxLayout(box);layout.addWidget(box)
        row=QHBoxLayout();v.addLayout(row);row.addWidget(QLabel('Active output'))
        self.target=QComboBox();self.target.setMinimumContentsLength(25);row.addWidget(self.target,2)
        self.apply=QPushButton('Switch output');self.apply.setObjectName('primary');self.apply.clicked.connect(self.switch);row.addWidget(self.apply)
        self.remove=QPushButton('Remove saved workspace');self.remove.clicked.connect(self.remove_selected);row.addWidget(self.remove)
        self.note=QLabel();self.note.setWordWrap(True);v.addWidget(self.note)
        self.policy=QComboBox();self.policy.addItems(['Responsive','Proportional','Stretch']);self.policy.setCurrentText(core.load().get('layout_policy','Responsive'))
        row=QHBoxLayout();v.addLayout(row);row.addWidget(QLabel('New layout adaptation'));row.addWidget(self.policy,1)
        policy_hint=QLabel('Responsive adapts the layout grid and preserves round widgets. Proportional centers the original design with margins. Stretch maps all rectangles to fill the screen. Applies when adapting a design, not retroactively to edited layers.');policy_hint.setWordWrap(True);policy_hint.setObjectName('muted');v.addWidget(policy_hint)
        self.active=QLabel('Checking worker…');self.active.setWordWrap(True);v.addWidget(self.active)
        explanation=QLabel('Each output remembers its own applied design and editor draft, orientation, and playback settings. Application profile rules and preset library are shared. The selected output runs background playback; additional monitor windows can show independent saved manual designs. Switching does not overwrite any original preset.');explanation.setWordWrap(True);explanation.setObjectName('muted');v.addWidget(explanation)
        custom=QGroupBox('Create a virtual display');cv=QVBoxLayout(custom);layout.addWidget(custom)
        cr=QHBoxLayout();cv.addLayout(cr);cr.addWidget(QLabel('Native width'));self.width_box=QSpinBox();self.width_box.setRange(MIN_SIDE,MAX_SIDE);self.width_box.setValue(800);cr.addWidget(self.width_box,1);cr.addWidget(QLabel('Native height'));self.height_box=QSpinBox();self.height_box.setRange(MIN_SIDE,MAX_SIDE);self.height_box.setValue(480);cr.addWidget(self.height_box,1)
        add=QPushButton('Use custom resolution');add.clicked.connect(self.custom);cr.addWidget(add,1)
        cv.addWidget(QLabel('64–1920 pixels per side · up to 1,048,576 pixels total. No USB traffic.'))
        desktop=QGroupBox('Windows monitor output');dv=QVBoxLayout(desktop);layout.addWidget(desktop)
        dr=QHBoxLayout();dv.addLayout(dr);dr.addWidget(QLabel('Windows display'));self.screens=QComboBox();dr.addWidget(self.screens,1)
        refresh=QPushButton('Refresh displays');refresh.clicked.connect(self.scan_screens);dr.addWidget(refresh)
        use=QPushButton('Match virtual resolution');use.clicked.connect(self.use_screen_size);dr.addWidget(use)
        b=QPushButton('Mirror active LCD on selected monitor');b.clicked.connect(self.open_screen);dv.addWidget(b)
        self.independent=QPushButton('Show chosen workspace independently on monitor');self.independent.setObjectName('primary');self.independent.clicked.connect(self.open_auxiliary);dv.addWidget(self.independent)
        hint=QLabel('Optional Windows display windows (not native USB LCD support). For HDMI or USB-C panels recognized by Windows, mirror the active background playback, or open a separate saved workspace without switching the main LCD. Independent windows run the saved manual design (including animation and live widgets) while Studio is open. Up to two independent windows. Esc closes a window.');hint.setWordWrap(True);hint.setObjectName('muted');dv.addWidget(hint)
        physical=QGroupBox('Supported physical LCD · Tower 300');pv=QVBoxLayout(physical);layout.addWidget(physical)
        pv.addWidget(QLabel('Thermaltake 3.9-inch LCD kit · USB HID · VID 264A / PID 233D · native 480 × 128'))
        self.detection=QLabel('Checking Windows device enumeration…');self.detection.setStyleSheet('font-size:18px;font-weight:600');pv.addWidget(self.detection)
        self.detail=QLabel('Read-only detection. No test frames, USB resets or driver changes.');self.detail.setWordWrap(True);pv.addWidget(self.detail)
        actions=QHBoxLayout();pv.addLayout(actions);self.scan_button=QPushButton('Rescan USB devices');self.scan_button.clicked.connect(self.scan);actions.addWidget(self.scan_button)
        reconnect=QPushButton('Reconnect selected output');reconnect.clicked.connect(self.reconnect);actions.addWidget(reconnect);actions.addStretch()
        layout.addStretch(1)
        self.populate(read_target(self.root));self.scan_screens()
        self.target.currentIndexChanged.connect(self.selection_changed);self.policy.currentTextChanged.connect(lambda *_:self.refresh())
        self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(500);self.refresh()
    def populate(self,chosen):
        self.target.blockSignals(True);self.target.clear()
        for target in dict.fromkeys([*DEVICES,*workspaces(self.root),chosen]):
            if device_spec(target):
                kind='Physical' if target==PHYSICAL else 'Virtual'
                self.target.addItem(f'{kind} · {target_label(target)}',target)
        self.target.setCurrentIndex(self.target.findData(chosen));self.target.blockSignals(False)
    def selection_changed(self,*_):
        chosen=self.target.currentData();stored=workspaces(self.root).get(chosen,{}).get('saved')
        if chosen==read_target(self.root):stored=self.core.load()
        if stored is not None:
            self.policy.blockSignals(True);self.policy.setCurrentText(stored.get('layout_policy','Responsive'));self.policy.blockSignals(False)
        self.refresh()
    def custom(self):
        try:
            target=virtual_target(self.width_box.value(),self.height_box.value())
            self.populate(target);self.selection_changed();self.note.setText('Custom resolution selected. Click Switch output to activate.')
        except ValueError as exc:QMessageBox.warning(self,'Unsupported resolution',str(exc))
    def scan_screens(self):
        self.screens.clear()
        for i,screen in enumerate(QApplication.screens()):
            g=screen.geometry();dpr=screen.devicePixelRatio();w,h=round(g.width()*dpr),round(g.height()*dpr)
            self.screens.addItem(f'{i+1} · {screen.name()} · {w} × {h}',screen.name())
    def selected_screen(self):
        i=self.screens.currentIndex();screens=QApplication.screens()
        if 0<=i<len(screens) and screens[i].name()==self.screens.currentData():return screens[i]
        return None
    def use_screen_size(self):
        screen=self.selected_screen()
        if not screen:self.scan_screens();return
        g=screen.geometry();dpr=screen.devicePixelRatio();w,h=round(g.width()*dpr),round(g.height()*dpr)
        factor=min(1,MAX_SIDE/max(w,h),math.sqrt(MAX_PIXELS/max(1,w*h)));W,H=max(MIN_SIDE,int(w*factor)),max(MIN_SIDE,int(h*factor))
        try:
            target=virtual_target(W,H);self.width_box.setValue(W);self.height_box.setValue(H);self.populate(target);self.selection_changed()
            self.note.setText(f'Selected {W} × {H} render resolution'+(' (reduced to stay within the render limit)' if (W,H)!=(w,h) else '')+'. Click Switch output to activate.')
        except ValueError as exc:QMessageBox.warning(self,'Resolution unavailable',str(exc))
    def open_screen(self):
        screen=self.selected_screen()
        if not screen:self.scan_screens();return
        self.open_live(screen)
    def open_auxiliary(self):
        screen=self.selected_screen()
        if screen is None:self.scan_screens();return
        if self.open_independent is None:return
        try:self.open_independent(screen,self.target.currentData())
        except Exception as e:QMessageBox.warning(self,'Independent display unavailable',str(e))
    def switch(self):
        try:
            target=self.target.currentData()
            if self.switcher:self.switcher(target,self.policy.currentText())
            else:switch_workspace(self.root,target,policy=self.policy.currentText());self.core.launch()
            self.note.setText('Workspace loaded. The worker will switch automatically. Paused playback stays paused.')
        except Exception as exc:QMessageBox.warning(self,'Output not switched',str(exc))
        self.refresh()
    def remove_selected(self):
        chosen=self.target.currentData()
        if QMessageBox.question(self,'Remove saved workspace','Remove only this inactive display’s saved layout and draft? The preset library and media files are unchanged.')!=QMessageBox.Yes:return
        try:remove_workspace(self.root,chosen);self.populate(read_target(self.root));self.selection_changed()
        except Exception as e:QMessageBox.warning(self,'Workspace not removed',str(e))
    def reconnect(self):
        try:request_restart(self.root);self.core.launch();self.note.setText('Reconnect requested for the saved output. Your design is unchanged.')
        except Exception as exc:QMessageBox.warning(self,'Reconnect failed',str(exc))
    def scan(self):
        if self.pending:return
        self.pending=True;self.result=None;self.scan_button.setEnabled(False);self.detection.setText('Checking Windows…')
        def work():self.result=detect_physical()
        threading.Thread(target=work,daemon=True).start()
    def refresh(self):
        if not self.isVisible():return
        selected=read_target(self.root);guard,h=status_data(self.root);running=h.get('output_target','physical') if h else None
        self.active.setText(f'Saved: {target_label(selected)}  ·  Worker: {target_label(running) if running else "Not confirmed"}  ·  {summary(self.root)}')
        chosen=self.target.currentData();self.apply.setEnabled(chosen!=selected or self.policy.currentText()!=self.core.load().get('layout_policy','Responsive'))
        saved_workspaces=workspaces(self.root);self.remove.setEnabled(chosen!=selected and chosen in saved_workspaces)
        self.independent.setEnabled(self.open_independent is not None and (chosen==selected or chosen in saved_workspaces))
        if self.pending and self.result is not None:
            name,detail=self.result;self.detection.setText(name);self.detail.setText(detail);self.pending=False;self.scan_button.setEnabled(True);self.next_scan=time.monotonic()+5
        if not self.pending and time.monotonic()>=self.next_scan:self.scan()
