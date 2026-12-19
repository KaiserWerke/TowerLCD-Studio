"""Atelier II tools. All effect changes are drafts until accepted by the user."""
import copy,json,hashlib,shutil,os,math
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt,QTimer,QSize
from PySide6.QtGui import QPixmap,QImage,QColor,QIcon
from PySide6.QtWidgets import *
import refine_runtime as rr
from PIL import Image,ImageDraw,ImageOps
from designer_render import layer,compose,KINDS,SENSORS,font
from designer_geometry import bounds
from clock_render import CLOCK_KINDS,CLOCK_FONTS
from display_orientation import canvas_size
import designer_effects as fx
import music_widgets as mw
import spectrum as sp
from nexus_music import SAMPLE
from sensor_data import infer_unit

ROOT=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TowerLCD'
def prefs():
    try:return json.loads((ROOT/'designer-library.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}
def remember(key,value):
    d=prefs();d[key]=value;ROOT.mkdir(parents=True,exist_ok=True);p=ROOT/'designer-library.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,indent=2),encoding='utf-8');tmp.replace(p)
def favorite(key,value):
    items=prefs().get(key,[])
    if value in items:items.remove(value)
    else:items.append(value)
    remember(key,items)
def recent(key,value):
    items=prefs().get(key,[]);remember(key,[value]+[v for v in items if v!=value][:24])
def managed(path,folder):
    src=Path(path);digest=hashlib.sha256(src.read_bytes()).hexdigest()[:12];dest=ROOT/'design-assets'/folder/(digest+'-'+src.name);dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copy2(src,dest)
    return str(dest)
def pix(im):
    im=im.convert('RGB');return QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy())
def preview_scene(ed,layers):
    cfg={**ed.c,'layers':layers};size=canvas_size(cfg);track=getattr(ed,'music_track',None)
    raw=getattr(ed,'preview_raw',None)
    if raw and len(raw)==size[0]*size[1]*3:base=Image.frombytes('RGB',size,raw)
    else:
        try:
            if not cfg.get('media'):raise ValueError('No media')
            with Image.open(cfg['media']) as im:base=ImageOps.fit(im.convert('RGB'),size)
        except (OSError,ValueError):base=Image.new('RGB',size,cfg.get('background','#151820'))
    reads,hist,units=ed.monitor.snapshot
    if not reads:reads=dict(zip(SENSORS,[48,32,57,72]));hist={}
    return compose(base,cfg,reads,hist,units,music=track or SAMPLE if getattr(ed,'music_editor',False) else track,audio=getattr(ed,'audio_context',None))
def preview_label(parent):
    p=QLabel(parent);p.setAlignment(Qt.AlignCenter);p.setMinimumSize(420,220);p.setStyleSheet('background:#101116;border:1px solid #444;border-radius:8px');return p

def dialog_buttons(layout,dialog,accept='Apply'):
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);buttons.button(QDialogButtonBox.Ok).setText(accept);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons);return buttons
def title(layout,text,sub=None):
    q=QLabel(text);q.setStyleSheet('font-size:22px;font-weight:700');layout.addWidget(q)
    if sub:q=QLabel(sub);q.setWordWrap(True);layout.addWidget(q)
def color_button(value,changed,parent):
    b=QPushButton(value);b.setStyleSheet('border-left:16px solid '+value)
    def pick():
        c=QColorDialog.getColor(QColor(*__import__('PIL.ImageColor',fromlist=['getcolor']).getcolor(b.text(),'RGBA')),parent,'Choose color',QColorDialog.ShowAlphaChannel)
        if c.isValid():
            # QColor name() uses ARGB; gradient stop syntax uses RRGGBBAA.
            v=c.name()+('%02x'%c.alpha() if c.alpha()!=255 else '');b.setText(v);b.setStyleSheet('border-left:16px solid '+c.name());changed(v)
    b.clicked.connect(pick);return b

