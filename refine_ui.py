"""Workspace tools shared by Studio and Designer."""
import time,base64,io
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QColor,QPixmap,QImage,QShortcut,QKeySequence
from PySide6.QtWidgets import *
from PIL import Image
from ui_utils import PreviewSurface
from home_runtime import request_frame,upright_image,photo_stamp
from sentinel_runtime import read_json

class ColorEditor(QDialog):
    def __init__(self,parent,color):
        super().__init__(parent);self.setWindowTitle('Color');self.resize(420,340);self.color=QColor(color);self.syncing=False
        v=QVBoxLayout(self);self.swatch=QLabel();self.swatch.setMinimumHeight(60);v.addWidget(self.swatch)
        f=QFormLayout();v.addLayout(f);self.hex=QLineEdit();self.hex.setMaxLength(7);f.addRow('HEX',self.hex)
        self.rgb=[];self.hsl=[]
        for title,fields,values in [('RGB',('R','G','B'),(255,255,255)),('HSL',('H','S','L'),(359,100,100))]:
            r=QHBoxLayout();array=self.rgb if title=='RGB' else self.hsl
            for label,maximum in zip(fields,values):
                r.addWidget(QLabel(label));q=QSpinBox();q.setRange(0,maximum);r.addWidget(q,1);array.append(q)
            f.addRow(title,r)
        self.hex.editingFinished.connect(self.from_hex)
        for q in self.rgb:q.valueChanged.connect(self.from_rgb)
        for q in self.hsl:q.valueChanged.connect(self.from_hsl)
        b=QPushButton('Open visual color picker');b.clicked.connect(self.native);v.addWidget(b)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(buttons);buttons.accepted.connect(self.accept_checked);buttons.rejected.connect(self.reject);self.paint()
    def paint(self,source=''):
        self.syncing=True;c=self.color;self.hex.setStyleSheet('');self.hex.setText(c.name());self.swatch.setStyleSheet('background:'+c.name()+';border:1px solid #999;border-radius:5px;')
        if source!='rgb':
            for q,x in zip(self.rgb,(c.red(),c.green(),c.blue())):q.setValue(x)
        if source!='hsl':
            h,s,l,_=c.getHslF()
            for q,x in zip(self.hsl,(max(0,min(359,round(h*360))),round(s*100),round(l*100))):q.setValue(x)
        self.syncing=False
    def from_hex(self):
        c=QColor(self.hex.text().strip())
        if c.isValid() and self.hex.text().startswith('#') and len(self.hex.text())==7:self.color=c;self.paint();return True
        self.hex.setStyleSheet('border:1px solid #ff7777');return False
    def accept_checked(self):
        if self.from_hex():self.accept()
    def from_rgb(self,*_):
        if not self.syncing:self.color=QColor(*[q.value() for q in self.rgb]);self.paint('rgb')
    def from_hsl(self,*_):
        if not self.syncing:
            h,s,l=[q.value() for q in self.hsl];self.color=QColor.fromHslF(h/360,s/100,l/100);self.paint('hsl')
    def native(self):
        c=QColorDialog.getColor(self.color,self)
        if c.isValid():self.color=c;self.paint()

def choose_color(parent,color):
    d=ColorEditor(parent,color)
    return d.color if d.exec()==QDialog.Accepted else QColor()

