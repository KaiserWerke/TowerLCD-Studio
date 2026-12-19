import copy,json,math,time
from collections import deque
from polish_runtime import PreviewQueue,filter_catalog,style_categories,SORTS,MODES
from lcd_trial import request,cancel
from sentinel_runtime import read_json
from datetime import datetime
from functools import lru_cache
from PySide6.QtCore import Qt,QTimer,QPoint,QRect
from curated_presets import visible_builtins,RETIRED,CURATED_CATALOG
import preset_index as pi
import preset_collections as pc
from PySide6.QtGui import QPixmap,QImage
from PySide6.QtWidgets import *
from ui_utils import PreviewSurface
from sentinel_runtime import save_config
from display_orientation import DEFAULT,orientation,axis,canvas_size,projected,install_design,layout_axis,FRAMING
from nexus_presets import NEXUS_NAMES,SAMPLES
from sensor_data import infer_unit
from designer_render import compose,SIZE,SENSORS,Image,ImageDraw
from spectrum_presets import NAMES as SPECTRUM_NAMES,preset_design as spectrum_design
import spectrum as sp
from atelier2_presets import NAMES as ATELIER2_NAMES,FULL as ATELIER2_FULL,CATEGORIES as ATELIER2_CATEGORIES,design as atelier2_design
from presets import CATALOG,OVERLAYS,build,CENTER,CREATIVE_FULL,CREATIVE_CENTER,CREATIVE_CATEGORIES,ATELIER_FULL,ATELIER_CENTER,ATELIER_CATEGORIES,LEGACY_NAMES,CLOCKS,CLOCK_OVERLAYS,CLOCK_CATEGORIES
ORIGINAL=['Minimal OLED','Performance','Digital Instrument','Retro Terminal','Glassmorphism','Telemetry','Industrial','Monochrome']
RETRO={'CRT Green','Amber Terminal','DOS Blue','VFD Cyan','Cassette Deck','Arcade Neon','Retro Terminal'}
MODERN={'Minimal OLED','Swiss Modern','Ice Blue','Quad Metrics','Monochrome','Glassmorphism'}
@lru_cache(maxsize=64)
def _thumbnail(bg,serialized,mode,o,size):
    layers=json.loads(serialized)
    sample=Image.new('RGB',SIZE);d=ImageDraw.Draw(sample)
    for y in range(128):d.line((0,y,480,y),fill=(35+y,40+y//2,90+y//2))
    d.ellipse((275,8,335,68),fill='#ffd4a1');d.polygon([(0,110),(100,28),(180,92),(260,42),(370,110),(480,38),(480,128),(0,128)],fill='#26354b')
    from PIL import ImageOps
    dimensions=canvas_size({'lcd_orientation':o,'display_size':size});sample=ImageOps.fit(sample,dimensions) if dimensions!=SIZE else sample
    hist={k:[50+25*math.sin(t*.3+j) for t in range(60)] for j,k in enumerate(SENSORS)}
    if mode=='Media + stats':
        from PIL import ImageOps
        window=next((l for l in layers if l.get('kind')=='Media window' and l.get('visible',True)),None)
        if window:sample=ImageOps.fit(sample,(max(1,window['w']),max(1,window['h']))).resize(dimensions)
    readings=dict(zip(SENSORS,[48,12,56,64]));readings.update(SAMPLES)
    hist.update({k:[max(0,v*(.72+.28*math.sin(t*.18+j))) for t in range(60)] for j,(k,v) in enumerate(SAMPLES.items())})
    from music_widgets import KINDS
    from nexus_music import SAMPLE
    result=compose(sample,dict(mode=mode,background=bg,layers=layers,lcd_orientation=o,display_size=size),readings,hist,{k:infer_unit(k) for k in readings},music=SAMPLE if any(l.get('kind') in KINDS for l in layers) else None,now=datetime(2026,12,17,10,28,42).astimezone(),audio=sp.sample_audio())
    if max(result.size)>480:result.thumbnail((480,480),Image.Resampling.LANCZOS)
    return result
def thumbnail(bg,layers,mode,o=DEFAULT,size=(480,128)):return _thumbnail(bg,json.dumps(layers,sort_keys=True),mode,o,tuple(size))
def render_catalog_preview(payload):
    # Run only PIL, pure preset/projected configuration and bytes on worker.
    # Qt objects, live configuration and LCD access remain on the GUI thread.
    key,custom,mode,o,size,policy=payload
    if custom is not None:design=custom
    else:design=pi.design_for(key,{})
    if not design:raise ValueError('Preset unavailable')
    view=projected({**design,'lcd_orientation':o,'display_size':list(size),'layout_policy':policy})
    im=thumbnail(view.get('background','#101010'),view.get('layers',[]),mode,o,size).convert('RGB')
    return im.width,im.height,im.tobytes()

class Gallery(QWidget):
    def __init__(self,root,designer,c,select,apply,launch=lambda:None):
        super().__init__();self.app_root=root;self.launch=launch;self.trial_token=None;self.trial_started=0;self.root=root/'presets-v06.json';self.designer=designer;self.c=c;self.select=select;self.apply=apply
        try:self.data=json.loads(self.root.read_text(encoding="utf-8"))
        except Exception:self.data={}
        self.data.setdefault('favorites',[]);self.data.setdefault('custom',{});self.data.setdefault('versions',{});self.data.setdefault('tags',{});self.data.setdefault('collections',{})
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(8)
        r=QHBoxLayout();l.addLayout(r)
        self.collection=QComboBox();self.collection.addItems(pc.COLLECTIONS);self.collection.setCurrentText('Curated presets');self.collection.setMinimumContentsLength(14);self.collection.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);r.addWidget(self.collection);self.reload_groups()
        self.collection.setToolTip('All presets includes every built-in and custom design, including archived variants.')
        self.collection.setAccessibleName('Preset collection')
        self.search=QLineEdit();self.search.setPlaceholderText('Search preset names, styles, tags or layout types');self.search.setClearButtonEnabled(True);self.search.setAccessibleName('Search presets');r.addWidget(self.search,1)
        for name,fn in [('Save as new preset',self.save_as_new),('Manage…',self.manage_presets),('Organize…',self.organizer),('Compare…',self.compare_dialog)]:
            b=QPushButton(name);b.clicked.connect(fn);r.addWidget(b)
        filters=QHBoxLayout();l.addLayout(filters)
        self.category=QComboBox();styles=sorted(set(CREATIVE_CATEGORIES.values())|set(ATELIER_CATEGORIES.values())|set(CLOCK_CATEGORIES.values())|set(ATELIER2_CATEGORIES.values()))
        self.category.addItems(list(dict.fromkeys(['All styles','Original designs','Retro','Modern','Extended telemetry','Audio visualizers','Custom','Other']+styles)));self.category.setMinimumContentsLength(12);self.category.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);self.category.setAccessibleName('Preset style');filters.addWidget(QLabel('Style'));filters.addWidget(self.category)
        self.layout_filter=QComboBox();self.layout_filter.addItems(MODES);self.layout_filter.setAccessibleName('Preset layout type');filters.addWidget(QLabel('Layout'));filters.addWidget(self.layout_filter)
        self.sort=QComboBox();self.sort.addItems(SORTS);self.sort.setAccessibleName('Preset sort order');filters.addWidget(QLabel('Sort'));filters.addWidget(self.sort)
        clear=QPushButton('Clear filters');clear.clicked.connect(self.clear_filters);filters.addWidget(clear);filters.addStretch()
        self.try_status=QLabel('Try any design for five seconds without saving it.');self.try_status.setObjectName('muted');self.try_status.setWordWrap(True);l.addWidget(self.try_status)
        self.trial_timer=QTimer(self);self.trial_timer.timeout.connect(self.update_trial)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);l.addWidget(self.scroll,1)
        self._cards=[];self._job_cards={};self._grid=None;self._columns=0;self._pending=deque();self._dirty=True;self._failed=set();self._total=0;self._paused=False;self._queue=PreviewQueue(render_catalog_preview,limit=8)
        footer=QHBoxLayout();l.addLayout(footer);self.count_label=QLabel('');footer.addWidget(self.count_label,1)
        self._filter_timer=QTimer(self);self._filter_timer.setSingleShot(True);self._filter_timer.setInterval(180);self._filter_timer.timeout.connect(self.filter_changed)
        self._thumb_timer=QTimer(self);self._thumb_timer.setSingleShot(True);self._thumb_timer.timeout.connect(self.load_visible_thumbnails)
        self._build_timer=QTimer(self);self._build_timer.setSingleShot(True);self._build_timer.timeout.connect(self.build_batch)
        self.scroll.verticalScrollBar().valueChanged.connect(self.queue_thumbnails)
        self.collection.currentTextChanged.connect(self.collection_changed);self.category.currentTextChanged.connect(self.filter_changed);self.layout_filter.currentTextChanged.connect(self.filter_changed);self.sort.currentTextChanged.connect(self.filter_changed);self.search.textChanged.connect(lambda _:self._filter_timer.start())
        queue_obj=self._queue;self.destroyed.connect(lambda *_:queue_obj.close())
    def clear_filters(self,*_):
        for widget in (self.category,self.layout_filter,self.sort,self.search):
            widget.blockSignals(True)
            if widget is self.search:widget.clear()
            else:widget.setCurrentIndex(0)
            widget.blockSignals(False)
        self._filter_timer.stop();self.filter_changed()
    def reload_groups(self):
        old=self.collection.currentText();self.collection.blockSignals(True)
        for i in reversed(range(self.collection.count())):
            if self.collection.itemText(i).startswith('Collection: '):self.collection.removeItem(i)
        self.collection.addItems(['Collection: '+n for n in sorted(self.data.get('collections',{}))])
        if self.collection.findText(old)>=0:self.collection.setCurrentText(old)
        self.collection.blockSignals(False)
    def collection_changed(self,*_):
        # Keep the search/filter context as the user browses collections.
        self.filter_changed()
    def filter_changed(self,*_):
        self._filter_timer.stop();self.refresh();self.scroll.verticalScrollBar().setValue(0)
    def duplicate_key(self,key):
        d=pi.design_for(key,self.data)
        if not d:return
        original=d.pop('preset_name',key.split(':',1)[-1]);d.pop('preset_key',None)
        n=original+' copy';i=2
        while n in self.data['custom']:n=original+' copy '+str(i);i+=1
        self.data['custom'][n]=d;self.save();self.collection.setCurrentText('My presets');self.clear_filters()
    def organizer(self):
        d=QDialog(self);d.setWindowTitle('Organize presets');d.resize(760,600);v=QVBoxLayout(d);search=QLineEdit();search.setPlaceholderText('Filter names, styles and tags');v.addWidget(search)
        ls=QListWidget();ls.setSelectionMode(QAbstractItemView.ExtendedSelection);v.addWidget(ls,1);form=QFormLayout();v.addLayout(form);tag=QLineEdit();group=QLineEdit();form.addRow('Tag',tag);form.addRow('Collection name',group)
        hint=QLabel('Select one or more designs. Hold Ctrl or Shift for multi-selection.');hint.setWordWrap(True);v.addWidget(hint)
        def fill():
            ls.clear()
            for name,_,custom in filter_catalog(self.data,'All presets',query=search.text()):
                key=('custom:' if custom else 'built:')+name
                it=QListWidgetItem(('★ ' if key in self.data['favorites'] else '')+name+'  ·  '+', '.join(self.data.get('tags',{}).get(key,[])));it.setData(Qt.UserRole,key);ls.addItem(it)
        def action(remove=False,fav=None):
            keys=[i.data(Qt.UserRole) for i in ls.selectedItems()]
            if not keys:return
            pi.organize(self.data,keys,tag.text().strip(),group.text().strip(),fav,remove);self.save();fill();self.reload_groups();self.refresh()
        row=QHBoxLayout();v.addLayout(row)
        for name,fn in [('Add tag / collection',lambda:action()),('Remove tag / collection',lambda:action(True)),('Favorite selected',lambda:action(fav=True)),('Unfavorite selected',lambda:action(fav=False))]:
            b=QPushButton(name);b.clicked.connect(fn);row.addWidget(b)
        b=QPushButton('Done');b.clicked.connect(d.accept);v.addWidget(b);search.textChanged.connect(fill);fill();d.exec()
    def compare_dialog(self):
        d=QDialog(self);d.setWindowTitle('Compare presets');d.resize(1250,650);v=QVBoxLayout(d);row=QHBoxLayout();v.addLayout(row,1)
        items=[(('custom:' if custom else 'built:')+name,name,mode) for name,mode,custom in pc.entries(self.data,'All presets')]
        if not items:return
        for side in range(2):
            panel=QWidget();col=QVBoxLayout(panel);row.addWidget(panel,1);picker=QComboBox();picker.setEditable(True);picker.setInsertPolicy(QComboBox.NoInsert);col.addWidget(picker)
            for key,name,mode in items:picker.addItem(name+' · '+mode,key)
            preview=PreviewSurface(minimum=170,preferred=300,maximum=470);col.addWidget(preview,1)
            label=QLabel('');label.setWordWrap(True);col.addWidget(label);trial=QPushButton('Try on LCD · 5 s');col.addWidget(trial)
            def draw(*_,p=picker,q=preview,l=label,b=trial):
                key=p.currentData();design=pi.design_for(key,self.data) if key else None;b.setEnabled(bool(design))
                if not design:q.setPixmap(QPixmap());l.setText('Choose a preset from the list.');return
                view=projected({**design,'lcd_orientation':orientation(self.c),'display_size':self.c.get('display_size',[480,128]),'layout_policy':self.c.get('layout_policy','Responsive')});mode=design.get('mode','Dashboard')
                if mode=='Media':q.setPixmap(QPixmap());l.setText('Media-only design · use the Editor to compare artwork.');return
                im=thumbnail(view.get('background','#101010'),view.get('layers',[]),mode,orientation(self.c),self.c.get('display_size',(480,128)));q.setPixmap(QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()))
                l.setText(design['preset_name']+' · '+mode+' · '+str(len(view.get('layers',[])))+' layers')
            def audition(_,p=picker):
                key=p.currentData();design=pi.design_for(key,self.data) if key else None
                if design:self.audition(design['preset_name'],design)
            picker.currentIndexChanged.connect(draw);trial.clicked.connect(audition);picker.setCurrentIndex(min(side,len(items)-1));draw()
        v.addWidget(QLabel('Comparison uses the same sample readings, time and artwork. LCD auditions use live settings.'))
        b=QPushButton('Done');b.clicked.connect(d.accept);v.addWidget(b);d.exec()
    def audition(self,name,design):
        try:
            from assurance_runtime import safe_state
            if safe_state(self.app_root)['active']:
                self.try_status.setText('Exit safe mode before trying a design on the LCD.');return
            self.trial_token=request(self.app_root,design,self.c,name);self.trial_started=time.time()
            self.try_status.setText('Preparing '+name+' on the LCD…');self.trial_timer.start(200);self.launch()
        except Exception as e:self.try_status.setText('Try failed: '+str(e))
    def cancel_trial(self):
        cancel(self.app_root);self.trial_token=None;self.try_status.setText('Temporary preview canceled.')
    def update_trial(self):
        if not self.trial_token:self.trial_timer.stop();return
        data=read_json(self.app_root/'try-status.json',{}) or {}
        if data.get('token')!=self.trial_token:
            if time.time()-self.trial_started>12:
                self.try_status.setText('LCD did not respond. Check Diagnostics and try again.');self.trial_token=None
            return
        state=data.get('state')
        if state=='Showing':
            if time.time()>data.get('until',0)+8:self.try_status.setText('LCD preview did not finish. Check Diagnostics.');self.trial_token=None;return
            left=max(0,math.ceil(data.get('until',0)-time.time()))
            self.try_status.setText(f'Showing on LCD · {left}s remaining'+(' · sample artwork' if data.get('fallback') else ''))
        elif state=='Finished':self.try_status.setText('Preview finished · previous display restored');self.trial_token=None
        elif state=='Failed':self.try_status.setText('LCD preview failed · '+data.get('error','Check Diagnostics'));self.trial_token=None
        elif time.time()-data.get('updated',0)>12:self.try_status.setText('LCD preview timed out');self.trial_token=None
    def resizeEvent(self,event):
        super().resizeEvent(event)
        QTimer.singleShot(0,self.reflow)
    def showEvent(self,event):
        super().showEvent(event)
        if self._dirty:self.refresh()
        elif self._pending:self._build_timer.start(0)
        self.queue_thumbnails()
    def hideEvent(self,event):
        super().hideEvent(event);self._queue.reset();self._thumb_timer.stop();self._build_timer.stop()
    def queue_thumbnails(self,*_):
        if self.isVisible() and not self.window().isMinimized():
            if self._pending and not self._build_timer.isActive():self._build_timer.start(12)
            if not self._thumb_timer.isActive():self._thumb_timer.start(10)
    def load_visible_thumbnails(self):
        if not self.isVisible() or self.window().isMinimized():self._paused=True;return
        view=self.scroll.viewport();h=view.height();near=view.rect().adjusted(0,-h,0,h)
        for (gen,key),value,failed in self._queue.drain():
            entry=self._job_cards.get(key)
            if not entry:continue
            card,label,_,_=entry
            if failed:self._failed.add(key);label.placeholder='Preview unavailable';label.update();label.setToolTip('Preview unavailable. You can still open this design.')
            elif near.intersects(QRect(card.mapTo(view,QPoint(0,0)),card.size())):
                w,hh,raw=value;label.setPixmap(QPixmap.fromImage(QImage(raw,w,hh,w*3,QImage.Format_RGB888).copy()))
        candidates=[]
        for key,(card,label,mode,custom) in self._job_cards.items():
            rect=QRect(card.mapTo(view,QPoint(0,0)),card.size())
            if not near.intersects(rect):
                if not label.pix.isNull():label.setPixmap(QPixmap())
                continue
            if key in self._failed or not label.pix.isNull():continue
            candidates.append((0 if view.rect().intersects(rect) else 1,abs(rect.y()),key,mode,custom))
        candidates.sort(key=lambda item:item[:2])
        for _,_,key,mode,custom in candidates[:8]:
            snapshot=copy.deepcopy(self.data['custom'].get(key.split(':',1)[1])) if custom else None
            self._queue.submit(key,(key,snapshot,mode,orientation(self.c),tuple(self.c.get('display_size',(480,128))),self.c.get('layout_policy','Responsive')))
        if self._queue.outstanding():self._thumb_timer.start(35)
    def reflow(self):
        if self._grid is None:return
        width=self.scroll.viewport().width();cols=max(1,min(7 if axis(self.c)=='Portrait' else 5,(width-8)//(230 if axis(self.c)=='Portrait' else 300)))
        if cols==self._columns:self.queue_thumbnails();return
        grid=self._grid
        for i in range(grid.columnCount()):grid.setColumnStretch(i,0)
        for card in self._cards:grid.removeWidget(card)
        for i,card in enumerate(self._cards):grid.addWidget(card,i//cols,i%cols)
        for i in range(cols):grid.setColumnStretch(i,1)
        self._columns=cols;self.queue_thumbnails()
    def save(self):save_config(self.root,self.data)
    def save_as_new(self):
        parent=self.window()
        suggested=pi.suggested_name(self.c,self.data)
        while True:
            name,ok=QInputDialog.getText(parent,'Save as new preset','Preset name',text=suggested)
            if not ok:return
            try:name,updated=pi.new_preset(self.data,name,self.c)
            except ValueError as e:
                QMessageBox.warning(parent,'Choose another name',str(e));suggested=name;continue
            try:save_config(self.root,updated)
            except Exception as e:QMessageBox.warning(parent,'Preset not saved',str(e));return
            self.data.clear();self.data.update(updated)
            self.collection.setCurrentText('My presets');self.clear_filters()
            QMessageBox.information(parent,'Preset saved',f'Saved "{name}" in Presets → My presets. Your current LCD output is unchanged.')
            return name
    def save_current(self):
        return self.save_as_new()
    def archive(self,name):
        if name in self.data['custom']:
            versions=self.data['versions'].setdefault(name,[]);versions.append(dict(saved=time.time(),design=copy.deepcopy(self.data['custom'][name])));self.data['versions'][name]=versions[-20:]
    def manage_presets(self):
        import tower_workflow as wf
        d=QDialog(self);d.setWindowTitle('My presets · Versions & packages');d.resize(800,580);v=QVBoxLayout(d);row=QHBoxLayout();v.addLayout(row,1);ls=QListWidget();history=QListWidget();row.addWidget(ls,1);row.addWidget(history,1)
        def populate():
            ls.clear();ls.addItems(sorted(self.data['custom']))
            if ls.count():ls.setCurrentRow(0)
        def versions(*_):
            history.clear()
            if ls.currentItem():
                for r in reversed(self.data['versions'].get(ls.currentItem().text(),[])):history.addItem(datetime.fromtimestamp(r['saved']).strftime('%Y-%m-%d %H:%M:%S'))
        ls.currentItemChanged.connect(versions)
        def duplicate():
            if not ls.currentItem():return
            n=ls.currentItem().text();p,ok=QInputDialog.getText(d,'Duplicate preset','New name',text=n+' copy')
            if ok and p.strip() and p.strip() not in self.data['custom']:self.data['custom'][p.strip()]=copy.deepcopy(self.data['custom'][n]);self.save();populate()
        def replace_with_draft():
            if not ls.currentItem():return
            n=ls.currentItem().text()
            if QMessageBox.question(d,'Update existing preset',f'Replace "{n}" with the current draft? Its previous version will be kept.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            updated=copy.deepcopy(self.data)
            records=updated.setdefault('versions',{}).setdefault(n,[])
            records.append(dict(saved=time.time(),design=copy.deepcopy(updated['custom'][n])))
            updated['versions'][n]=records[-20:]
            updated['custom'][n]=pi.draft_design(self.c)
            try:save_config(self.root,updated)
            except Exception as e:QMessageBox.warning(d,'Preset not saved',str(e));return
            self.data.clear();self.data.update(updated);versions()
        def restore():
            if not ls.currentItem() or history.currentRow()<0:return
            n=ls.currentItem().text();old=copy.deepcopy(list(reversed(self.data['versions'].get(n,[])))[history.currentRow()]['design']);self.archive(n);self.data['custom'][n]=old;self.save();versions()
        def export():
            if not ls.currentItem():return
            n=ls.currentItem().text();p,_=QFileDialog.getSaveFileName(d,'Export '+n,n+'.towerpack','TowerLCD package (*.towerpack)')
            if p:
                from ui_utils import portable_export_options
                fonts=portable_export_options(d)
                if fonts is None:return
                try:
                    warnings=wf.export_pack(p if p.endswith('.towerpack') else p+'.towerpack',self.data['custom'][n],include_fonts=fonts);QMessageBox.information(d,'Exported','Preset and local assets saved.'+('\nExport notes:\n'+'\n'.join(warnings) if warnings else ''))
                except Exception as e:QMessageBox.warning(d,'Export failed',str(e))
        def import_():
            p,_=QFileDialog.getOpenFileName(d,'Import custom preset','','TowerLCD package (*.towerpack)')
            if p:
                try:
                    design=wf.import_pack(p,self.app_root);name,ok=QInputDialog.getText(d,'Import preset','Name',text=__import__('pathlib').Path(p).stem)
                    if ok and name.strip():self.archive(name);self.data['custom'][name]=design;self.save();populate()
                except Exception as e:QMessageBox.warning(d,'Import failed',str(e))
        bar=QHBoxLayout();v.addLayout(bar)
        for t,fn in [('Duplicate',duplicate),('Update from draft…',replace_with_draft),('Restore selected version',restore),('Export package',export),('Import package',import_)]:
            b=QPushButton(t);b.clicked.connect(fn);bar.addWidget(b)
        b=QPushButton('Done');b.clicked.connect(d.accept);v.addWidget(b);populate();d.exec();self.refresh()
    def card_menu(self,card,pos,key):
        m=QMenu(card);m.addAction('Duplicate as custom preset',lambda:self.duplicate_key(key));m.exec(card.mapToGlobal(pos))
    def refresh(self,*_):
        if not self.isVisible():self._dirty=True;self._queue.reset();return
        self._dirty=False;self._queue.reset();self._thumb_timer.stop();self._build_timer.stop()
        self._cards=[];self._job_cards={};self._failed=set();self._columns=0
        panel=QWidget();grid=QGridLayout(panel);grid.setContentsMargins(2,2,4,2);grid.setSpacing(8);grid.setAlignment(Qt.AlignTop);self._grid=grid;self.scroll.setWidget(panel)
        items=filter_catalog(self.data,self.collection.currentText(),pi.usage(self.app_root),self.search.text(),self.category.currentText(),self.layout_filter.currentText(),self.sort.currentText())
        self._pending=deque(items);self._total=len(items)
        self.count_label.setText(f'{self._total} matching presets')
        self.reflow()
        if not items:
            empty=QLabel('No matching presets. Clear filters or choose a different collection.');empty.setWordWrap(True);grid.addWidget(empty,0,0);return
        self.build_batch()
    def build_batch(self):
        if not self.isVisible() or self.window().isMinimized() or self._grid is None:self._paused=True;return
        # Keep input responsive even when All presets exposes hundreds of cards.
        if not self._columns:self.reflow()
        for _ in range(10):
            if not self._pending:break
            name,mode,custom=self._pending.popleft();card=self.make_card(name,mode,custom)
            i=len(self._cards);self._cards.append(card);self._grid.addWidget(card,i//max(1,self._columns),i%max(1,self._columns))
        self.count_label.setText(f'{self._total} matching presets'+(f' · {len(self._cards)} loaded' if self._pending else ''))
        self.queue_thumbnails()
        if self._pending:self._build_timer.start(12)
    def make_card(self,name,mode,custom):
        key=('custom:' if custom else 'built:')+name;cw,ch=canvas_size(self.c);tall=ch/cw>1.7
        card=QFrame();card.setObjectName('presetCard');card.setContextMenuPolicy(Qt.CustomContextMenu)
        card.customContextMenuRequested.connect(lambda pos:self.card_menu(card,pos,key))
        v=QVBoxLayout(card);v.setContentsMargins(10,10,10,10);v.setSpacing(7)
        label=PreviewSurface(minimum=200,preferred=305,maximum=330,preferred_width=160) if tall else PreviewSurface(minimum=76,preferred=max(92,min(235,round(265*ch/cw))),maximum=max(115,min(280,round(280*ch/cw))),preferred_width=280)
        label.setAccessibleName('Sample preview of '+name);v.addWidget(label);self._job_cards[key]=(card,label,mode,custom)
        r=QHBoxLayout();title=QLabel(name);title.setObjectName('cardTitle');title.setTextFormat(Qt.PlainText);title.setWordWrap(True);title.setToolTip(name);r.addWidget(title,1)
        fav=QPushButton('★' if key in self.data['favorites'] else '☆');fav.setFixedWidth(35);fav.setAccessibleName('Favorite '+name);fav.setToolTip('Add or remove favorite');r.addWidget(fav);v.addLayout(r)
        style=style_categories(name,custom)
        kind='Clock + artwork' if not custom and name in CLOCK_OVERLAYS else 'Live clock' if not custom and name in CLOCKS else 'Media overlay' if mode=='Media + stats' else 'Media only' if mode=='Media' else 'Dashboard'
        detail=QLabel(' · '.join([style[-1],kind]+(['Archived'] if not custom and name in RETIRED else [])));detail.setObjectName('muted');detail.setTextFormat(Qt.PlainText);detail.setWordWrap(True);v.addWidget(detail)
        def get_design():
            design=pi.design_for(key,self.data)
            if not design:self.try_status.setText('This preset is no longer available.')
            return design
        def choose(checked=False,chosen_mode=mode,apply=False):
            design=get_design()
            if not design:return
            self.designer.checkpoint();install_design(self.c,{**design,'mode':chosen_mode,'preset_name':name,'preset_key':key});self.designer.refresh(0);self.select(chosen_mode,not apply)
            if apply:self.apply()
        r=QHBoxLayout();v.addLayout(r)
        for text,fn in [('Customize',choose),('Apply',lambda checked=False:choose(apply=True))]:
            b=QPushButton(text);b.setToolTip(text+' '+name);b.clicked.connect(fn);r.addWidget(b)
            if text=='Apply':b.setObjectName('primary')
        def audition():
            design=get_design()
            if design:self.audition(name,design)
        b=QPushButton('Try on LCD · 5s');b.clicked.connect(audition);v.addWidget(b)
        def favorite():
            f=self.data['favorites'];f.remove(key) if key in f else f.append(key);self.save()
            if self.collection.currentText()=='Favorites' or self.sort.currentText()=='Favorites first' or self.search.text().strip():self.refresh()
            else:fav.setText('★' if key in f else '☆')
        fav.clicked.connect(favorite)
        if not custom and (name in CREATIVE_FULL or name in ATELIER_FULL or name in NEXUS_NAMES or name in ATELIER2_FULL or (name in CLOCKS and name not in CLOCK_OVERLAYS)):
            overlay=QPushButton('Use with background');overlay.clicked.connect(lambda checked=False:choose(chosen_mode='Media + stats'));v.addWidget(overlay)
        return card
    def resume_previews(self):
        if self._paused and self.isVisible() and not self.window().isMinimized():
            self._paused=False;self.queue_thumbnails()
    def close_previews(self):
        self._build_timer.stop();self._thumb_timer.stop();self._queue.close()