class EffectsDialog(QDialog):
    def __init__(self,ed):
        super().__init__(ed);self.ed=ed;self.setWindowTitle('Atelier II · Layer effects');self.resize(1250,650)
        selected=[q for q in ed.selection() if rr.allowed_appearance(q)];self.indices=[i for i,q in enumerate(ed.layers) if any(q is l for l in selected)];self.draft=copy.deepcopy(ed.layers);self.values={**fx.DEFAULTS,**selected[0]};self.changes={}
        outer=QVBoxLayout(self);title(outer,'Layer effects',f'{len(selected)} selected · changes are non-destructive and previewed on your layout.')
        main=QHBoxLayout();outer.addLayout(main,1);self.preview=preview_label(self);main.addWidget(self.preview,1);right=QTabWidget();main.addWidget(right,1)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.setInterval(60);self.timer.timeout.connect(self.render)
        def tab(name):
            area=QScrollArea();area.setWidgetResizable(True);p=QWidget();f=QFormLayout(p);f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow);f.setVerticalSpacing(9);area.setWidget(p);right.addTab(area,name);return f
        def field(f,key,label,values=None,limits=None):
            v=self.values[key]
            if values:q=QComboBox();q.addItems(values);q.setCurrentText(str(v));q.currentTextChanged.connect(lambda v:self.change(key,v))
            elif isinstance(v,bool):q=QCheckBox();q.setChecked(v);q.toggled.connect(lambda v:self.change(key,v))
            elif limits:q=QSpinBox();q.setRange(*limits);q.setValue(v);q.valueChanged.connect(lambda v:self.change(key,v))
            elif key=='shadow_color':q=color_button(v,lambda v:self.change(key,v),self)
            else:q=QLineEdit(str(v));q.editingFinished.connect(lambda:self.change(key,q.text()))
            f.addRow(label,q);return q
        f=tab('Gradient');field(f,'gradient_mode','Type',['Off','Linear','Radial','Angular']);field(f,'gradient_angle','Angle °',limits=(-360,360));field(f,'gradient_center_x','Center X %',limits=(0,100));field(f,'gradient_center_y','Center Y %',limits=(0,100));field(f,'gradient_radius','Radius %',limits=(1,200))
        self.stop_table=QTableWidget(0,2);self.stop_table.setHorizontalHeaderLabels(['Position %','Color / alpha']);self.stop_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.stop_table.setMinimumHeight(155);f.addRow(self.stop_table)
        self.stop_rows=[] 
        for p,c in fx.stops(self.values['gradient_stops']):self.add_stop(round(p),'#'+''.join('%02x'%v for v in (c if c[3]!=255 else c[:3])),False)
        r=QHBoxLayout();b=QPushButton('Add stop');b.clicked.connect(lambda:self.add_stop(50,'#ffffff'));r.addWidget(b);b=QPushButton('Remove selected stop');b.clicked.connect(self.remove_stop);r.addWidget(b);f.addRow(r)
        note=QLabel('A gradient recolors the painted layer, preserving its alpha. Color buttons also support transparency. Off retains the original two-color text gradient.');note.setWordWrap(True);f.addRow(note)
        f=tab('Mask / blend');field(f,'blend_mode','Blend',['Normal']+list(fx.BLENDS));field(f,'layer_mask','Mask',['None','Rectangle','Rounded','Ellipse','Polygon','Image']);field(f,'mask_invert','Invert');field(f,'mask_feather','Feather px',limits=(0,40));field(f,'mask_inset','Inset px',limits=(0,128));field(f,'radius','Round radius',limits=(0,64));field(f,'mask_points','Polygon x,y %');field(f,'mask_channel','Image channel',['Auto','Alpha','Luminance'])
        path=QLabel(Path(self.values['mask_image']).name or 'No image selected');path.setWordWrap(True);f.addRow('Mask file',path);b=QPushButton('Choose mask image');f.addRow(b)
        def choose():
            p,_=QFileDialog.getOpenFileName(self,'Choose mask','','Images (*.png *.jpg *.webp *.bmp *.gif)')
            if p:
                try:self.change('mask_image',managed(p,'masks'));path.setText(Path(p).name);self.change('layer_mask','Image')
                except OSError as e:QMessageBox.warning(self,'Import failed',str(e))
        b.clicked.connect(choose);note=QLabel('White reveals the layer; black hides it. Masks apply before layer rotation.');note.setWordWrap(True);f.addRow(note)
        f=tab('Glass / shadow');field(f,'glass_style','Glass material',['Classic','Frosted','Clear','Smoked','Prism']);field(f,'blur','Backdrop blur',limits=(0,30));field(f,'tint','Tint %',limits=(0,100));field(f,'glass_highlight','Light reflection %',limits=(0,100));field(f,'glass_rim','Edge reflection %',limits=(0,100));field(f,'shadow_strength','Drop shadow %',limits=(0,100));field(f,'shadow_blur','Shadow blur px',limits=(0,24));field(f,'shadow_x','Shadow X',limits=(-64,64));field(f,'shadow_y','Shadow Y',limits=(-64,64));field(f,'shadow_color','Shadow color');field(f,'rotation_pivot','Rotation anchor',['Top left','Center']);note=QLabel('Glass material settings affect Glass widgets; drop shadow and rotation anchor work on all layers.');note.setWordWrap(True);f.addRow(note)
        f=tab('Typography');field(f,'text_layout','Text layout',['Legacy','Single line','Wrap']);field(f,'text_vertical','Vertical align',['Top','Center','Bottom']);field(f,'text_lines','Maximum lines',limits=(1,8));field(f,'text_min_size','Minimum size',limits=(5,128));field(f,'text_line_gap','Line gap px',limits=(0,32));field(f,'text_case','Case',['Original','Uppercase','Lowercase']);field(f,'spacing','Letter spacing',limits=(0,20));field(f,'align','Horizontal align',['Left','Center','Right']);note=QLabel('Text / Value widgets support the new layout. Music text retains its own metadata wrapping settings; changing line gap also works on music text when its layout is not Legacy.');note.setWordWrap(True);f.addRow(note)
        row=QHBoxLayout();reset=QPushButton('Reset effects & apply');row.addWidget(reset);row.addStretch();outer.addLayout(row);reset.clicked.connect(self.reset)
        dialog_buttons(outer,self,'Apply effects');self.render()
    def add_stop(self,p,c,update=True):
        i=self.stop_table.rowCount();self.stop_table.insertRow(i);s=QSpinBox();s.setRange(0,100);s.setValue(p);self.stop_table.setCellWidget(i,0,s)
        b=color_button(c,lambda v:self.read_stops(),self);self.stop_table.setCellWidget(i,1,b);self.stop_rows.append((s,b));s.valueChanged.connect(lambda _:self.read_stops())
        if update:self.read_stops()
    def remove_stop(self):
        i=self.stop_table.currentRow()
        if i>=0 and len(self.stop_rows)>2:self.stop_rows.pop(i);self.stop_table.removeRow(i);self.read_stops()
    def read_stops(self):
        self.change('gradient_stops',';'.join(f'{s.value()}:{b.text()}' for s,b in self.stop_rows))
    def change(self,key,value):
        self.values[key]=value;self.changes[key]=value
        for i in self.indices:self.draft[i][key]=value
        self.timer.start()
    def render(self):
        try:
            im=preview_scene(self.ed,self.draft);self.preview.setPixmap(pix(im).scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.FastTransformation))
        except Exception as e:self.preview.setText('Preview unavailable: '+str(e))
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,'timer'):self.timer.start()
    def reset(self):
        # Reset only this dialog's new visual effects, leaving content and bindings intact.
        self.changes.update({k:v for k,v in fx.DEFAULTS.items() if k not in ('image_path','image_fit','group_name','group_path','group_names','layer_uid','artwork_role')})
        self.done(2)

