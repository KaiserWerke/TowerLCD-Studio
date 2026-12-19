from display_orientation import canvas_size
from PySide6.QtWidgets import *
from PySide6.QtCore import QTimer,Qt
from sensor_data import infer_unit,suggested_range
from designer_render import layer

def category(k,u,meta):
    t=(k+' '+meta).lower()
    if u=='RPM' or '/control/' in k.lower() or '/fans/' in t:return 'Cooling'
    if 'frame rate' in t or 'frame time' in t:return 'Game performance'
    if 'weather' in t:return 'Weather'
    if 'network' in t or 'throughput' in t:return 'Network'
    if 'gpu' in t or 'radeon' in t:return 'GPU / VRAM'
    if 'cpu' in t or 'ryzen' in t:return 'CPU'
    if 'memory' in t or 'ram' in t:return 'Memory'
    if 'disk' in t or 'nvme' in t or 'storage' in t:return 'Storage'
    return 'Other'

class Telemetry(QWidget):
    def __init__(self,monitor,designer,c,mode,show_designer,cooling=False):
        super().__init__();self.monitor=monitor;self.designer=designer;self.c=c;self.mode=mode;self.show_designer=show_designer;self.cooling=cooling;l=QVBoxLayout(self);r=QHBoxLayout();l.addLayout(r);self.search=QLineEdit();self.search.setPlaceholderText('Search sensor, device or unit');r.addWidget(self.search,1);self.cat=QComboBox();self.cat.addItems(['All','CPU','GPU / VRAM','Memory','Cooling','Storage','Network','Game performance','Weather','Other']);r.addWidget(self.cat);self.cat.setCurrentText('Cooling' if cooling else 'All');self.cat.setEnabled(not cooling);self.status=QLabel();l.addWidget(self.status);self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['Sensor','Current','Unit','Min','Max']);self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.setMinimumHeight(180);l.addWidget(self.table,1)
        row=QHBoxLayout();l.addLayout(row);self.kind=QComboBox();self.kind.addItems(['Value','Bar','Segments','Ring','Gauge','Line graph','Area graph','History bars','Analog meter','Tachometer','Peak meter','Heat strip','Vertical bar','Dot field']);row.addWidget(self.kind);b=QPushButton('Add selected sensor to LCD design');b.setObjectName('primary');b.clicked.connect(self.add);row.addWidget(b,1);self.table.cellDoubleClicked.connect(lambda *_:self.add());self.search.textChanged.connect(self.refresh);self.cat.currentTextChanged.connect(self.refresh);self.timer=QTimer(self);self.timer.timeout.connect(lambda:self.refresh() if self.isVisible() and not self.window().isMinimized() else None);self.timer.start(1000);self.refresh()
        if cooling:
            msg=QLabel('Read-only cooling telemetry. PWM/control percentage is the reported output, not an editable setting. 0 RPM can mean a stopped or unused fan. Use BIOS or a compatible fan-control utility to configure actual fan curves.');msg.setWordWrap(True);l.addWidget(msg)
    def refresh(self,*_):
        vals=dict(self.monitor.readings);units=dict(self.monitor.units);meta=dict(self.monitor.meta);q=self.search.text().lower();cat=self.cat.currentText();keys=[k for k in sorted(vals) if q in (k+' '+meta.get(k,'')+' '+units.get(k,'')).lower() and (cat=='All' or category(k,units.get(k,infer_unit(k)),meta.get(k,''))==cat)];old=self.table.item(self.table.currentRow(),0);selected=old.data(Qt.UserRole) if old else None;fmt=lambda v:'—' if v is None else f'{v:.2f}';self.status.setText(f'{len(keys)} readings • double-click or select a widget and add to your design');self.table.setUpdatesEnabled(False);self.table.setRowCount(len(keys))
        if selected not in keys:self.table.clearSelection();self.table.setCurrentCell(-1,-1)
        for i,k in enumerate(keys):
            samples=[v for v in self.monitor.history.get(k,[]) if v is not None];u=units.get(k,infer_unit(k));display=k.split(' | ')[-1] if ' | ' in k else k
            if '/control/' in k:display+=' (control %)'
            if '/fan/' in k:display+=' (RPM)'
            for j,v in enumerate([display,fmt(vals[k]),u,fmt(min(samples) if samples else None),fmt(max(samples) if samples else None)]):
                item=self.table.item(i,j)
                if item is None:item=QTableWidgetItem();self.table.setItem(i,j,item)
                if item.text()!=v:item.setText(v)
                if j==0:
                    if item.data(Qt.UserRole)!=k:item.setData(Qt.UserRole,k)
                    tip=meta.get(k,k)+'\n'+k
                    if item.toolTip()!=tip:item.setToolTip(tip)
            if k==selected:self.table.selectRow(i)
        self.table.setUpdatesEnabled(True)
    def add(self):
        item=self.table.item(self.table.currentRow(),0)
        if item is None:QMessageBox.information(self,'Select sensor','Choose a row first.');return
        k=item.data(Qt.UserRole);u=self.monitor.units.get(k,infer_unit(k));lo,hi=suggested_range(k,u);kind=self.kind.currentText();label=item.text();self.designer.checkpoint();ls=self.designer.layers;W,H=canvas_size(self.c);ls.extend([layer('Text',name=label+' label',text=label,x=12,y=8,w=min(220,W-24),h=18,size=13,color='#a8c2da'),layer(kind,name=label,sensor=k,x=12,y=28,w=min(200,W-24),h=42,size=25,minimum=lo,maximum=hi,suffix='Auto',color='#ffffff')]);self.designer.refresh(len(ls)-1)
        if self.c.get('mode')=='Media':self.mode.setCurrentText('Media + stats')
        self.show_designer()
