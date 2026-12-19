from PySide6.QtWidgets import *
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QPixmap,QImage
from PIL import Image
import spectrum as sp
from designer_render import compose,layer
from sentinel_runtime import safe_json,read_json
from spectrum_presets import build,NAMES
from display_orientation import canvas_size
class SpectrumPage(QWidget):
    def __init__(self,core,c,designer,show):
        super().__init__();self.core=core;self.c=c;self.designer=designer;self.show_designer=show;self.path=core.ROOT/'audio-settings.json';v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);r=QHBoxLayout();v.addLayout(r);self.enabled=QCheckBox('Enable system audio analysis');self.enabled.setChecked(bool((read_json(self.path,{}) or {}).get('enabled')));r.addWidget(self.enabled);self.enabled.toggled.connect(self.save);r.addStretch();self.status=QLabel('Waiting for capture');r.addWidget(self.status);self.status.setWordWrap(True)
        self.pic=QLabel();self.pic.setAlignment(Qt.AlignCenter);self.pic.setMinimumHeight(180);self.pic.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);self.pic.setStyleSheet('background:#10151d;border:1px solid #455366;border-radius:6px');v.addWidget(self.pic,1)
        self.detail=QLabel('Output loopback only · no audio is stored · capture stops when no audio widget or preview needs it.');self.detail.setWordWrap(True);v.addWidget(self.detail)
        r=QHBoxLayout();v.addLayout(r);self.kind=QComboBox();self.kind.addItems(sp.KINDS);r.addWidget(self.kind,1);b=QPushButton('Insert widget in Designer');b.clicked.connect(self.insert);r.addWidget(b);self.demo=QCheckBox('Show labeled sample');r.addWidget(self.demo)
        note=QLabel('For automatic Spotify switching, choose a Spectrum music preset in Music and Save music setup. For standalone audio layouts browse Presets → Spectrum. A sample here is never sent to the LCD.');note.setWordWrap(True);v.addWidget(note)
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(160)
    def save(self,on):
        safe_json(self.path,{'enabled':bool(on)});self.core.launch()
    def insert(self):
        self.designer.checkpoint();W,H=canvas_size(self.c);self.designer.layers.append(layer(self.kind.currentText(),x=8,y=8,w=W-16,h=min(100,H-16),color='#7ce6cf',track='#243b4a',audio_style='Gradient',end_color='#ffc183'));self.designer.refresh(len(self.designer.layers)-1);self.show_designer()
    def tick(self):
        if not self.isVisible() or self.window().isMinimized():return
        sp.preview_request(self.core.ROOT);a=sp.read_status(self.core.ROOT);self.status.setText(a.get('state','Waiting')+(' · '+a['device'] if a.get('device') else '')+(' · '+a['detail'] if a.get('detail') else ''))
        if self.demo.isChecked():a=sp.sample_audio();self.status.setText('SAMPLE · demonstration data (not live)')
        bg,ls=build('Studio Monitor');im=compose(Image.new('RGB',(480,128)),dict(mode='Dashboard',background=bg,layers=ls),{},audio=a);p=QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy());self.pic.setPixmap(p.scaled(self.pic.size(),Qt.KeepAspectRatio,Qt.FastTransformation))
