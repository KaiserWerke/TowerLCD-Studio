"""Media library and non-destructive optimizer. Thumbnail/encode work stays off UI thread."""
import os,shutil,threading,queue,uuid,tempfile,time,json
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QSize,QEvent
from PySide6.QtGui import QImage,QPixmap,QIcon
from PySide6.QtWidgets import *
from PIL import Image
from forge import EXTS,probe,thumb,make_copy
from media_audit import import_asset,audit
import copy
from media_pipeline import Preview
from display_orientation import canvas_size
from sentinel_runtime import read_json,safe_json
def pix(im):
    im=im.convert('RGB');return QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy())
class CompareLabel(QLabel):
    def __init__(self):
        super().__init__();self.source=None
    def set_frame(self,p):
        self.source=p;self.rescale()
    def rescale(self):
        if self.source is not None:super().setPixmap(self.source.scaled(self.contentsRect().size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def setText(self,t):
        self.source=None;super().setText(t)
    def resizeEvent(self,e):
        super().resizeEvent(e);self.rescale()

def preview_widget():
    q=CompareLabel();q.setAlignment(Qt.AlignCenter);q.setMinimumSize(300,200);q.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);q.setStyleSheet('background:#101216;border:1px solid #454a54;border-radius:6px');return q
class ForgeDialog(QDialog):
    def __init__(self,parent,src,library,size):
        super().__init__(parent);self.src=Path(src);self.library=Path(library);self.size=size;self.saved=None;self.meta=probe(src);self.setWindowTitle('Forge · Crop, trim & optimize');self.resize(1320,780);v=QVBoxLayout(self)
        title=QLabel(self.src.name+'  ·  '+f"{self.meta['width']}×{self.meta['height']}  /  {self.meta['duration']:.2f} s");title.setStyleSheet('font-size:19px;font-weight:600');v.addWidget(title)
        row=QHBoxLayout();v.addLayout(row,1);left=QVBoxLayout();right=QVBoxLayout();row.addLayout(left,1);row.addLayout(right,1);left.addWidget(QLabel('Original · full artwork' if self.meta['still'] else 'Original · full clip, contained'));right.addWidget(QLabel('Optimized · actual encoded result'));self.before=preview_widget();self.after=preview_widget();left.addWidget(self.before,1);right.addWidget(self.after,1);self.after.setText('Generate an optimized preview');self.compare=QLabel();self.compare.setWordWrap(True);v.addWidget(self.compare)
        g=QGridLayout();v.addLayout(g);self.controls={}
        def spin(name,label,r,c,lo,hi,val,double=False):
            q=QDoubleSpinBox() if double else QSpinBox();q.setRange(lo,hi);q.setValue(val)
            if double:q.setDecimals(2)
            self.controls[name]=q;g.addWidget(QLabel(label),r,c);g.addWidget(q,r,c+1);return q
        for i,(key,label) in enumerate([('left','Crop left %'),('right','Crop right %'),('top','Crop top %'),('bottom','Crop bottom %')]):spin(key,label,i//2,(i%2)*2,0,95,0)
        self.start=spin('start','Trim start (s)',0,4,0,max(0,self.meta['duration']),0,True);self.end=spin('end','Trim end (s)',1,4,0,max(0,self.meta['duration']),min(180,self.meta['duration']),True)
        spin('speed','Speed %',2,0,25,400,100);spin('fps','Output FPS',2,2,2,12,8);spin('crf','MP4 quality (lower = higher)',2,4,16,38,24)
        def combo(key,label,options,r,c):
            q=QComboBox();q.addItems(options);self.controls[key]=q;g.addWidget(QLabel(label),r,c);g.addWidget(q,r,c+1);return q
        combo('fit','Framing',['Fill','Contain','Stretch'],3,0);combo('loop','Loop direction',['Forward','Reverse','Ping-pong'],3,2);fmt=combo('format','Output',['MP4','GIF'] if not self.meta['still'] else ['PNG'],3,4)
        if self.meta['still']:
            for k in ('start','end','speed','fps','crf','loop'):self.controls[k].setEnabled(False)
        note=QLabel('Original files are never overwritten. Video output is silent, native LCD size. GIFs and videos loop in TowerLCD. Lower FPS reduces playback and storage load. Reverse and ping-pong are limited to 30 s before repetition.');note.setWordWrap(True);v.addWidget(note)
        buttons=QHBoxLayout();v.addLayout(buttons);self.generate=QPushButton('Generate comparison');self.generate.setObjectName('primary');buttons.addWidget(self.generate);self.save=QPushButton('Save optimized copy');self.save.setEnabled(False);buttons.addWidget(self.save);self.use=QPushButton('Save & use on LCD editor');self.use.setEnabled(False);buttons.addWidget(self.use);self.cancel=QPushButton('Cancel');buttons.addWidget(self.cancel)
        self.generate.clicked.connect(self.render);self.save.clicked.connect(lambda:self.finish(False));self.use.clicked.connect(lambda:self.finish(True));self.cancel.clicked.connect(self.reject)
        self.temp=tempfile.TemporaryDirectory(prefix='tower-forge-');self.job=None;self.result=None;self.stop=threading.Event();self.queue=queue.Queue();self.original=Preview();self.optimized=Preview();self.last_before=None;self.last_after=None;self.result_ready=False;self.waiting_preview=False;self.encoded_opts=None;self.encoded_summary='';self.preview_started=0
        self.original.update(dict(media=str(self.src),mode='Media',fit='Contain',fps=8,display_size=list(size),lcd_orientation='Landscape (0°)'))
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(80)
        if self.meta['still']:
            try:
                from PIL import ImageOps
                with Image.open(self.src) as im:self.before.set_frame(pix(ImageOps.exif_transpose(im).convert('RGB')))
                self.original.close()
            except OSError:pass
        for q in self.controls.values():
            (q.currentTextChanged if isinstance(q,QComboBox) else q.valueChanged).connect(self.changed)
    def changed(self,*_):
        if self.job and self.job.is_alive():return
        if self.encoded_opts is not None and self.opts()!=self.encoded_opts:
            self.save.setEnabled(False);self.use.setEnabled(False);self.compare.setText('Settings changed · generate a new comparison before saving.')

    def opts(self):
        return {**{k:q.currentText() if isinstance(q,QComboBox) else q.value() for k,q in self.controls.items()},'width':self.size[0],'height':self.size[1]}
    def render(self):
        if self.job and self.job.is_alive():return
        opts=self.opts();self.encoded_opts=opts;self.result_ready=False;self.waiting_preview=False;self.result=Path(self.temp.name)/(uuid.uuid4().hex+'.'+opts['format'].lower());self.optimized.close();self.last_after=None;self.after.setText('Encoding…');self.compare.setText('Optimizing in background…');self.generate.setEnabled(False);self.save.setEnabled(False);self.use.setEnabled(False);self.stop.clear()
        for q in self.controls.values():q.setEnabled(False)
        def run():
            try:make_copy(self.src,self.result,opts,self.stop);self.queue.put((True,''))
            except Exception as e:self.queue.put((False,str(e)))
        self.job=threading.Thread(target=run,daemon=True);self.job.start()
    def tick(self):
        for decoder,label,attr in [(self.original,self.before,'last_before'),(self.optimized,self.after,'last_after')]:
            raw=decoder.raw
            if raw and raw!=getattr(self,attr):
                setattr(self,attr,raw);label.set_frame(pix(Image.frombytes('RGB',self.size,raw)))
                if decoder is self.optimized and self.waiting_preview:
                    self.waiting_preview=False;self.result_ready=True
                    self.compare.setText(self.encoded_summary+'  ·  Preview ready')
                    if self.opts()==self.encoded_opts:self.save.setEnabled(True);self.use.setEnabled(True)
            elif decoder.error:
                if decoder is self.optimized and self.waiting_preview:
                    self.waiting_preview=False;self.compare.setText(self.encoded_summary+' · Encoded successfully, but preview decode failed: '+decoder.error);self.result_ready=False
                label.setText('Preview failed: '+decoder.error)
        if self.waiting_preview and time.monotonic()-self.preview_started>18:
            self.waiting_preview=False;self.compare.setText(self.encoded_summary+' · Preview timed out. Generate again.');self.after.setText('Preview timed out')
        try:ok,error=self.queue.get_nowait()
        except queue.Empty:return
        self.generate.setEnabled(True)
        for name,q in self.controls.items():q.setEnabled(not self.meta['still'] or name not in ('start','end','speed','fps','crf','loop'))
        if not ok:self.after.setText('Encode failed');self.compare.setText(error);return
        a=self.src.stat().st_size;b=self.result.stat().st_size;self.encoded_summary=f'Original {a/1024:.1f} KB  ·  Optimized {b/1024:.1f} KB  ·  {100*b/max(1,a):.1f}% of original size'
        if self.meta['still']:
            try:
                with Image.open(self.result) as im:self.after.set_frame(pix(im.convert('RGB')))
                self.compare.setText(self.encoded_summary+'  ·  Preview ready');self.result_ready=True;self.save.setEnabled(True);self.use.setEnabled(True)
            except OSError as e:self.after.setText('Preview failed: '+str(e))
            return
        self.after.setText('Opening encoded preview…');self.compare.setText(self.encoded_summary+'  ·  Decoding actual encoded output…');self.waiting_preview=True;self.preview_started=time.monotonic()
        orientation='Landscape (0°)'
        # Restart both decoders together on each comparison so the start of both loops is visible.
        self.original.close();self.last_before=None;self.original.update(dict(media=str(self.src),mode='Media',fit='Contain',fps=8,lcd_orientation=orientation,display_size=list(self.size)))
        self.optimized.update(dict(media=str(self.result),mode='Media',fit='Stretch',fps=int(self.encoded_opts['fps']),lcd_orientation=orientation,display_size=list(self.size)))
    def finish(self,use):
        if not self.result_ready or self.opts()!=self.encoded_opts or not self.result or not self.result.exists():return
        p=self.library/(self.src.stem+'-LCD-'+uuid.uuid4().hex[:6]+self.result.suffix);shutil.copy2(self.result,p);self.saved=p if use else False;self.accept()
    def close_job(self):
        self.timer.stop();self.stop.set();self.original.close();self.optimized.close()
        if self.job and self.job.is_alive():self.job.join(.8)
        if not self.job or not self.job.is_alive():self.temp.cleanup()
    def done(self,r):
        self.close_job();super().done(r)
class ForgePage(QWidget):
    def __init__(self,root,c,choose,choose_optimized=None):
        super().__init__();self.root=Path(root);self.library=self.root/'library';self.library.mkdir(exist_ok=True);self.c=c;self.choose=choose;self.choose_optimized=choose_optimized or choose;self.index_path=self.root/'forge-library.json';self.data=read_json(self.index_path,{}) or {};self.data.setdefault('favorites',[]);self.data.setdefault('collections',{});self.icons={};self.jobs=queue.Queue();self.completed=queue.Queue();self.stopped=False;self.dirty=True;self.visible_work=threading.Event();self.meta={};self.meta_queue=queue.Queue();self.indexing=False;self.hover_path='';self.hover_since=0;self.hover=Preview();self.last_hover=None
        v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);r=QHBoxLayout();v.addLayout(r);self.search=QLineEdit();self.search.setPlaceholderText('Search artwork');r.addWidget(self.search,1);self.filter=QComboBox();r.addWidget(self.filter);self.filter.addItems(['All media','Favorites','Images','GIFs','Videos']+sorted(self.data['collections']))
        self.sort=QComboBox();self.sort.addItems(['Name','File size','Type','Resolution','Duration']);r.addWidget(self.sort)
        for name,fn in [('Import',self.import_),('Favorite',self.favorite),('Add to collection',self.collection),('Audit',self.audit_dialog)]:
            b=QPushButton(name);r.addWidget(b);b.clicked.connect(fn)
        body=QHBoxLayout();v.addLayout(body,1);self.list=QListWidget();self.list.setViewMode(QListView.IconMode);self.list.setResizeMode(QListView.Adjust);self.list.setUniformItemSizes(True);self.list.setMovement(QListView.Static);self.list.setIconSize(QSize(190,96));self.list.setGridSize(QSize(211,132));self.list.setWordWrap(True);body.addWidget(self.list,3);side=QVBoxLayout();body.addLayout(side,2);self.pic=preview_widget();side.addWidget(self.pic,1);self.info=QLabel('Select artwork');self.info.setWordWrap(True);side.addWidget(self.info);b=QPushButton('Crop / trim / optimize');b.setObjectName('primary');b.clicked.connect(self.optimize);side.addWidget(b);b=QPushButton('Use in LCD editor');b.clicked.connect(self.use);side.addWidget(b)
        self.list.setMouseTracking(True);self.list.viewport().installEventFilter(self);self.list.itemEntered.connect(self.hover_item);self.sort.currentTextChanged.connect(self.sort_changed);self.list.currentItemChanged.connect(self.selected);self.list.itemDoubleClicked.connect(lambda _:self.use());self.search.textChanged.connect(self.refresh);self.filter.currentTextChanged.connect(self.refresh);self.refresh()
        def worker():
            while not self.stopped:
                if not self.visible_work.wait(.3):continue
                if self.stopped:break
                try:p=self.jobs.get(timeout=.3)
                except queue.Empty:continue
                try:im=thumb(p);self.completed.put((p,im))
                except Exception:self.completed.put((p,None))
        self.thread=threading.Thread(target=worker,daemon=True);self.thread.start();self.timer=QTimer(self);self.timer.timeout.connect(self.collect);self.timer.start(150)
    def paths(self):return [p for p in sorted(self.library.iterdir()) if p.is_file() and p.suffix.lower() in EXTS]
    def showEvent(self,event):
        super().showEvent(event);self.visible_work.set()
        if self.dirty:self.refresh()
        self.sort_changed()
    def hideEvent(self,event):
        self.visible_work.clear();self.stop_hover();super().hideEvent(event)
    def refresh(self,*_):
        if not self.isVisible():self.dirty=True;return
        self.dirty=False;self.stop_hover();previous=self.current();self.list.clear();q=self.search.text().casefold();f=self.filter.currentText()
        for p in self.sorted_paths():
            if q not in p.name.casefold():continue
            if f=='Favorites' and p.name not in self.data['favorites']:continue
            if f=='Images' and p.suffix.lower() not in {'.png','.jpg','.jpeg','.bmp','.webp'}:continue
            if f=='GIFs' and p.suffix.lower()!='.gif':continue
            if f=='Videos' and p.suffix.lower() in {'.png','.jpg','.jpeg','.bmp','.webp','.gif'}:continue
            if f in self.data['collections'] and p.name not in self.data['collections'][f]:continue
            item=QListWidgetItem(('★ ' if p.name in self.data['favorites'] else '')+p.name);item.setData(Qt.UserRole,str(p));item.setSizeHint(QSize(204,127));item.setToolTip(p.name);self.list.addItem(item)
            key=str(p)
            if key in self.icons:
                if self.icons[key]:item.setIcon(QIcon(self.icons[key]))
            else:self.icons[key]=None;self.jobs.put(key)
        if self.list.count():self.list.setCurrentRow(next((i for i in range(self.list.count()) if self.list.item(i).data(Qt.UserRole)==previous),0))
    def collect(self):
        if not self.isVisible() or self.window().isMinimized():self.visible_work.clear();self.stop_hover();return
        self.visible_work.set()
        try:
            self.meta.update(self.meta_queue.get_nowait());self.indexing=False;self.refresh()
        except queue.Empty:pass
        if self.hover_path and time.monotonic()-self.hover_since>.35:
            self.hover.update(dict(media=self.hover_path,mode='Media',fit='Contain',fps=5))
            raw=self.hover.raw
            if raw and raw!=self.last_hover:
                self.last_hover=raw
                for i in range(self.list.count()):
                    item=self.list.item(i)
                    if item.data(Qt.UserRole)==self.hover_path:item.setIcon(QIcon(pix(Image.frombytes('RGB',(480,128),raw))));break
        for _ in range(12):
            try:p,im=self.completed.get_nowait()
            except queue.Empty:break
            if im is not None:
                self.icons[p]=pix(im)
                for i in range(self.list.count()):
                    if self.list.item(i).data(Qt.UserRole)==p:self.list.item(i).setIcon(QIcon(self.icons[p]))
                if p==self.current():self.selected()
    def current(self):return self.list.currentItem().data(Qt.UserRole) if self.list.currentItem() else ''
    def selected(self,*_):
        p=self.current()
        if not p:return
        icon=self.icons.get(p)
        if icon:self.pic.set_frame(icon)
        else:self.pic.setText('Loading preview…')
        self.info.setText(Path(p).name+' · '+f'{Path(p).stat().st_size/1024:.0f} KB' if Path(p).is_file() else 'Artwork unavailable')
    def import_(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Import artwork','','Media (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.mp4 *.webm *.mov *.mkv *.avi)')
        try:
            for name in paths:import_asset(self.library,name)
        except OSError as e:QMessageBox.warning(self,'Import',str(e))
        self.filter.setCurrentText('All media');self.refresh();self.sort_changed()
    def sorted_paths(self):
        paths=self.paths();order=self.sort.currentText()
        if order=='File size':
            def key(p):
                try:return (-p.stat().st_size,p.name.casefold())
                except OSError:return (0,p.name.casefold())
        elif order=='Type':key=lambda p:(p.suffix.casefold(),p.name.casefold())
        elif order=='Resolution':key=lambda p:(-self.meta.get(str(p),{}).get('width',0)*self.meta.get(str(p),{}).get('height',0),p.name.casefold())
        elif order=='Duration':key=lambda p:(-self.meta.get(str(p),{}).get('duration',0),p.name.casefold())
        else:key=lambda p:p.name.casefold()
        return sorted(paths,key=key)
    def sort_changed(self,*_):
        self.refresh()
        if self.sort.currentText() not in ('Resolution','Duration') or self.indexing or not self.isVisible():return
        paths=[p for p in self.paths() if str(p) not in self.meta]
        if not paths:return
        self.indexing=True;self.info.setText('Indexing resolution and duration…')
        def run():
            data={}
            for p in paths:
                try:data[str(p)]=probe(p)
                except Exception:data[str(p)]={}
            self.meta_queue.put(data)
        threading.Thread(target=run,daemon=True).start()
    def hover_item(self,item):
        path=item.data(Qt.UserRole)
        if path==self.hover_path:return
        self.stop_hover()
        if Path(path).suffix.lower() not in ('.png','.jpg','.jpeg','.bmp'):
            self.hover_path=path;self.hover_since=time.monotonic()
    def stop_hover(self):
        if not self.hover_path:return
        path=self.hover_path;self.hover_path='';self.last_hover=None;self.hover.close()
        for i in range(self.list.count()):
            item=self.list.item(i)
            if item.data(Qt.UserRole)==path:
                icon=self.icons.get(path);item.setIcon(QIcon(icon) if icon else QIcon());break
    def eventFilter(self,obj,event):
        if obj is self.list.viewport() and event.type()==QEvent.Leave:self.stop_hover()
        return super().eventFilter(obj,event)
    def audit_dialog(self):
        d=QDialog(self);d.setWindowTitle('Media audit');d.resize(850,600);v=QVBoxLayout(d)
        note=QLabel('Exact-file duplicates, missing references and potentially unused artwork. Nothing will be deleted. Backups and exported designs may still use artwork.');note.setWordWrap(True);v.addWidget(note)
        report=QPlainTextEdit('Scanning…');report.setReadOnly(True);v.addWidget(report,1)
        row=QHBoxLayout();v.addLayout(row);relink=QPushButton('Relink missing editor media…');row.addWidget(relink);relink.setEnabled(bool(self.c.get('media')) and not Path(self.c['media']).is_file())
        def replace():
            path,_=QFileDialog.getOpenFileName(d,'Choose replacement artwork')
            if path:
                try:p=import_asset(self.library,path);d.accept();self.choose(p)
                except OSError as e:QMessageBox.warning(d,'Relink',str(e))
        relink.clicked.connect(replace);b=QPushButton('Close');row.addWidget(b);b.clicked.connect(d.reject)
        q=queue.Queue();cfg=copy.deepcopy(self.c)
        def work():
            try:q.put(audit(self.root,cfg))
            except Exception as e:q.put(dict(errors=[str(e)],count=0,duplicates=[],missing=[],unreferenced=[]))
        threading.Thread(target=work,daemon=True).start()
        def poll():
            try:data=q.get_nowait()
            except queue.Empty:return
            timer.stop();lines=[str(data['count'])+' library files','','EXACT DUPLICATE GROUPS']
            for group in data['duplicates']:lines.extend(['  '+p for p in group]+[''])
            for key,title in [('missing','MISSING REFERENCES'),('unreferenced','POTENTIALLY UNUSED (not safe-to-delete proof)'),('errors','SCAN ERRORS')]:
                lines.extend(['',title,*('  '+p for p in data[key])])
            report.setPlainText('\n'.join(lines))
        timer=QTimer(d);timer.timeout.connect(poll);timer.start(150);d.exec();timer.stop()
    def favorite(self):
        p=self.current()
        if not p:return
        n=Path(p).name;ls=self.data['favorites'];ls.remove(n) if n in ls else ls.append(n);safe_json(self.index_path,self.data);self.refresh()
    def collection(self):
        p=self.current()
        if not p:return
        name,ok=QInputDialog.getItem(self,'Collection','Select or type collection',sorted(self.data['collections']),0,True)
        if ok and name.strip() and name not in ('All media','Favorites','Images','GIFs','Videos'):
            ls=self.data['collections'].setdefault(name,[]);n=Path(p).name;ls.remove(n) if n in ls else ls.append(n);safe_json(self.index_path,self.data)
            if self.filter.findText(name)<0:self.filter.addItem(name)
            self.filter.setCurrentText(name);self.refresh()
    def use(self):
        if self.current():self.choose(Path(self.current()))
    def optimize(self):
        p=self.current()
        if not p:return
        try:d=ForgeDialog(self,p,self.library,canvas_size(self.c));result=d.exec();self.filter.setCurrentText('All media');self.refresh();self.choose_optimized(d.saved) if d.saved else None
        except Exception as e:QMessageBox.warning(self,'Forge',str(e))
    def close(self):self.stopped=True;self.stop_hover();super().close()