def edit_effects(ed):
    if not any(rr.allowed_appearance(q) for q in ed.selection()):return
    d=EffectsDialog(ed)
    if d.exec() in (QDialog.Accepted,2) and d.changes:
        ed.checkpoint()
        for q in ed.selection():rr.update(q,**d.changes)
        ed.properties()

def stock_widgets():
    from nexus_presets import SAMPLES
    out=[]
    for k in KINDS:
        common=dict(x=0,y=0,w=120,h=62,color='#75e0dd',track='#263641',size=34,radius=5)
        q=layer(k,**common)
        if k in ('Text','Value'):q.update(text='TELEMETRY',font='bahnschrift.ttf',size=24 if k=='Text' else 34)
        elif k=='Glass':q.update(w=140,h=70,fill='#24384b',glass_style='Frosted',tint=40)
        elif k=='Shape':q.update(fill='#193646',gradient_mode='Linear',gradient_stops='0:#2dd4bf;100:#172554')
        elif k=='Album artwork':q.update(w=80,h=80,music_empty='Placeholder')
        elif k=='Music text':q.update(w=160,h=65,music_lines=2,music_empty='Placeholder')
        elif k=='Music progress':q.update(w=120,h=10)
        elif k=='Clock text':q.update(w=145,h=60,clock_format='%H:%M',size=44,font='consolab.ttf')
        elif k in ('Bar','Segments','Heat strip','Slanted segments'):q.update(h=12,sensor='GPU load')
        elif k in ('Ring','Gauge','Dual ring','Clock dial','Radial segments'):q.update(w=76,h=76)
        elif k=='Image':q.update(w=80,h=80)
        elif k=='Media window':q.update(w=110,h=86)
        group='Audio' if k in sp.KINDS else 'Music' if k in mw.KINDS else 'Clocks' if k in CLOCK_KINDS else 'Decorative' if k in ('Text','Glass','Shape','Image','Polygon','Rule','Ornament','Media window') else 'Telemetry'
        out.append((k,group,[q]))
    def stack(name,group,ls):out.append((name,group,ls))
    stack('Frosted temperature card','Components',[layer('Glass',x=0,y=0,w=145,h=80,glass_style='Frosted',fill='#122735',tint=55,radius=12),layer('Text',x=10,y=8,w=125,h=16,text='CPU TEMPERATURE',size=12,spacing=1),layer('Value',x=10,y=25,w=125,h=35,size=33,suffix='°',color='#81e6e0',font='bahnschrift.ttf'),layer('Bar',x=10,y=65,w=125,h=5,color='#81e6e0')])
    stack('Two-line track card','Components',[layer('Album artwork',x=0,y=0,w=64,h=64,music_empty='Placeholder',radius=8),layer('Music text',x=72,y=3,w=124,h=34,size=22,music_lines=2,music_field='Title'),layer('Music text',x=72,y=40,w=124,h=20,size=13,music_field='Artist',color='#9da9bb')])
    stack('Utilization / history','Components',[layer('Text',x=0,y=0,w=125,h=14,text='GPU UTILIZATION',size=11,color='#b4b6c8'),layer('Value',x=0,y=15,w=125,h=32,size=28,sensor='GPU load',font='consolab.ttf',color='#a78bfa'),layer('Area graph',x=0,y=47,w=125,h=31,sensor='GPU load',color='#a78bfa',track='#272938',thickness=2)])
    return out

