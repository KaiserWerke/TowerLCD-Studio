"""Modeless independent Windows monitor window, native RGB frames."""
import threading
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QImage,QPixmap,QShortcut,QKeySequence
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QSizePolicy
from auxiliary_runtime import AuxiliaryRenderer
from display_devices import target_label

class AuxiliaryDisplay(QDialog):
    def __init__(self,parent,root,target,monitor,screen):
        super().__init__(parent);self.setWindowTitle('TowerLCD · '+target_label(target));self.setAttribute(Qt.WA_DeleteOnClose);self.setStyleSheet('background:#000000;color:#eee')
        self.target=target;self.screen_name=screen.name();self.monitor=monitor;self.stop=threading.Event();self.frame=None;self.version=0;self.last=-1;self.pix=QPixmap();self.error='';self.lock=threading.Lock()
        self.source=AuxiliaryRenderer(root,target);self.source.load(force=True)
        v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0)
        self.image=QLabel('Waiting for workspace frame…');self.image.setAlignment(Qt.AlignCenter);self.image.setMinimumSize(1,1);self.image.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);v.addWidget(self.image,1)
        self.escape=QShortcut(QKeySequence('Esc'),self);self.escape.activated.connect(self.reject)
        self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(80)
        self.thread=threading.Thread(target=self.run,daemon=True,name='auxiliary-display');self.thread.start()
        self.winId();self.windowHandle().setScreen(screen);self.setGeometry(screen.geometry())
    def run(self):
        try:
            while not self.stop.is_set():
                try:
                    frame=self.source.update(self.monitor.snapshot)
                    with self.lock:
                        if frame is not None:self.frame=frame;self.version+=1
                        self.error=''
                except Exception as e:
                    # Retain previous frame explicitly as stale, surface the error.
                    with self.lock:self.error=str(e)[:220]
                self.stop.wait(1/max(2,self.source.fps))
        finally:self.source.close()
    def refresh(self):
        with self.lock:frame,error,version=self.frame,self.error,self.version
        if error:
            self.image.setText('Independent display · '+error);self.last=-1;return
        if frame and version!=self.last:
            (w,h),pixels=frame
            self.pix=QPixmap.fromImage(QImage(pixels,w,h,w*3,QImage.Format_RGB888).copy());self.last=version;self.rescale()
    def rescale(self):
        if not self.pix.isNull():self.image.setPixmap(self.pix.scaled(self.image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def resizeEvent(self,event):
        super().resizeEvent(event);self.rescale()
    def done(self,result):
        self.timer.stop();self.stop.set();super().done(result)
    def closeEvent(self,event):
        self.stop.set();super().closeEvent(event)
