"""Compact UI primitives and application-wide vertical-only wheel routing."""
from PySide6.QtCore import QObject,QEvent,Qt,QSize
from PySide6.QtGui import QPainter,QPixmap
from PySide6.QtWidgets import QApplication,QWidget,QAbstractScrollArea,QAbstractItemView,QSizePolicy

class ScrollOnlyWheel(QObject):
    """Wheel events never reach value controls; scroll the closest vertical viewport instead."""
    def __init__(self,parent=None):
        super().__init__(parent);self.remainder=0.;self.last_bar=None
    def eventFilter(self,obj,event):
        if event.type()!=QEvent.Type.Wheel or not isinstance(obj,QWidget):return False
        pixel=event.pixelDelta().y();angle=event.angleDelta().y()
        if not pixel and not angle:event.accept();return True
        widget=obj;direction=pixel or angle;fallback=None;used_fallback=False
        while widget is not None:
            fallback=getattr(widget,'_wheel_scroll_target',None) or fallback
            if isinstance(widget,QAbstractScrollArea):
                bar=widget.verticalScrollBar()
                if bar.isEnabled() and bar.maximum()>bar.minimum() and ((direction>0 and bar.value()>bar.minimum()) or (direction<0 and bar.value()<bar.maximum())):
                    if bar is not self.last_bar:self.remainder=0.;self.last_bar=bar
                    if pixel and not (isinstance(widget,QAbstractItemView) and widget.verticalScrollMode()==QAbstractItemView.ScrollMode.ScrollPerItem):delta=float(pixel)
                    elif pixel:delta=pixel/24
                    else:delta=angle/120*max(1,QApplication.wheelScrollLines())*max(1,bar.singleStep())
                    amount=delta+self.remainder;step=int(amount);self.remainder=amount-step
                    if step:bar.setValue(bar.value()-step)
                    event.accept();return True
            widget=widget.parentWidget()
            if widget is None and fallback is not None:
                widget=fallback;fallback=None
                # Only revisit the fallback once (its ancestors include the editor).
                if used_fallback:break
                used_fallback=True
        self.remainder=0.;self.last_bar=None;event.accept();return True

class PreviewSurface(QWidget):
    """A pixmap never changes the layout's size hint as successive frames arrive."""
    def __init__(self,parent=None,minimum=100,preferred=200,maximum=320,preferred_width=720):
        super().__init__(parent);self.pix=QPixmap();self.placeholder='LCD preview';self.preferred=preferred;self.preferred_width=preferred_width
        self.setMinimumHeight(minimum);self.setMaximumHeight(maximum)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
    def sizeHint(self):return QSize(self.preferred_width,self.preferred)
    def minimumSizeHint(self):return QSize(80,self.minimumHeight())
    def setPixmap(self,pix):self.pix=pix;self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),self.palette().window());r=self.rect().adjusted(4,4,-4,-4)
        if not self.pix.isNull() and r.width()>0 and r.height()>0:
            pix=self.pix.scaled(r.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation)
            p.drawPixmap(r.center().x()-pix.width()//2,r.center().y()-pix.height()//2,pix)
        else:
            p.setPen(self.palette().windowText().color());p.drawText(r,Qt.AlignmentFlag.AlignCenter,self.placeholder)
        p.end()

def portable_export_options(parent):
    """Ask before sharing any bundled custom font; standard Windows fonts stay local."""
    from PySide6.QtWidgets import QMessageBox
    choice=QMessageBox.question(parent,'Share portable preset',
        'Portable packages include the selected design and its referenced local artwork. Only share media and fonts you have permission to redistribute.\n\nInclude custom font files? Choose No to keep font names only (recommended). Windows system fonts are never copied.',
        QMessageBox.Yes|QMessageBox.No|QMessageBox.Cancel,QMessageBox.No)
    return None if choice==QMessageBox.Cancel else choice==QMessageBox.Yes
