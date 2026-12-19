import copy,json,uuid
from PySide6.QtCore import Qt,QItemSelectionModel,QRectF,Signal
from PySide6.QtGui import QPainter,QPen,QColor,QPixmap,QImage,QShortcut,QKeySequence
from PySide6.QtWidgets import *
from designer_render import *
from designer_geometry import bounds,snap_move,resize_items,distribute
from sensor_data import SYSTEM_UNITS,infer_unit,suggested_range
from clock_render import ZONES,CLOCK_FONTS
import music_widgets as mw
import atelier_dialogs as ad
import designer_effects as fx
import spectrum as sp
import tower_workflow as wf
import refine_runtime as rr
from polish_runtime import match_text,next_layer
from display_orientation import canvas_size,axis,layout_axis,switch,orientation,install_design,projected,variant
class Canvas(QLabel):
    def __init__(self,editor):
        super().__init__();self.ed=editor;self.setMinimumHeight(145);self.setAlignment(Qt.AlignCenter);self.drag=None;self.im=None;self.zoom=0;self.guides=(None,None);self.setFocusPolicy(Qt.StrongFocus)
    def set_zoom(self,zoom):
        W,H=canvas_size(self.ed.c);self.zoom=zoom;self.setMinimumSize(int(W*zoom) if zoom else 140,max(145,int(H*zoom)) if zoom else 145);self.update()
    def geometry_for_image(self):
        W,H=canvas_size(self.ed.c);s=self.zoom or min(self.width()/W,self.height()/H,4);return (self.width()-W*s)/2,(self.height()-H*s)/2,s
    def paintEvent(self,e):
        super().paintEvent(e)
        if self.im is None:return
        W,H=canvas_size(self.ed.c);p=QPainter(self);x,y,s=self.geometry_for_image();p.setRenderHint(QPainter.SmoothPixmapTransform,False)
        p.drawPixmap(QRectF(x,y,W*s,H*s),self.im,QRectF(0,0,W,H))
        if self.ed.grid.isChecked():
            p.setPen(QPen(QColor(160,180,210,65),1))
            for a in range(0,W+1,int(self.ed.grid_size.currentText())):p.drawLine(int(x+a*s),int(y),int(x+a*s),int(y+H*s))
            for b in range(0,H+1,int(self.ed.grid_size.currentText())):p.drawLine(int(x),int(y+b*s),int(x+W*s),int(y+b*s))
        p.setPen(QPen(QColor('#d7a252'),1,Qt.DashLine))
        for a in self.ed.guides().get('x',[]):p.drawLine(int(x+a*s),int(y),int(x+a*s),int(y+H*s))
        for b in self.ed.guides().get('y',[]):p.drawLine(int(x),int(y+b*s),int(x+W*s),int(y+b*s))
        ls=[l for l in self.ed.selection() if l['visible']];mov=[l for l in ls if rr.allowed_resize(l)]
        for l in ls:
            p.setPen(QPen(QColor('#ba976c' if l['locked'] or any(l.get(k) for k in rr.LOCKS) else '#669aff'),1));p.drawRect(QRectF(x+l['x']*s,y+l['y']*s,l['w']*s,l['h']*s))
        if mov:
            a,b,w,h=bounds(mov);p.setPen(QPen(QColor('#8cdcff'),2));p.drawRect(QRectF(x+a*s,y+b*s,w*s,h*s));p.fillRect(QRectF(x+(a+w)*s-5,y+(b+h)*s-5,10,10),QColor('#ffffff'))
        gx,gy=self.guides;p.setPen(QPen(QColor('#ff8bd8'),1,Qt.DashLine))
        if gx is not None:p.drawLine(int(x+gx*s),int(y),int(x+gx*s),int(y+H*s))
        if gy is not None:p.drawLine(int(x),int(y+gy*s),int(x+W*s),int(y+gy*s))
        if self.drag and self.drag[0]=='box':
            _,a,b,c,d=self.drag;p.setPen(QPen(QColor('#669aff'),1,Qt.DashLine));p.drawRect(QRectF(x+a*s,y+b*s,(c-a)*s,(d-b)*s).normalized())
    def point(self,e):
        x,y,s=self.geometry_for_image();return (e.position().x()-x)/s,(e.position().y()-y)/s
    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:return
        self.setFocus();px,py=self.point(e);ls=[l for l in self.ed.selection() if l['visible'] and rr.allowed_resize(l)]
        if ls:
            box=bounds(ls);a,b,w,h=box
            if abs(px-a-w)<6 and abs(py-b-h)<6:
                self.ed.checkpoint();self.drag=('resize',px,py,box,[(l,l['x'],l['y'],l['w'],l['h'],l['size']) for l in ls]);return
        for i in reversed(range(len(self.ed.layers))):
            l=self.ed.layers[i]
            if l['visible'] and not l['locked'] and wf.within(l,self.ed.scope) and l['x']<=px<=l['x']+l['w'] and l['y']<=py<=l['y']+l['h']:
                item=self.ed.list.item(i)
                if e.modifiers() & Qt.ControlModifier:
                    self.ed.toggle_group_selection(i);return
                if not any(l is q for q in self.ed.selection()):self.ed.list.clearSelection();item.setSelected(True)
                self.ed.list.setCurrentItem(item,QItemSelectionModel.NoUpdate)
                ls=[q for q in self.ed.selection() if rr.allowed_move(q) and q['visible']]
                if ls:self.ed.checkpoint();self.drag=('move',px,py,bounds(ls),[(q,q['x'],q['y']) for q in ls])
                return
        self.ed.list.clearSelection();self.drag=('box',px,py,px,py)
    def mouseMoveEvent(self,e):
        if not self.drag:return
        W,H=canvas_size(self.ed.c);px,py=self.point(e);kind,a,b,*rest=self.drag
        if kind=='resize':
            box,items=rest;resize_items(items,box,min(W,box[2]+px-a),min(H,box[3]+py-b),bool(e.modifiers() & Qt.ShiftModifier),canvas=(W,H))
        elif kind=='move':
            box,items=rest;dx,dy=round(px-a),round(py-b)
            if self.ed.snap.isChecked() and not e.modifiers() & Qt.AltModifier:
                others=[q for q in self.ed.layers if q['visible'] and not any(q is item[0] for item in items)];dx,dy,gx,gy=snap_move(box,dx,dy,others,canvas=(W,H),grid=int(self.ed.grid_size.currentText()) if self.ed.grid.isChecked() else 0,guides=self.ed.guides());self.guides=(gx,gy)
            dx=max(1-W-box[0],min(W-1-box[0],dx));dy=max(1-H-box[1],min(H-1-box[1],dy))
            for l,lx,ly in items:rr.update(l,x=lx+dx,y=ly+dy)
        else:self.drag=('box',a,b,px,py)
        self.update()
    def mouseReleaseEvent(self,e):
        if self.drag:
            if self.drag[0]=='box':
                _,a,b,c,d=self.drag
                for i,l in enumerate(self.ed.layers):
                    if l['visible'] and not l['locked'] and wf.within(l,self.ed.scope) and l['x']<max(a,c) and l['x']+l['w']>min(a,c) and l['y']<max(b,d) and l['y']+l['h']>min(b,d):self.ed.list.item(i).setSelected(True)
            self.drag=None;self.guides=(None,None);self.ed.properties();self.update()
    def mouseDoubleClickEvent(self,e):
        px,py=self.point(e)
        for i in reversed(range(len(self.ed.layers))):
            l=self.ed.layers[i]
            if l['kind']=='Text' and l['visible'] and rr.allowed_appearance(l) and l['x']<=px<=l['x']+l['w'] and l['y']<=py<=l['y']+l['h']:
                text,ok=QInputDialog.getText(self,'Edit text','Text',text=l['text'])
                if ok:self.ed.checkpoint();l['text']=text;self.ed.refresh(i)
                return
    def keyPressEvent(self,e):
        directions={Qt.Key_Left:(-1,0),Qt.Key_Right:(1,0),Qt.Key_Up:(0,-1),Qt.Key_Down:(0,1)}
        if e.key() in directions:
            a,b=directions[e.key()];step=10 if e.modifiers() & Qt.ShiftModifier else 1;self.ed.nudge(a*step,b*step);e.accept()
        else:super().keyPressEvent(e)
    def contextMenuEvent(self,e):self.ed.context_menu(e.globalPos())