def widget_thumb(ls):
    x,y,w,h=bounds(ls);scale=min(224/max(1,w),82/max(1,h),2)
    shifted=[]
    for l in ls:
        q=copy.deepcopy(l);q.update(x=round((l['x']-x)*scale+(240-w*scale)/2),y=round((l['y']-y)*scale+(100-h*scale)/2),w=max(1,round(l['w']*scale)),h=max(1,round(l['h']*scale)),size=max(5,round(l['size']*scale)));shifted.append(q)
    # Render in native-sized scene then crop precisely for thumbnail; use supplied data.
    reads=dict(zip(SENSORS,[47,31,58,67]));hist={k:[45+25*math.sin(t*.17+i) for t in range(60)] for i,k in enumerate(SENSORS)}
    base=Image.new('RGB',(480,128),'#182330');d=ImageDraw.Draw(base);d.polygon([(0,128),(120,8),(240,128)],fill='#283c58')
    mode='Media + stats' if any(l['kind']=='Media window' for l in ls) else 'Dashboard'
    im=compose(base,dict(mode=mode,background='#121821',layers=shifted),reads,hist,music=SAMPLE,audio=sp.sample_audio())
    return pix(im.crop((0,0,240,100)))

class WidgetLibrary(QDialog):
    def __init__(self,ed):
        super().__init__(ed);self.ed=ed;self.result_layers=None;self.setWindowTitle('Atelier II · Widget library');self.resize(1140,710);v=QVBoxLayout(self);title(v,'Widget library','Insert fully editable, native LCD widgets or saved components.')
        self.items=stock_widgets()
        for p in sorted(ed.components.glob('*.json')):
            try:
                data=json.loads(p.read_text(encoding='utf-8'));ls=data if isinstance(data,list) else data['layers'];self.items.append((p.stem,'My components',[layer(**q) for q in ls]))
            except (OSError,ValueError,KeyError,TypeError):pass
        row=QHBoxLayout();v.addLayout(row);self.search=QLineEdit();self.search.setPlaceholderText('Search widgets or components');row.addWidget(self.search,1);self.cat=QComboBox();self.cat.addItems(['All','Telemetry','Clocks','Music','Audio','Decorative','Components','My components','Favorites','Recent']);row.addWidget(self.cat);self.fav=QPushButton('☆ Favorite');row.addWidget(self.fav)
        self.list=QListWidget();self.list.setViewMode(QListView.IconMode);self.list.setResizeMode(QListView.Adjust);self.list.setMovement(QListView.Static);self.list.setIconSize(QSize(240,100));self.list.setGridSize(QSize(266,139));self.list.setUniformItemSizes(True);self.list.setWordWrap(True);self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);self.list.setSpacing(3);v.addWidget(self.list,1)
        self.icons={};self.jobs=[];self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.paint_batch)
        self.search.textChanged.connect(self.populate);self.cat.currentTextChanged.connect(self.populate);self.fav.clicked.connect(self.toggle);self.list.itemDoubleClicked.connect(lambda _:self.accept_widget());buttons=dialog_buttons(v,self,'Insert selected');buttons.accepted.disconnect();buttons.accepted.connect(self.accept_widget);self.populate()
    def populate(self,*_):
        self.timer.stop();self.jobs=[];self.list.clear();c=self.cat.currentText();q=self.search.text().lower();p=prefs();idx=list(range(len(self.items)))
        if c=='Recent':idx.sort(key=lambda i:p.get('recent_widgets',[]).index(self.items[i][0]) if self.items[i][0] in p.get('recent_widgets',[]) else 999)
        for i in idx:
            n,g,ls=self.items[i]
            if q not in (n+' '+g).lower() or c not in ('All','Favorites','Recent') and c!=g or c=='Favorites' and n not in p.get('widget_favorites',[]) or c=='Recent' and n not in p.get('recent_widgets',[]):continue
            item=QListWidgetItem(('★ ' if n in p.get('widget_favorites',[]) else '')+n);item.setData(Qt.UserRole,i);item.setSizeHint(QSize(253,133));item.setTextAlignment(Qt.AlignHCenter);item.setToolTip(g+' · '+str(len(ls))+' layers');self.list.addItem(item)
            if i in self.icons:item.setIcon(self.icons[i])
            else:self.jobs.append((item,i))
        if self.list.count():self.list.setCurrentRow(0)
        self.timer.start(1)
    def paint_batch(self):
        for _ in range(min(3,len(self.jobs))):
            item,i=self.jobs.pop(0)
            try:self.icons[i]=QIcon(widget_thumb(self.items[i][2]));item.setIcon(self.icons[i])
            except Exception:pass
        if self.jobs:self.timer.start(1)
    def toggle(self):
        item=self.list.currentItem()
        if item:favorite('widget_favorites',self.items[item.data(Qt.UserRole)][0]);self.populate()
    def accept_widget(self):
        item=self.list.currentItem()
        if not item:return
        n,g,ls=self.items[item.data(Qt.UserRole)];recent('recent_widgets',n);self.result_layers=copy.deepcopy(ls);self.accept()