class LiveFullscreen(QDialog):
    """Read the existing acknowledged-frame mirror; no second USB connection."""
    def __init__(self,parent,root):
        super().__init__(parent);self.root=root;self.last=None;self.pix=QPixmap();self.last_request=0;self.setWindowTitle('Full-screen live LCD');self.setStyleSheet('background:#090a0d;color:#f3f5f7')
        v=QVBoxLayout(self);v.setContentsMargins(24,18,24,18);row=QHBoxLayout();v.addLayout(row);self.status=QLabel('Waiting for a current output frame…');row.addWidget(self.status,1);b=QPushButton('Exit full screen · Esc');b.clicked.connect(self.accept);row.addWidget(b)
        self.image=QLabel();self.image.setAlignment(Qt.AlignCenter);self.image.setMinimumSize(1,1);self.image.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);v.addWidget(self.image,1)
        self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(250)
    def refresh(self):
        now=time.time()
        if now-self.last_request>.75:request_frame(self.root);self.last_request=now
        guard=read_json(self.root/'sentinel-status.json',{}) or {};f=read_json(self.root/'home-preview.json',{}) or {};c=read_json(self.root/'settings.json',{}) or {}
        from display_devices import read_target,VIRTUAL,is_virtual,target_label
        target=read_target(self.root);h=read_json(self.root/'engine-health.json',{}) or {};trial=read_json(self.root/'try-status.json',{}) or {}
        audition=str(f.get('profile','')).startswith('Try · ') and trial.get('state')=='Showing' and now<trial.get('until',0)
        valid=(f.get('output_target','physical')==target and guard.get('token') and guard.get('token')==f.get('token') and guard.get('worker_pid')==f.get('pid') and 0<=now-guard.get('updated',0)<5 and 0<=now-f.get('updated',0)<4 and 0<=now-f.get('sent_at',f.get('updated',0))<5 and not (h.get('token')==guard.get('token') and (h.get('phase')=='Retrying' or f.get('sent_at',0)<(h.get('last_connected') or 0))) and (c.get('enabled',True) or audition))
        if not valid:
            self.status.setText('Playback paused' if not c.get('enabled',True) else 'Waiting for a fresh output frame · previous preview may be stale');return
        try:
            if photo_stamp(f)!=self.last:
                with Image.open(io.BytesIO(base64.b64decode(f['jpeg']))) as im:im=upright_image(im.convert('RGB'),f.get('orientation'))
                self.pix=QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy());self.last=photo_stamp(f);self.rescale()
            self.status.setText(str(f.get('profile','Manual'))+' · '+str(f.get('preset','Display'))+(' · Virtual LCD · no USB traffic' if is_virtual(target) else ' · transmitted frame, not camera output'))
        except (OSError,ValueError,KeyError):self.status.setText('Waiting for a decodable frame')
    def rescale(self):
        if not self.pix.isNull():self.image.setPixmap(self.pix.scaled(self.image.size(),Qt.KeepAspectRatio,Qt.FastTransformation))
    def resizeEvent(self,event):super().resizeEvent(event);self.rescale()
    def done(self,result):self.timer.stop();super().done(result)

def command_palette(parent,commands):
    d=QDialog(parent);d.setWindowTitle('Command palette');d.resize(590,470);v=QVBoxLayout(d);query=QLineEdit();query.setPlaceholderText('Search a command…');v.addWidget(query);ls=QListWidget();v.addWidget(ls,1)
    def refresh():
        ls.clear();words=query.text().casefold().split()
        for i,(name,fn) in enumerate(commands):
            if all(w in name.casefold() for w in words):
                it=QListWidgetItem(name);it.setData(Qt.UserRole,i);ls.addItem(it)
        if ls.count():ls.setCurrentRow(0)
    def accept():
        if ls.currentItem():d.accept()
    query.textChanged.connect(refresh);query.returnPressed.connect(accept);ls.itemDoubleClicked.connect(lambda _:accept())
    QShortcut(QKeySequence('Down'),query).activated.connect(lambda:ls.setCurrentRow(min(ls.count()-1,ls.currentRow()+1)))
    QShortcut(QKeySequence('Up'),query).activated.connect(lambda:ls.setCurrentRow(max(0,ls.currentRow()-1)))
    b=QPushButton('Run command');b.clicked.connect(accept);v.addWidget(b);refresh();query.setFocus()
    if d.exec()==QDialog.Accepted and ls.currentItem():commands[ls.currentItem().data(Qt.UserRole)][1]()