class LayerList(QListWidget):
    def __init__(self,ed):
        super().__init__();self.ed=ed;self.setDragDropMode(QAbstractItemView.InternalMove);self.setDefaultDropAction(Qt.MoveAction);self.setDragEnabled(True);self.setAcceptDrops(True);self.setDropIndicatorShown(True)
    def dropEvent(self,event):
        ed=self.ed;old=list(ed.layers);before=ed.snapshot();selected={q['layer_uid'] for q in ed.selection()}
        super().dropEvent(event)
        ids=[self.item(i).data(Qt.UserRole) for i in range(self.count())];byid={q['layer_uid']:q for q in old}
        if len(ids)==len(old) and set(ids)==set(byid):
            if ids!=[q['layer_uid'] for q in old]:ed.undo.append(before);ed.undo=ed.undo[-100:];ed.redo.clear();ed.layers[:]=[byid[i] for i in ids]
        ed.refresh(0);ed.list.blockSignals(True);ed.list.clearSelection()
        for i,q in enumerate(ed.layers):ed.list.item(i).setSelected(q['layer_uid'] in selected)
        ed.list.blockSignals(False);ed.properties()

class Designer(QWidget):
    save_preset_requested=Signal()
    def __init__(self,c,monitor):
        super().__init__();self.c=c;self.monitor=monitor;self.layers=c.setdefault('layers',preset());self.layers[:]=[layer(**v) for v in self.layers];self.c.setdefault('layout_axis','Landscape');switch(self.c,orientation(self.c));self.undo=[];self.redo=[];self.scope=[];self.solo=set();outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0);outer.setSpacing(5);bar=QHBoxLayout();outer.addLayout(bar)
        def btn(text,fn,layout=bar):
            b=QPushButton(text);b.clicked.connect(fn);layout.addWidget(b);return b
        self.clipboard=[];self.style_clip=None;self.property_clip=None;self.components=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TowerLCD'/'components';self.components.mkdir(parents=True,exist_ok=True)
        self.kind=QComboBox();self.kind.addItems(KINDS);self.kind.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);self.kind.setMinimumContentsLength(14);self.kind.setMaximumWidth(240);bar.addWidget(self.kind);btn('Add widget',self.add);btn('Widget library',lambda:ad.insert_widget(self));btn('Undo',self.back);btn('Redo',self.forward);files=QPushButton('Layout files ▾');fm=QMenu(files);fm.addAction('Export layout',self.export);fm.addAction('Import layout',self.import_);files.setMenu(fm);bar.addWidget(files);bar.addStretch();self.save_preset_button=btn('Save as new preset',lambda:self.save_preset_requested.emit());self.save_preset_button.setObjectName('primary');self.save_preset_button.setToolTip('Save a separate reusable preset without applying it to the LCD (Ctrl+Shift+S).')
        tools=QHBoxLayout();outer.addLayout(tools);btn('Group',self.group,tools);btn('Ungroup',self.ungroup,tools);btn('Palette studio',lambda:ad.apply_palette(self),tools);btn('Transform…',self.numeric_transform,tools);more=QPushButton('Tools ▾');tm=QMenu(more);tm.addAction('Groups…',lambda:ad.group_browser(self));tm.addAction('History…',lambda:ad.history_dialog(self));tm.addAction('Guides…',self.edit_guides);more.setMenu(tm);tools.addWidget(more)
        align=QPushButton('Align / distribute ▾');menu=QMenu(align)
        for title,fn in [('Left',lambda:self.align_group('x')),('Right',lambda:self.align_edge('x','w')),('Top',lambda:self.align_group('y')),('Bottom',lambda:self.align_edge('y','h')),('Horizontal centers',lambda:self.align_center('x')),('Vertical centers',lambda:self.align_center('y')),('Equal horizontal gaps',lambda:self.distribute_('x')),('Equal vertical gaps',lambda:self.distribute_('y')),('Center selection on canvas',lambda:self.align_canvas('both')),('Center horizontally on canvas',lambda:self.align_canvas('x')),('Center vertically on canvas',lambda:self.align_canvas('y')),('Scale selection proportionally…',self.scale_selection),('Equal widths',lambda:self.equal_dimension('w')),('Equal heights',lambda:self.equal_dimension('h'))]:menu.addAction(title,fn)
        align.setMenu(menu);tools.addWidget(align)
        cm=QPushButton('Components ▾');m=QMenu(cm);m.addAction('Save selection as component',self.save_component);m.addAction('Insert component',self.insert_component);cm.setMenu(m);tools.addWidget(cm);cm.menu().addAction('Copy property values',self.copy_properties);cm.menu().addAction('Paste selected properties…',self.paste_properties);cm.menu().addAction('Save / apply appearance styles…',lambda:ad.style_library(self));cm.menu().addAction('Export portable package…',self.export_pack);cm.menu().addAction('Import portable package…',self.import_pack);tools.addStretch()
        view=QHBoxLayout();outer.addLayout(view);self.snap=QCheckBox('Snap');self.snap.setChecked(True);view.addWidget(self.snap);self.grid=QCheckBox('Grid');view.addWidget(self.grid);self.grid_size=QComboBox();self.grid_size.addItems(['4','8','12','16','24','32']);self.grid_size.setCurrentText('8');view.addWidget(self.grid_size);self.grid_size.currentTextChanged.connect(lambda _:self.canvas.update());view.addWidget(QLabel('Zoom'));self.zoom=QComboBox();self.zoom.addItems(['Fit','100%','200%','300%','400%']);view.addWidget(self.zoom);self.solo_button=btn('Solo preview',self.toggle_solo,view);btn('Exit group',self.exit_scope,view);view.addStretch();view.addWidget(QLabel('Alt: free drag · Shift: proportional resize'))
        # Layers, canvas and inspector are independent panes. Scrolling the inspector never moves the artwork.
        split=QSplitter(Qt.Horizontal);self.splitter=split;outer.addWidget(split,1);split.setChildrenCollapsible(False)
        left=QWidget();ll=QVBoxLayout(left);ll.setContentsMargins(0,0,0,0);ll.setSpacing(5)
        left.setMinimumWidth(155);ll.addWidget(QLabel('Layers · bottom to top'));lr=QHBoxLayout();ll.addLayout(lr);self.layer_search=QLineEdit();self.layer_search.setPlaceholderText('Find layer');self.layer_search.setAccessibleName('Find layer by name or widget type');self.layer_search.setClearButtonEnabled(True);lr.addWidget(self.layer_search,1);btn('Next',self.find_layer,lr).setToolTip('Select next matching layer without changing its order');self.layer_search.returnPressed.connect(self.find_layer);self.layer_search.textChanged.connect(lambda _:self.layer_search.setToolTip(''));self.list=LayerList(self);self.list.setAccessibleName('Layer stack');self.list.setSelectionMode(QAbstractItemView.ExtendedSelection);self.list.setContextMenuPolicy(Qt.CustomContextMenu);self.list.customContextMenuRequested.connect(lambda p:self.context_menu(self.list.mapToGlobal(p)));ll.addWidget(self.list,1)
        actions=QGridLayout();actions.setSpacing(4);ll.addLayout(actions)
        for i,(name,fn,tip) in enumerate([('Duplicate',self.duplicate,'Duplicate selected layers'),('Delete',self.delete,'Delete selected layers'),('Move up',lambda:self.move(-1),'Move up in layer list'),('Move down',lambda:self.move(1),'Move down in layer list'),('Show / hide',self.toggle_visible,'Toggle layer visibility'),('Lock / unlock',self.toggle_lock,'Toggle geometry lock')]):
            b=QPushButton(name);b.setToolTip(tip);b.clicked.connect(fn);actions.addWidget(b,i//2,i%2)
        lh=QLabel('H hidden · L geometry · P position · S size · A appearance');lh.setWordWrap(True);ll.addWidget(lh);split.addWidget(left)
        center=QWidget();cl=QVBoxLayout(center);cl.setContentsMargins(0,0,0,0);cl.setSpacing(5);center.setMinimumWidth(200)
        self.canvas=Canvas(self);cv=QScrollArea();cv.setWidgetResizable(True);cv.setWidget(self.canvas);cl.addWidget(cv,1);self.zoom.currentTextChanged.connect(lambda v:self.canvas.set_zoom(0 if v=='Fit' else int(v[:-1])/100));self.grid.toggled.connect(self.canvas.update)
        self.foot=QLabel();self.foot.setWordWrap(True);cl.addWidget(self.foot);split.addWidget(center)
        inspector=QWidget();il=QVBoxLayout(inspector);il.setContentsMargins(0,0,0,0);il.setSpacing(5);il.addWidget(QLabel('Properties'));self.property_search=QLineEdit();self.property_search.setPlaceholderText('Find a property…');self.property_search.setAccessibleName('Search selected layer properties');self.property_search.setClearButtonEnabled(True);il.addWidget(self.property_search);self.property_empty=QLabel('No matching properties');self.property_empty.setWordWrap(True);self.property_empty.hide();il.addWidget(self.property_empty);self._property_form=None;self.property_search.textChanged.connect(self.filter_properties);self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setMinimumWidth(250);il.addWidget(self.scroll,1);split.addWidget(inspector)
        split.setStretchFactor(0,0);split.setStretchFactor(1,1);split.setStretchFactor(2,0);split.setSizes([205,1050,320]);self.list.itemSelectionChanged.connect(self.properties)
        for key,fn in [('Ctrl+G',self.group),('Ctrl+Shift+G',self.ungroup),('Ctrl+Z',self.back),('Ctrl+Y',self.forward),('Ctrl+Shift+Z',self.forward),('Ctrl+A',self.list.selectAll),('Ctrl+C',self.copy_layers),('Ctrl+V',self.paste_layers),('Ctrl+D',self.duplicate),('Ctrl+Shift+C',self.copy_style),('Ctrl+Shift+V',self.paste_style),('Ctrl+E',lambda:ad.edit_effects(self)),('Ctrl+Shift+F',lambda:ad.choose_font(self)),('Delete',self.delete)]:
            for target in (self.canvas,self.list):
                shortcut=QShortcut(QKeySequence(key),target);shortcut.setContext(Qt.WidgetShortcut);shortcut.activated.connect(fn)
        self.refresh(0)
    def find_layer(self):
        index=next_layer(self.layers,self.layer_search.text(),self.list.currentRow())
        if index is None:
            self.layer_search.setToolTip('No matching layer' if self.layer_search.text().strip() else 'Enter a layer name or type')
            return
        self.list.setCurrentRow(index,QItemSelectionModel.ClearAndSelect);self.list.scrollToItem(self.list.item(index))
        self.layer_search.setToolTip('Selected '+self.layers[index]['name'])
    def filter_properties(self,*_):
        f=self._property_form
        if f is None:return
        query=self.property_search.text().strip();count=0
        for i in range(f.rowCount()):
            labels=[];heading=False
            for role in (QFormLayout.LabelRole,QFormLayout.FieldRole,QFormLayout.SpanningRole):
                item=f.itemAt(i,role);widget=item.widget() if item is not None else None
                if isinstance(widget,(QLabel,QPushButton)):labels.append(widget.text());heading=heading or widget.objectName()=='sectionTitle'
                elif widget is not None:labels.append(widget.accessibleName())
            visible=not query or (not heading and match_text(query,*labels))
            f.setRowVisible(i,visible);count+=int(visible and not heading)
        self.property_empty.setVisible(bool(query and not count))
    def toggle_group_selection(self,i):
        l=self.layers[i];ls=wf.selection(self.layers,[l],self.scope);items=[self.list.item(j) for j,q in enumerate(self.layers) if any(q is z for z in ls)];selected=any(item.isSelected() for item in items)
        self.list.blockSignals(True)
        for item in items:item.setSelected(not selected)
        self.list.blockSignals(False);self.properties()
    def label_for(self,l):return ('H ' if not l['visible'] else '')+('L ' if l['locked'] else '')+('P ' if l.get('lock_position') else '')+('S ' if l.get('lock_size') else '')+('A ' if l.get('lock_appearance') else '')+('  '*max(0,len(wf.path(l))-1)+'▸ ' if wf.path(l) else '')+l['name']
    def update_labels(self):
        for i,l in enumerate(self.layers):self.list.item(i).setText(self.label_for(l))
    def toggle_visible(self):
        ls=self.selection()
        if ls:self.checkpoint();v=not all(q['visible'] for q in ls);[q.update(visible=v) for q in ls];self.update_labels();self.properties()
    def toggle_lock(self):
        ls=self.selection()
        if ls:self.checkpoint();v=not all(q['locked'] for q in ls);[q.update(locked=v) for q in ls];self.update_labels();self.properties()
    def nudge(self,dx,dy):
        ls=[q for q in self.selection() if rr.allowed_move(q)]
        if ls:
            W,H=canvas_size(self.c);self.checkpoint();dx=max(1-W-min(q['x'] for q in ls),min(W-1-max(q['x'] for q in ls),dx));dy=max(1-H-min(q['y'] for q in ls),min(H-1-max(q['y'] for q in ls),dy));[q.update(x=q['x']+dx,y=q['y']+dy) for q in ls];self.properties();self.canvas.update()
    def align_center(self,axis):
        ls=[q for q in self.selection() if rr.allowed_move(q)];dim='w' if axis=='x' else 'h'
        if ls:
            self.checkpoint();b=bounds(ls);center=b[0]+b[2]/2 if axis=='x' else b[1]+b[3]/2
            for q in ls:q[axis]=round(center-q[dim]/2)
            self.properties()
    def distribute_(self,axis):
        ls=[q for q in self.selection() if rr.allowed_move(q)]
        if len(ls)>=3:self.checkpoint();distribute(ls,axis);self.properties()
    def align_canvas(self,axis):
        ls=[q for q in self.selection() if rr.allowed_move(q)]
        if not ls:return
        W,H=canvas_size(self.c);x,y,w,h=bounds(ls);self.checkpoint()
        for q in ls:
            if axis in ('x','both'):q['x']+=round((W-w)/2-x)
            if axis in ('y','both'):q['y']+=round((H-h)/2-y)
        self.properties()
    def scale_selection(self):
        ls=[q for q in self.selection() if rr.allowed_resize(q)]
        if not ls:return
        pct,ok=QInputDialog.getInt(self,'Scale selection','Scale %',100,10,400,5)
        if ok:
            self.checkpoint();b=bounds(ls);W,H=canvas_size(self.c);resize_items([(q,q['x'],q['y'],q['w'],q['h'],q['size']) for q in ls],b,min(W,b[2]*pct/100),min(H,b[3]*pct/100),True,canvas=(W,H));self.properties()
    def equal_dimension(self,dim):
        ls=[q for q in self.selection() if rr.allowed_resize(q)]
        if len(ls)>1:self.checkpoint();[q.update({dim:ls[0][dim]}) for q in ls];self.properties()
    def copy_layers(self):self.clipboard=copy.deepcopy(self.selection())
    def insert_layers(self,ls):
        if not ls:return
        self.checkpoint();new=copy.deepcopy(ls);wf.clone_groups(new);start=len(self.layers)
        W,H=canvas_size(self.c)
        for q in new:q.update(x=min(W-1,q['x']+4),y=min(H-1,q['y']+4),w=min(W,q['w']),h=min(H,q['h']),name=q['name']+' copy')
        self.layers.extend(new);self.refresh(start);self.list.blockSignals(True)
        for i in range(start,len(self.layers)):self.list.item(i).setSelected(True)
        self.list.blockSignals(False);self.properties()
    def paste_layers(self):self.insert_layers(self.clipboard)
    def copy_style(self):
        l=self.selected()
        if l:self.style_clip={k:copy.deepcopy(l[k]) for k in ('color','track','fill','border','border_width','opacity','font','size','spacing','outline','shadow','glow','gradient','end_color','radius','thickness','music_palette','music_lines','music_min_size','music_case','music_vertical')+tuple(k for k in fx.DEFAULTS if k not in ('image_path','image_fit','group_name','group_path','group_names','layer_uid','mask_image'))}
    def paste_style(self):
        ls=self.selection()
        if ls and self.style_clip:self.checkpoint();[rr.update(q,**self.style_clip) for q in ls];self.properties()
    def copy_properties(self):
        l=self.selected()
        if l:self.property_clip=copy.deepcopy(l)
    def paste_properties(self):
        if not self.property_clip or not self.selection():return
        d=QDialog(self);d.setWindowTitle('Paste selected properties');v=QVBoxLayout(d)
        options=[]
        for caption,keys,checked in [('Position',('x','y'),False),('Dimensions and rotation',('w','h','rotation','rotation_pivot'),False),('Appearance / typography',('color','track','fill','border','border_width','opacity','font','size','spacing','outline','shadow','glow','gradient','end_color','radius','thickness','gradient_mode','gradient_stops','blend_mode','music_palette','artwork_role'),True),('Sensor / music binding',('sensor','sensor2','prefix','suffix','decimals','minimum','maximum','statistic','music_field'),False),('Text content',('text','clock_format'),False)]:
            q=QCheckBox(caption);q.setChecked(checked);v.addWidget(q);options.append((q,keys))
        v.addWidget(QLabel('Locked properties will be skipped. The layer type and identity are preserved.'))
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(buttons);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject)
        if d.exec()!=QDialog.Accepted:return
        updates={k:self.property_clip[k] for box,keys in options if box.isChecked() for k in keys if k in self.property_clip}
        if updates:self.checkpoint();[rr.update(q,**updates) for q in self.selection()];self.properties()
    def save_component(self):
        ls=self.selection()
        if not ls:return
        p,_=QFileDialog.getSaveFileName(self,'Save component',str(self.components/'Component.json'),'JSON (*.json)')
        if p:Path(p).write_text(json.dumps(dict(layout_axis=layout_axis(self.c),layout_resolution=list(canvas_size(self.c)),layers=ls),indent=2),encoding='utf-8')
    def insert_component(self):
        p,_=QFileDialog.getOpenFileName(self,'Insert component',str(self.components),'JSON (*.json)')
        if p:
            try:
                data=json.loads(Path(p).read_text(encoding='utf-8'));data={'layers':data} if isinstance(data,list) else data;data=projected({**data,'lcd_orientation':orientation(self.c),'display_size':self.c.get('display_size',(480,128)),'layout_policy':self.c.get('layout_policy','Responsive')});ls=[layer(**v) for v in data['layers']];compose(Image.new('RGB',canvas_size(self.c)),dict(mode='Dashboard',layers=ls,lcd_orientation=orientation(self.c),display_size=self.c.get('display_size',(480,128))),[37,6,47,1]);self.insert_layers(ls)
            except Exception as e:QMessageBox.warning(self,'Invalid component',str(e))
    def context_menu(self,pos):
        m=QMenu(self)
        for t,fn in [('Copy layers',self.copy_layers),('Paste layers',self.paste_layers),('Duplicate',self.duplicate),('Copy appearance',self.copy_style),('Paste appearance',self.paste_style),('Copy property values',self.copy_properties),('Paste selected properties…',self.paste_properties),('Show / hide',self.toggle_visible),('Lock / unlock',self.toggle_lock),('Group',self.group),('Ungroup',self.ungroup),('Layer effects',lambda:ad.edit_effects(self)),('Font manager',lambda:ad.choose_font(self)),('Delete',self.delete)]:m.addAction(t,fn)
        m.exec(pos)
    def selection(self):
        ls=[self.layers[self.list.row(i)] for i in self.list.selectedItems() if 0<=self.list.row(i)<len(self.layers) and wf.within(self.layers[self.list.row(i)],self.scope)];return wf.selection(self.layers,ls,self.scope)
    def group(self):
        ls=self.selection()
        if len(ls)>1:
            self.checkpoint();wf.nest(ls,self.scope);self.refresh(self.list.currentRow())
    def ungroup(self):
        ls=self.selection()
        if ls:
            self.checkpoint();wf.unnest(ls,self.scope);self.refresh(self.list.currentRow())
    def exit_scope(self):
        self.scope=self.scope[:-1];self.solo.clear();self.solo_button.setText('Solo preview');self.properties()
    def toggle_solo(self):
        if self.solo:self.solo.clear();self.solo_button.setText('Solo preview')
        else:self.solo={q['layer_uid'] for q in self.selection()};self.solo_button.setText('Exit solo')
        self.canvas.update()
    def preview_config(self):
        if not self.solo:return self.c
        return {**self.c,'layers':[{**q,'visible':q['visible'] and q['layer_uid'] in self.solo} for q in self.layers]}
    def guides(self):
        return self.c.get('designer_guides',{}).get(layout_axis(self.c),{'x':[],'y':[]})
    def edit_guides(self):
        d=QDialog(self);d.setWindowTitle('Alignment guides');v=QVBoxLayout(d);f=QFormLayout();v.addLayout(f);x=QLineEdit(', '.join(map(str,self.guides().get('x',[]))));y=QLineEdit(', '.join(map(str,self.guides().get('y',[]))));f.addRow('Vertical guide X (pixels)',x);f.addRow('Horizontal guide Y (pixels)',y);v.addWidget(QLabel('Comma-separated native LCD coordinates. Guides are editor-only.'));b=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(b);b.accepted.connect(d.accept);b.rejected.connect(d.reject)
        if d.exec()!=QDialog.Accepted:return
        try:
            W,H=canvas_size(self.c);data={k:sorted(set(max(0,min(n,int(v.strip()))) for v in q.text().split(',') if v.strip())) for k,n,q in [('x',W,x),('y',H,y)]};self.c.setdefault('designer_guides',{})[layout_axis(self.c)]=data;self.canvas.update()
        except ValueError:QMessageBox.warning(self,'Guides','Use integer coordinates separated by commas.')
    def numeric_transform(self):
        ls=[q for q in self.selection() if rr.allowed_resize(q) or rr.allowed_move(q)]
        if not ls:return
        d=QDialog(self);d.setWindowTitle('Numeric group transform');v=QVBoxLayout(d);f=QFormLayout();v.addLayout(f);x,y,w,h=bounds(ls);W,H=canvas_size(self.c);qs=[]
        for n,val,lo,hi in [('X',x,-W,W),('Y',y,-H,H),('Width',w,1,W),('Height',h,1,H),('Rotate by °',0,-180,180)]:
            q=QSpinBox();q.setRange(lo,hi);q.setValue(val);f.addRow(n,q);qs.append(q)
        scale=QCheckBox('Scale text with selection');scale.setChecked(True);v.addWidget(scale);b=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);b.accepted.connect(d.accept);b.rejected.connect(d.reject);v.addWidget(b)
        if d.exec()==QDialog.Accepted:self.checkpoint();wf.transform(ls,*[q.value() for q in qs],scale_text=scale.isChecked());self.properties()
    def export_pack(self):
        p,_=QFileDialog.getSaveFileName(self,'Export portable layout','','TowerLCD package (*.towerpack)')
        if not p:return
        if not p.lower().endswith('.towerpack'):p+='.towerpack'
        from profile_rules import capture
        from ui_utils import portable_export_options
        fonts=portable_export_options(self)
        if fonts is None:return
        try:
            missing=wf.export_pack(p,capture(self.c),include_fonts=fonts);QMessageBox.information(self,'Package saved','Exported design and local assets.'+('\nExport notes:\n'+'\n'.join(missing) if missing else ''))
        except Exception as e:QMessageBox.warning(self,'Export failed',str(e))
    def import_pack(self):
        p,_=QFileDialog.getOpenFileName(self,'Import portable layout','','TowerLCD package (*.towerpack)')
        if not p:return
        try:
            d=wf.import_pack(p,ad.ROOT);self.checkpoint();install_design(self.c,d);self.refresh(0)
            if hasattr(self,'mode_changed'):self.mode_changed(self.c['mode'])
        except Exception as e:QMessageBox.warning(self,'Import failed',str(e))
    def match_palette(self):
        try:
            if getattr(self,'music_editor',False):
                self.checkpoint()
                for l in self.selection() or self.layers:
                    if not rr.allowed_appearance(l) or l['kind']=='Album artwork':continue
                    l['music_palette']='Light ink' if l['kind'] in ('Music text','Text','Value') else 'Dark surface' if l['kind'] in ('Shape','Glass','Polygon') else 'Accent'
                self.c['music_accent']='Artwork';self.properties();return
            with Image.open(self.c['media']) as im:
                im.thumbnail((160,160));q=im.convert('RGB').quantize(colors=8);pal=q.getpalette();colors=[tuple(pal[i*3:i*3+3]) for _,i in sorted(q.getcolors(),reverse=True)]
            colors.sort(key=lambda c:sum(c)); dark=colors[0];light=colors[-1];accent=max(colors,key=lambda c:max(c)-min(c)); hx=lambda c:'#%02x%02x%02x'%c
            if sum(light)-sum(dark)<240:light=(245,245,245)
            self.checkpoint();ls=self.selection() or self.layers
            for l in ls:
                if not rr.allowed_appearance(l) or l['kind']=='Media window':continue
                l['color']=hx(light if l['kind'] in ('Text','Value','Clock text','Clock dial','Calendar') else accent);l['track']=hx(tuple(round(x*.7+y*.3) for x,y in zip(dark,light)));l['fill']=hx(dark);l['border']=hx(accent)
            self.properties()
        except Exception as e:QMessageBox.warning(self,'Palette unavailable',str(e))
    def selected(self):
        ls=self.selection();return ls[0] if ls else None
    def align_group(self,k):
        ls=[l for l in self.selection() if rr.allowed_move(l)]
        if ls:self.checkpoint();v=min(l[k] for l in ls);[l.update({k:v}) for l in ls];self.properties()
    def align_edge(self,k,dim):
        ls=[l for l in self.selection() if rr.allowed_move(l)]
        if ls:
            self.checkpoint();edge=max(l[k]+l[dim] for l in ls)
            for l in ls:l[k]=edge-l[dim]
            self.properties()
    def snapshot(self):
        from media_pipeline import settings
        return (copy.deepcopy(self.layers),self.c.get('background','#101010'),self.c.get('mode','Dashboard'),settings(self.c),self.c.get('media',''),layout_axis(self.c),copy.deepcopy(self.c.get('axis_variants',{})),self.c.get('music_background_role','Fixed'),self.c.get('music_accent','Artwork'),{k:copy.deepcopy(self.c[k]) for k in ('preset_name','preset_key','fps','quality','performance_mode','designer_guides','lcd_orientation','layout_resolution') if k in self.c})
    def checkpoint(self):self.undo.append(self.snapshot());self.undo=self.undo[-100:];self.redo.clear()
    def restore(self,src,dst):
        if src:
            dst.append(self.snapshot());current_axis=layout_axis(self.c);other_variants=copy.deepcopy(self.c.get('axis_variants',{}));physical_orientation=orientation(self.c);ls,bg,mode,media_options,path,layout,variants,music_bg,music_accent,extra=src.pop();self.layers[:]=ls;self.c.update(media_options);self.c.update(background=bg,mode=mode,media=path,layout_axis=layout,axis_variants=variants,music_background_role=music_bg,music_accent=music_accent);self.c.update(extra);self.c['lcd_orientation']=physical_orientation
            if current_axis==layout:
                for other,value in other_variants.items():
                    if other!=current_axis:self.c.setdefault('axis_variants',{})[other]=value
            for k in ('preset_name','preset_key'):
                if k not in extra:self.c.pop(k,None)
            self.refresh(0)
            if hasattr(self,'mode_changed'):self.mode_changed(mode)
    def back(self):self.restore(self.undo,self.redo)
    def forward(self):self.restore(self.redo,self.undo)
    def change_orientation(self,o):
        changed=switch(self.c,o)
        if changed:
            self.undo.clear();self.redo.clear();self.scope=[];self.solo.clear();self.solo_button.setText('Solo preview');self.canvas.im=None;self.canvas.set_zoom(self.canvas.zoom);self.refresh(0)
        return changed
    def refresh(self,i):
        W,H=canvas_size(self.c);self.foot.setText(f'{W} × {H} · drag layers or resize using the corner handle')
        if self.scope and not any(wf.within(q,self.scope) for q in self.layers):self.scope=[]
        seen=set()
        for q in self.layers:
            for key,value in layer().items():q.setdefault(key,value)
            if not q.get('layer_uid') or q['layer_uid'] in seen:q['layer_uid']=uuid.uuid4().hex
            seen.add(q['layer_uid'])
        self.solo.intersection_update(seen)
        if not self.solo:self.solo_button.setText('Solo preview')
        self.list.blockSignals(True);self.list.clear();self.list.addItems([self.label_for(l) for l in self.layers]);[self.list.item(i).setData(Qt.UserRole,q['layer_uid']) for i,q in enumerate(self.layers)];self.list.setCurrentRow(min(i,len(self.layers)-1));self.list.blockSignals(False);self.properties()
    def add(self):
        self.checkpoint();W,H=canvas_size(self.c);q=layer(self.kind.currentText());
        if q['kind']=='Album artwork':q.update(w=100,h=100,blur=0,radius=0,zoom=100,music_empty='Placeholder')
        elif q['kind']=='Music text':q.update(w=180,h=44,size=27,music_lines=2)
        elif q['kind']=='Music progress':q.update(w=160,h=5,radius=2)
        q.update(x=min(W-1,q['x']),y=min(H-1,q['y']),w=min(q['w'],W),h=min(q['h'],H));self.layers.append(q);self.refresh(len(self.layers)-1)
    def duplicate(self):
        self.insert_layers(self.selection())
    def delete(self):
        if self.selection():
            self.checkpoint();ls=self.selection();ids=sorted([i for i,l in enumerate(self.layers) if any(l is q for q in ls)],reverse=True)
            for i in ids:self.layers.pop(i)
            self.refresh(min(ids))
    def move(self,n):
        selected=self.selection();ids={id(q) for q in selected}
        if not ids:return
        old=list(self.layers);new=list(old);indices=range(1,len(new)) if n<0 else range(len(new)-2,-1,-1)
        for i in indices:
            j=i+n
            if id(new[i]) in ids and id(new[j]) not in ids:new[i],new[j]=new[j],new[i]
        if all(a is b for a,b in zip(old,new)):return
        self.checkpoint();self.layers[:]=new;self.refresh(next(i for i,q in enumerate(new) if id(q) in ids));self.list.blockSignals(True)
        for i,q in enumerate(new):self.list.item(i).setSelected(id(q) in ids)
        self.list.blockSignals(False);self.properties()
    def export(self):
        p,_=QFileDialog.getSaveFileName(self,'Export layout','','JSON (*.json)')
        if p:Path(p).write_text(json.dumps(dict(layers=self.layers,layout_axis=layout_axis(self.c),layout_resolution=list(canvas_size(self.c)),axis_variants=self.c.get('axis_variants',{}),background=self.c.get('background','#101010'),music_background_role=self.c.get('music_background_role','Fixed'),music_accent=self.c.get('music_accent','Artwork')),indent=2))
    def import_(self):
        p,_=QFileDialog.getOpenFileName(self,'Import layout','','JSON (*.json)')
        if p:
            if QMessageBox.question(self,'Import local layout','JSON layouts may reference files on your PC or network. Only open JSON layouts you trust. For shared layouts, use a portable .towerpack package. Continue?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            try:
                data=json.loads(Path(p).read_text());data={'layers':data} if isinstance(data,list) else data;data['layers']=[layer(**v) for v in data['layers']];effective=projected({**data,'lcd_orientation':orientation(self.c),'display_size':self.c.get('display_size',(480,128)),'layout_policy':self.c.get('layout_policy','Responsive')});compose(Image.new('RGB',canvas_size(self.c)),{**effective,'mode':'Dashboard'},[37,6,47,1]);self.checkpoint();install_design(self.c,data);self.refresh(0)
            except Exception as e:QMessageBox.warning(self,'Invalid layout',str(e))
    def properties(self):
        old=self.scroll.takeWidget();p=QWidget();f=QFormLayout(p);f.setContentsMargins(8,5,8,5);f.setVerticalSpacing(5);f.setHorizontalSpacing(7);f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows);f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow);self.scroll.setWidget(p);self._property_form=f
        if old:old.deleteLater()
        W,H=canvas_size(self.c);l=self.selected()
        if not l:
            hint=QLabel('Select a layer to edit its properties.');hint.setWordWrap(True);f.addRow(hint);self.filter_properties();return
        for q in self.selection():
            for key,value in layer().items():q.setdefault(key,value)
        selected=self.selection()
        if self.scope:f.addRow(QLabel('Editing inside group · Exit group to return'))
        if self.solo:f.addRow(QLabel('Solo preview only · LCD layout unchanged'))
        if len(selected)>1:f.addRow(QLabel(str(len(selected))+' layers selected · drag together; shared properties below'))
        def change(k,v):
            if any(rr.permitted(q,k) and q.get(k)!=v for q in selected):
                self.checkpoint()
                delta=v-l[k] if k in ('x','y') else 0
                for q in selected:
                    if not rr.permitted(q,k):continue
                    if k in ('x','y'):
                        q[k]=max(1-W if k=='x' else 1-H,min(W-1 if k=='x' else H-1,q[k]+delta if q is not l else v))
                    elif k!='name' or q is l:q[k]=v
            if k in ('name','visible','locked',*rr.LOCKS):self.update_labels()
            if k in ('locked',*rr.LOCKS):self.properties()
            self.canvas.update()
        def field(k,label,options=None,limits=None):
            v=l[k]
            if options is not None:q=QComboBox();q.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);q.setMinimumContentsLength(10);q.addItems(list(dict.fromkeys([str(v)]+options)));q.setCurrentText(str(v));q.setToolTip(str(v));q.currentTextChanged.connect(lambda v:(change(k,v),q.setToolTip(v),self.properties() if k=='music_palette' else None))
            elif isinstance(v,bool):q=QCheckBox();q.setChecked(v);q.toggled.connect(lambda v:change(k,v))
            elif limits:q=QSpinBox();q.setRange(*limits);q.setValue(v);q.valueChanged.connect(lambda v:change(k,v))
            elif isinstance(v,str) and v.startswith('#'):
                q=QPushButton(v);q.setStyleSheet('border-left: 14px solid '+v)
                def pick():
                    from refine_ui import choose_color
                    color=choose_color(self,QColor(l[k]))
                    if color.isValid():change(k,color.name());q.setText(color.name());q.setStyleSheet('border-left: 14px solid '+color.name())
                q.clicked.connect(pick)
            else:q=QLineEdit(str(v));q.editingFinished.connect(lambda:change(k,q.text()))
            q.setEnabled(any(rr.permitted(x,k) for x in selected));q.setAccessibleName(label)
            if len(selected)>1 and any(x.get(k)!=v for x in selected):q.setToolTip('Selection contains different values. Editing applies to eligible selected layers.')
            f.addRow(label,q)
        def section(name):
            h=QLabel(name);h.setObjectName('sectionTitle');f.addRow(h)
        section('Layer and locks')
        for k,label in [('name','Layer name'),('visible','Visible'),('locked','Lock all geometry'),('lock_position','Lock position'),('lock_size','Lock dimensions'),('lock_appearance','Lock appearance / content')]:field(k,label)
        section('Position and size')
        for k,label,limits in [('x','X',(1-W,W-1)),('y','Y',(1-H,H-1)),('w','Width',(1,W)),('h','Height',(1,H)),('opacity','Opacity %',(0,100)),('rotation','Rotation',(-180,180))]:field(k,label,limits=limits)
        section('Appearance')
        k=l['kind']
        b=QPushButton('Effects · gradient / mask / blend');b.clicked.connect(lambda:ad.edit_effects(self));b.setEnabled(any(rr.allowed_appearance(q) for q in selected));f.addRow(b)
        if k in ('Text','Value','Music text','Clock text','Calendar','Clock dial'):
            b=QPushButton('Font manager');b.clicked.connect(lambda:ad.choose_font(self));b.setEnabled(any(rr.allowed_appearance(q) for q in selected));f.addRow(b)
        field('color','Primary color')
        field('music_palette','Album color role',list(mw.ROLES))
        field('artwork_role','Media artwork color role',list(fx.ARTWORK_ROLES))
        if l['music_palette']!='Fixed':
            tip=QLabel('Choose Fixed to use your manually selected color.');tip.setWordWrap(True);f.addRow(tip)
        section(k+' properties')
        if k in sp.KINDS:
            field('audio_gain','Sensitivity %',limits=(10,400));field('audio_smoothing','Smoothing %',limits=(0,100));field('audio_low','Low frequency Hz',limits=(20,19999));field('audio_high','High frequency Hz',limits=(21,20000));field('audio_bands','Bands',limits=(4,96));field('audio_style','Style',['Solid','Segments','Gradient']);field('track','Track color');field('end_color','Peak / gradient color');field('thickness','Thickness',limits=(1,12));field('audio_idle','When silent',['Track','Hide']);field('audio_peak_hold','Peak hold');field('audio_channel','Meter channels',['Stereo','Left','Right'])
        elif k=='Album artwork':
            field('music_fit','Artwork fit',['Contain','Fill','Stretch']);field('zoom','Zoom %',limits=(25,400));field('music_art_x','Artwork offset X',limits=(-W,W));field('music_art_y','Artwork offset Y',limits=(-H,H));field('music_flip_x','Mirror horizontally');field('music_flip_y','Mirror vertically')
            field('mask','Mask',['Rectangle','Circle','Hexagon']);field('radius','Corner radius',limits=(0,64));field('feather','Feather',limits=(0,20));field('blur','Artwork blur',limits=(0,30));field('music_dim','Dim artwork %',limits=(0,100));field('border','Frame color');field('border_width','Frame width',limits=(0,12));field('music_empty','When idle',['Hide','Placeholder'])
        elif k=='Music text':
            field('music_field','Metadata',list(mw.FIELDS));field('music_case','Case',['Original','Uppercase','Lowercase']);field('prefix','Prefix');field('suffix','Suffix');
            field('font','Font file',sorted(set([p.name for p in (Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts').glob('*.ttf')]+['segoeui.ttf','segoeuib.ttf','segoeuil.ttf','consola.ttf','consolab.ttf','georgia.ttf','georgiai.ttf','bahnschrift.ttf','arialbd.ttf','palab.ttf','arialbi.ttf'])))
            b=QPushButton('Import font');f.addRow(b)
            def music_font():
                path,_=QFileDialog.getOpenFileName(self,'Font','','Fonts (*.ttf *.otf *.ttc)')
                if path:change('font',path);self.properties()
            b.clicked.connect(music_font)
            field('size','Maximum font size',limits=(6,max(128,min(1024,H))));field('music_min_size','Minimum font size',limits=(6,max(128,min(1024,H))));field('music_lines','Maximum lines',limits=(1,8));field('align','Horizontal alignment',['Left','Center','Right']);field('music_vertical','Vertical alignment',['Top','Center','Bottom']);field('spacing','Letter spacing',limits=(-4,20));field('outline','Outline width',limits=(0,8));field('border','Outline color');field('shadow','Shadow offset',limits=(0,12));field('gradient','Gradient text');field('end_color','Gradient end');field('music_empty','When idle',['Hide','Placeholder'])
        elif k=='Music progress':
            field('music_progress_style','Progress style',['Bar','Segments','Ring']);field('track','Track color');field('radius','Corner radius',limits=(0,64));field('segments','Segments',limits=(1,100));field('thickness','Ring thickness',limits=(1,32))
        elif k in CLOCK_KINDS:
            field('clock_zone','Time zone',ZONES)
            if k=='Clock text':
                field('clock_format','Time / date format')
                examples=QComboBox();examples.addItems(['Choose a format…','%H:%M','%I:%M %p','%H:%M:%S','%A, %d %B','%Y-%m-%d','{hour_word}','{minute_word}','{week}','{day_of_year}','%Z']);f.addRow('Format examples',examples)
                examples.currentIndexChanged.connect(lambda i:(change('clock_format',examples.currentText()),self.properties()) if i else None)
                tip=QLabel('%H 24h · %I 12h · %M minutes · %S seconds · %p AM/PM · %A weekday · %B month.');tip.setWordWrap(True);f.addRow(tip)
                field('clock_caps','Uppercase')
                field('font','Font / display style',sorted([p.name for p in (Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts').glob('*.ttf')]+['segoeui.ttf','segoeuib.ttf','consola.ttf','bahnschrift.ttf','georgia.ttf']+CLOCK_FONTS))
                b=QPushButton('Import font');f.addRow(b)
                def clock_fontpick():
                    p,_=QFileDialog.getOpenFileName(self,'Font','','Fonts (*.ttf *.otf)')
                    if p:change('font',p);self.properties()
                b.clicked.connect(clock_fontpick)
                field('size','Font size',limits=(5,140));field('align','Alignment',['Left','Center','Right']);field('prefix','Prefix');field('suffix','Suffix');field('spacing','Letter spacing',limits=(-4,20))
                field('clock_ghost','Show inactive segments');field('track','Inactive segments / edge');field('fill','Digit housing');field('glow','Glow radius',limits=(0,12));field('shadow','Shadow offset',limits=(0,12));field('outline','Outline width',limits=(0,8));field('border','Outline color');field('gradient','Gradient text');field('end_color','Gradient end color')
            elif k=='Clock dial':
                field('clock_face','Dial style',['Index','Arabic','Roman','Minimal','Orbit']);field('clock_seconds','Show seconds');field('end_color','Minute hand / arc');field('hot','Seconds hand / arc');field('track','Dial ticks / track');field('thickness','Hand / arc width',limits=(1,12));field('font','Dial font',['segoeui.ttf','georgia.ttf','bahnschrift.ttf','consola.ttf'])
            elif k=='Time progress':
                field('clock_period','Period',['Minute','Hour','Day','Week','Year']);field('clock_progress','Display',['Bar','Ticks','Dots','Ring','Vertical']);field('track','Track color');field('thickness','Arc width',limits=(1,20));field('segments','Tick / dot count',limits=(1,100));field('radius','Corner radius',limits=(0,64))
            elif k=='Binary clock':
                field('clock_binary','Encoding',['BCD','6 bit']);field('clock_seconds','Show seconds');field('track','Inactive bit');field('end_color','Label color')
            elif k=='Calendar':
                field('clock_week_start','Week starts',['Monday','Sunday']);field('end_color','Today highlight');field('fill','Today text color');field('font','Calendar font',['segoeui.ttf','georgia.ttf','bahnschrift.ttf','consola.ttf']);field('size','Font size',limits=(5,32))
        elif k=='Image':
            field('image_path','Image file');field('image_fit','Fit',['Contain','Fill','Stretch']);b=QPushButton('Import image');f.addRow(b)
            def choose_image():
                p,_=QFileDialog.getOpenFileName(self,'Import image','','Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)')
                if p:
                    try:change('image_path',ad.managed(p,'images'));self.properties()
                    except OSError as e:QMessageBox.warning(self,'Import failed',str(e))
            b.clicked.connect(choose_image)
        elif k=='Media window':
            field('zoom','Zoom %',limits=(100,400));field('mask','Mask',['Rectangle','Circle','Hexagon']);field('radius','Corner radius',limits=(0,64));field('feather','Feather',limits=(0,20))
        elif k=='Ornament':field('thickness','Line thickness',limits=(1,10))
        elif k in ('Polygon','Rule'):
            field('points','Points (0–100; x,y pairs)');field('thickness','Line thickness',limits=(1,15))
            if k=='Polygon':field('fill','Fill');field('border_width','Border enabled',limits=(0,1))
        elif k in ('Glass','Shape'):
            field('fill','Tint / fill');field('border','Border color');field('border_width','Border width',limits=(0,15));field('radius','Corner radius',limits=(0,64))
            if k=='Glass':field('blur','Backdrop blur',limits=(0,30));field('tint','Tint opacity %',limits=(0,100))
        else:
            if k!='Text':
                field('sensor','Sensor',SENSORS+list(SYSTEM_UNITS)+sorted(self.monitor.readings));browse=QPushButton('Browse live sensors / ranges');f.addRow(browse);browse.clicked.connect(lambda:self.pick_sensor(l,change));field('reactive','Reactive colors');field('cool','Cool color');field('warm','Warm color');field('hot','Hot color');field('warm_at','Warm threshold',limits=(-100,10000));field('hot_at','Hot threshold',limits=(-100,10000))
            if k in ('Text','Value'):
                if k=='Text':field('text','Text')
                else:field('prefix','Prefix');field('suffix','Suffix (Auto or custom)');field('decimals','Decimals',limits=(0,3));field('statistic','Statistic',['Current','Minimum','Maximum','Average']);field('history','History samples',limits=(2,600))
                field('font','Font file',sorted([p.name for p in (Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts').glob('*.ttf')]+['segoeui.ttf','segoeuib.ttf','consola.ttf','LCD Seven Segment','LCD Dot Matrix']));b=QPushButton('Import font');f.addRow(b)
                def fontpick():
                    p,_=QFileDialog.getOpenFileName(self,'Font','','Fonts (*.ttf *.otf)')
                    if p:change('font',p);self.properties()
                b.clicked.connect(fontpick);field('size','Font size',limits=(5,max(128,min(1024,H))));field('align','Alignment',['Left','Center','Right']);field('spacing','Letter spacing',limits=(-4,20));field('outline','Outline width',limits=(0,8));field('border','Outline color');field('shadow','Shadow offset',limits=(0,12));field('glow','Glow radius',limits=(0,12));field('gradient','Gradient text');field('end_color','Gradient end color')
            else:
                
                if k=='Twin arc':field('sensor2','Inner sensor',SENSORS+list(SYSTEM_UNITS)+sorted(self.monitor.readings));field('end_color','Inner arc color')
                if k=='Image states':
                    field('images','Image paths (separated by |)');b=QPushButton('Select image states');f.addRow(b)
                    def choose_states():
                        paths,_=QFileDialog.getOpenFileNames(self,'Select image states in low-to-high order','','Images (*.png *.jpg *.webp *.bmp)')
                        if paths:change('images','|'.join(paths));self.properties()
                    b.clicked.connect(choose_states)
                if k=='Peak meter':field('border','Peak marker color')
                field('track','Track / grid color');field('minimum','Minimum',limits=(-100000,1000000));field('maximum','Maximum',limits=(-100000,1000000));field('thickness','Thickness',limits=(1,40));field('radius','Corner radius',limits=(0,64));field('segments','Segments',limits=(1,100));field('history','History seconds',limits=(2,600));field('start_angle','Start angle',limits=(-360,360));field('sweep','Sweep angle',limits=(1,360))
        self.filter_properties()
    def pick_sensor(self,l,change):
        dialog=QDialog(self);dialog.setWindowTitle('Select live sensor');dialog.resize(850,600);layout=QVBoxLayout(dialog);search=QLineEdit();search.setPlaceholderText('Search by device, sensor, unit or path');layout.addWidget(search);table=QTableWidget(0,3);table.setHorizontalHeaderLabels(['Sensor','Reading','Unit']);table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch);table.setSelectionBehavior(QAbstractItemView.SelectRows);table.setEditTriggers(QAbstractItemView.NoEditTriggers);layout.addWidget(table);auto=QCheckBox('Set suggested gauge range and automatic unit');auto.setChecked(True);layout.addWidget(auto);ok=QPushButton('Bind selected sensor');layout.addWidget(ok);refresh=QPushButton('Refresh readings');layout.addWidget(refresh)
        def populate():
            values=dict(self.monitor.readings);units=dict(self.monitor.units);meta=dict(getattr(self.monitor,'meta',{}));keys=sorted(set(SENSORS)|set(SYSTEM_UNITS)|set(values));table.setRowCount(0)
            for key in keys:
                u=units.get(key,infer_unit(key));v=values.get(key);label=key+' '+meta.get(key,'')
                if search.text().lower() not in (label+' '+u).lower():continue
                r=table.rowCount();table.insertRow(r);item=QTableWidgetItem(key);item.setToolTip(meta.get(key,key));table.setItem(r,0,item);table.setItem(r,1,QTableWidgetItem('—' if v is None else f'{v:.2f}'));table.setItem(r,2,QTableWidgetItem(u))
        def bind():
            r=table.currentRow()
            if r<0:return
            key=table.item(r,0).text();self.checkpoint()
            for q in self.selection():
                q['sensor']=key
                if auto.isChecked():
                    lo,hi=suggested_range(key,table.item(r,2).text());q.update(minimum=lo,maximum=hi,suffix='Auto')
            dialog.accept();self.properties()
        search.textChanged.connect(populate);refresh.clicked.connect(populate);ok.clicked.connect(bind);table.cellDoubleClicked.connect(lambda *_:bind());populate();dialog.exec()
    def update_preview(self,pix):self.canvas.im=pix;self.canvas.update()