def insert_widget(ed):
    d=WidgetLibrary(ed)
    if d.exec()!=QDialog.Accepted or not d.result_layers:return
    ls=d.result_layers;W,H=canvas_size(ed.c);x,y,w,h=bounds(ls);scale=min(1,(W-8)/max(1,w),(H-8)/max(1,h));group=__import__('uuid').uuid4().hex if len(ls)>1 else ''
    for q in ls:q.update(group_path=[group] if group else [],group_names=['Widget component'] if group else [],x=round((q['x']-x)*scale+(W-w*scale)/2),y=round((q['y']-y)*scale+(H-h*scale)/2),w=max(1,round(q['w']*scale)),h=max(1,round(q['h']*scale)),size=max(5,round(q['size']*scale)),group=group,group_name='Widget component' if group else '')
    ed.checkpoint();start=len(ed.layers);ed.layers.extend(ls);ed.refresh(start)
    ed.list.blockSignals(True)
    for i in range(start,len(ed.layers)):ed.list.item(i).setSelected(True)
    ed.list.blockSignals(False);ed.properties()

class FontManager(QDialog):
    def __init__(self,ed):
        super().__init__(ed);self.chosen=None;self.setWindowTitle('Atelier II · Font manager');self.resize(920,620);v=QVBoxLayout(self);title(v,'Font manager','Browse Windows fonts and import local TTF, OTF or TTC files. Imported copies stay in TowerLCD.')
        r=QHBoxLayout();v.addLayout(r);self.search=QLineEdit();self.search.setPlaceholderText('Search font names');r.addWidget(self.search,1);self.filter=QComboBox();self.filter.addItems(['All fonts','Favorites','Recent','Imported']);r.addWidget(self.filter);b=QPushButton('Import fonts');b.clicked.connect(self.import_);r.addWidget(b);b=QPushButton('☆ Favorite');b.clicked.connect(self.toggle);r.addWidget(b)
        content=QHBoxLayout();v.addLayout(content,1);self.list=QListWidget();content.addWidget(self.list,1);right=QVBoxLayout();content.addLayout(right,2);self.sample=QLineEdit('23:58  ·  72°C  ·  Atelier');right.addWidget(self.sample);self.preview=preview_label(self);right.addWidget(self.preview,1);self.name=QLabel();right.addWidget(self.name)
        self.search.textChanged.connect(self.populate);self.filter.currentTextChanged.connect(self.populate);self.list.currentItemChanged.connect(self.render);self.sample.textChanged.connect(self.render);self.list.itemDoubleClicked.connect(lambda _:self.pick());buttons=dialog_buttons(v,self,'Use font');buttons.accepted.disconnect();buttons.accepted.connect(self.pick);self.populate()
    def fonts(self):
        roots=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts',ROOT/'design-assets'/'fonts',Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Microsoft'/'Windows'/'Fonts']
        items={n:n for n in ('segoeui.ttf','segoeuib.ttf','bahnschrift.ttf','consola.ttf','consolab.ttf','georgia.ttf','georgiai.ttf','palab.ttf','arialbd.ttf','impact.ttf')+tuple(CLOCK_FONTS)+('LCD Seven Segment','LCD Dot Matrix')}
        for root in roots:
            if root.exists():
                for p in root.iterdir():
                    if p.suffix.lower() in ('.ttf','.otf','.ttc'):items[str(p)]=p.name.split('-',1)[-1] if root.name=='fonts' else p.name
        return items
    def populate(self,*_):
        self.list.clear();p=prefs();q=self.search.text().lower();f=self.filter.currentText();items=self.fonts()
        pairs=sorted(items.items(),key=lambda x:x[1].lower())
        if f=='Recent':pairs.sort(key=lambda x:p.get('recent_fonts',[]).index(x[0]) if x[0] in p.get('recent_fonts',[]) else 999)
        for path,name in pairs:
            if q not in name.lower() or f=='Favorites' and path not in p.get('font_favorites',[]) or f=='Recent' and path not in p.get('recent_fonts',[]) or f=='Imported' and str(ROOT/'design-assets'/'fonts') not in path:continue
            it=QListWidgetItem(('★ ' if path in p.get('font_favorites',[]) else '')+name);it.setData(Qt.UserRole,path);self.list.addItem(it)
        if self.list.count():self.list.setCurrentRow(0)
    def render(self,*_):
        item=self.list.currentItem()
        if not item:return
        n=item.data(Qt.UserRole);self.name.setText(item.text());im=Image.new('RGB',(540,200),'#161a22');d=ImageDraw.Draw(im);s=self.sample.text() or 'Atelier';ft=font(n,48)
        if n in CLOCK_FONTS or n.startswith('LCD '):
            q=layer('Clock text',x=10,y=12,w=460,h=100,font=n,clock_format='%H:%M:%S',size=70,color='#d5e0ff',align='Center');example=compose(Image.new('RGB',(480,128)),dict(mode='Dashboard',layers=[q],background='#161a22'),{},now=datetime(2026,12,18,10,28,42).astimezone());im.paste(example.resize((480,128)),(30,36))
        else:
            size=48
            while size>13 and d.textlength(s,font=ft)>510:size-=1;ft=font(n,size)
            d.text((20,54),s,font=ft,fill='#f3f4fa');d.text((20,130),'Aa Bb Cc 0123456789',font=font(n,23),fill='#a7b8c9')
        self.preview.setPixmap(pix(im).scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def import_(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Import local fonts','','Fonts (*.ttf *.otf *.ttc)')
        for p in paths:
            try:
                from PIL import ImageFont
                ImageFont.truetype(p,20);managed(p,'fonts')
            except (OSError,ValueError) as e:QMessageBox.warning(self,'Font unavailable',str(e))
        if paths:self.filter.setCurrentText('Imported');self.populate()
    def toggle(self):
        i=self.list.currentItem()
        if i:favorite('font_favorites',i.data(Qt.UserRole));self.populate()
    def pick(self):
        i=self.list.currentItem()
        if i:self.chosen=i.data(Qt.UserRole);recent('recent_fonts',self.chosen);self.accept()

def choose_font(ed):
    if not any(rr.allowed_appearance(q) for q in ed.selection()):return
    d=FontManager(ed)
    if d.exec()==QDialog.Accepted and d.chosen:
        ed.checkpoint()
        for q in ed.selection():
            if rr.allowed_appearance(q) and q['kind'] in ('Text','Value','Music text','Clock text','Calendar','Clock dial'):q['font']=d.chosen
        ed.properties()

class PaletteStudio(QDialog):
    def __init__(self,ed):
        super().__init__(ed);self.ed=ed;self.colors=[];self.chosen=None;self.setWindowTitle('Atelier II · Palette studio');self.resize(900,550);v=QVBoxLayout(self);title(v,'Palette studio','Extract, save and apply colors without changing sensor or music bindings.')
        row=QHBoxLayout();v.addLayout(row);b=QPushButton('Current media');b.clicked.connect(self.current);row.addWidget(b);b=QPushButton('Open artwork');b.clicked.connect(self.open);row.addWidget(b);b=QPushButton('Album cover');b.clicked.connect(self.album);row.addWidget(b);b=QPushButton('Save palette');b.clicked.connect(self.save);row.addWidget(b)
        self.preview=preview_label(self);v.addWidget(self.preview,1);self.swatches=QHBoxLayout();v.addLayout(self.swatches);self.saved=QComboBox();self.saved.addItems(['Saved palettes…']+list(prefs().get('palettes',{})));self.saved.currentTextChanged.connect(self.load);v.addWidget(self.saved)
        r=QHBoxLayout();v.addLayout(r);self.role=QComboBox();self.role.addItems(['Match layer colors','Selected swatch → primary','Selected swatch → fill','Selected swatch → background','Live album colors','Adaptive media artwork']);r.addWidget(self.role,1);self.swatch=QLabel('Choose a swatch');r.addWidget(self.swatch);dialog_buttons(v,self,'Apply palette')
        if getattr(ed,'music_editor',False):self.album()
        else:self.current()
    def show_palette(self,colors,im=None):
        self.colors=colors;self.chosen=colors[0] if colors else None;self.swatch.setText(self.chosen or 'No colors')
        while self.swatches.count():
            it=self.swatches.takeAt(0)
            if it.widget():it.widget().deleteLater()
        for c in colors:
            b=QPushButton(c);b.setMinimumHeight(52);rgb=tuple(int(c[i:i+2],16) for i in (1,3,5));b.setStyleSheet('background:'+c+';color:'+('#111111' if sum(rgb)>360 else '#ffffff'));b.clicked.connect(lambda _,c=c:self.select_color(c));self.swatches.addWidget(b)
        if im is not None:self.preview.setPixmap(pix(im).scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        else:self.preview.setText('Saved palette')
    def select_color(self,c):self.chosen=c;self.swatch.setText(c)
    def current(self):
        try:
            raw=getattr(self.ed,'preview_raw',None);size=canvas_size(self.ed.c)
            if raw and len(raw)==size[0]*size[1]*3:im=Image.frombytes('RGB',size,raw)
            else:
                if not self.ed.c.get('media'):raise ValueError('No media')
                with Image.open(self.ed.c['media']) as src:im=src.convert('RGB')
            self.show_palette(fx.palette(im),im)
        except (OSError,ValueError):self.preview.setText('Select media in the Media tab, or open an artwork file.')
    def open(self):
        p,_=QFileDialog.getOpenFileName(self,'Open artwork','','Images (*.png *.jpg *.jpeg *.webp *.gif *.bmp)')
        if p:
            try:
                with Image.open(p) as src:im=ImageOps.exif_transpose(src).convert('RGB')
                self.show_palette(fx.palette(im),im)
            except (OSError,ValueError) as e:QMessageBox.warning(self,'Artwork unavailable',str(e))
    def album(self):
        track=getattr(self.ed,'music_track',None) or SAMPLE;im=mw.artwork(mw.art_key(track));self.show_palette(fx.palette(im),im)
    def save(self):
        if not self.colors:return
        name,ok=QInputDialog.getText(self,'Save palette','Name')
        if ok and name.strip():
            data=prefs().get('palettes',{});data[name.strip()]=self.colors;remember('palettes',data);self.saved.clear();self.saved.addItems(['Saved palettes…']+list(data));self.saved.setCurrentText(name.strip())
    def load(self,n):
        p=prefs().get('palettes',{}).get(n)
        if p:self.show_palette(p)

def apply_palette(ed):
    d=PaletteStudio(ed)
    if d.exec()!=QDialog.Accepted:return
    role=d.role.currentText();ls=[q for q in (ed.selection() or ed.layers) if rr.allowed_appearance(q)]
    if role=='Adaptive media artwork':
        ed.checkpoint()
        for q in ls:
            if q['kind'] not in ('Album artwork','Media window','Image'):q['artwork_role']='Light ink' if q['kind'] in ('Text','Value','Music text','Clock text') else 'Dark surface' if q['kind'] in ('Glass','Shape','Polygon') else 'Accent';q['music_palette']='Fixed'
        ed.properties();return
    if role=='Live album colors':
        ed.checkpoint();ed.c['music_accent']='Artwork'
        for q in ls:
            if q['kind']!='Album artwork':q['artwork_role']='Fixed';q['music_palette']='Light ink' if q['kind'] in ('Text','Value','Music text','Clock text') else 'Dark surface' if q['kind'] in ('Glass','Shape','Polygon') else 'Accent'
        ed.properties();return
    if not d.chosen:return
    ed.checkpoint()
    if role.endswith('background'):ed.c['background']=d.chosen
    elif role.endswith('primary') or role.endswith('fill'):
        for q in ls:q['color' if role.endswith('primary') else 'fill']=d.chosen;q['music_palette']='Fixed';q['artwork_role']='Fixed'
    else:
        def rgb(c):return tuple(int(c[i:i+2],16) for i in (1,3,5))
        colors=sorted(d.colors,key=lambda c:sum(rgb(c)));dark=colors[0];light=colors[-1];accent=max(colors,key=lambda c:max(rgb(c))-min(rgb(c)))
        if sum(rgb(light))-sum(rgb(dark))<200:light='#f3f6fa' if sum(rgb(dark))<400 else '#151820'
        for q in ls:
            if q['kind'] in ('Media window','Image','Album artwork'):continue
            q.update(color=light if q['kind'] in ('Text','Value','Music text','Clock text','Calendar') else accent,track=dark,fill=dark,border=accent,music_palette='Fixed',artwork_role='Fixed')
    ed.properties()

def group_browser(ed):
    import tower_workflow as wf
    d=QDialog(ed);d.resize(620,600);d.setWindowTitle('Nested layer groups');v=QVBoxLayout(d);title(v,'Layer groups','Select a group or enter it to work on nested children. Group membership does not change Z-order.')
    tree=QTreeWidget();tree.setHeaderLabels(['Group / layer','Type']);tree.setSelectionMode(QAbstractItemView.ExtendedSelection);v.addWidget(tree,1);nodes={}
    for i,q in enumerate(ed.layers):
        path=wf.path(q);ns=wf.names(q);parents=[]
        for depth,g in enumerate(path):
            key=tuple(path[:depth+1])
            if key not in nodes:
                node=QTreeWidgetItem([ns[depth] if depth<len(ns) else 'Group','Group']);node.setData(0,Qt.UserRole,[]);node.setData(0,Qt.UserRole+1,list(key));nodes[key]=node
                if depth:nodes[tuple(path[:depth])].addChild(node)
                else:tree.addTopLevelItem(node)
            node=nodes[key];node.setData(0,Qt.UserRole,node.data(0,Qt.UserRole)+[i]);parents.append(node)
        item=QTreeWidgetItem([q['name'],q['kind']]);item.setData(0,Qt.UserRole,[i]);item.setData(0,Qt.UserRole+1,path)
        if parents:parents[-1].addChild(item)
        else:tree.addTopLevelItem(item)
    tree.expandAll();row=QHBoxLayout();v.addLayout(row);b=QPushButton('Rename group');row.addWidget(b);enter=QPushButton('Enter group / isolate editing');row.addWidget(enter)
    def rename():
        i=tree.currentItem()
        if not i or i.text(1)!='Group':return
        name,ok=QInputDialog.getText(d,'Rename group','Name',text=i.text(0))
        if ok and name:
            ed.checkpoint();p=i.data(0,Qt.UserRole+1)
            for j in i.data(0,Qt.UserRole):
                q=ed.layers[j];n=wf.names(q);n[len(p)-1]=name;wf.set_path(q,wf.path(q),n)
            i.setText(0,name);ed.update_labels()
    def apply_scope(entering=False):
        item=tree.currentItem()
        if entering and (not item or item.text(1)!='Group'):return
        indexes={j for i in tree.selectedItems() for j in i.data(0,Qt.UserRole)}
        if entering:ed.scope=item.data(0,Qt.UserRole+1);indexes={item.data(0,Qt.UserRole)[0]}
        elif item:
            p=item.data(0,Qt.UserRole+1) or [];ed.scope=p[:-1] if item.text(1)=='Group' else p
        ed.list.blockSignals(True);ed.list.clearSelection()
        for i in indexes:ed.list.item(i).setSelected(True)
        ed.list.blockSignals(False);ed.properties();d.accept()
    b.clicked.connect(rename);enter.clicked.connect(lambda:apply_scope(True));boxes=dialog_buttons(v,d,'Select');boxes.accepted.disconnect();boxes.accepted.connect(lambda:apply_scope(False));d.exec()

def style_library(ed):
    if not ed.selection():return
    d=QDialog(ed);d.resize(520,430);d.setWindowTitle('Reusable appearance styles');v=QVBoxLayout(d);title(v,'Appearance styles','Save the selected layer appearance and apply it to other layers without changing their content or bindings.')
    ls=QListWidget();v.addWidget(ls,1);data=prefs().get('styles',{})
    def load():
        ls.clear();ls.addItems(sorted(data))
        if ls.count():ls.setCurrentRow(0)
    row=QHBoxLayout();v.addLayout(row);save=QPushButton('Save selected style');delete=QPushButton('Delete style');row.addWidget(save);row.addWidget(delete)
    def save_():
        name,ok=QInputDialog.getText(d,'Save style','Name')
        if ok and name.strip():
            ed.copy_style()
            if ed.style_clip:data[name.strip()]=copy.deepcopy(ed.style_clip);remember('styles',data);load()
    def remove():
        if ls.currentItem():data.pop(ls.currentItem().text(),None);remember('styles',data);load()
    save.clicked.connect(save_);delete.clicked.connect(remove);load();dialog_buttons(v,d,'Apply style')
    if d.exec()==QDialog.Accepted and ls.currentItem():ed.checkpoint();[rr.update(q,**data[ls.currentItem().text()]) for q in ed.selection()];ed.properties()

def history_dialog(ed):
    d=QDialog(ed);d.resize(550,610);d.setWindowTitle('Design history');v=QVBoxLayout(d);title(v,'Design history','Jump to a previous or later edit; adding a new edit clears the redo branch.');ls=QListWidget();v.addWidget(ls,1)
    states=ed.undo+[ed.snapshot()]+list(reversed(ed.redo));current=len(ed.undo)
    for i,s in enumerate(states):ls.addItem(f'{i+1:02d}  ·  {s[2]}  ·  {len(s[0])} layers'+('  ← Current' if i==current else ''))
    ls.setCurrentRow(current);dialog_buttons(v,d,'Go to edit')
    if d.exec()==QDialog.Accepted:
        n=ls.currentRow()
        if n<0:return
        for _ in range(max(0,current-n)):ed.back()
        for _ in range(max(0,n-current)):ed.forward()
