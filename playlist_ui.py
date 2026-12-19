from PySide6.QtWidgets import *

class PlaylistEditor(QWidget):
    def __init__(self,c,apply,designer,loaded):
        super().__init__();self.c=c;self.apply=apply;self.d=designer;self.loaded=loaded
        self.slides=c.setdefault('playlist',[])
        v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0)
        self.active=QCheckBox('Play slideshow on Desktop and in manual mode');self.active.setChecked(bool(c.get('playlist_enabled')));self.active.toggled.connect(lambda x:c.update(playlist_enabled=x));v.addWidget(self.active)
        r=QHBoxLayout();v.addLayout(r);r.addWidget(QLabel('Transition'));self.transition=QComboBox();self.transition.addItems(['Cut','Crossfade','Wipe right','Wipe down']);self.transition.setCurrentText(c.get('slide_transition','Crossfade'));self.transition.currentTextChanged.connect(lambda x:c.update(slide_transition=x));r.addWidget(self.transition)
        r.addWidget(QLabel('Duration'));self.fade=QDoubleSpinBox();self.fade.setRange(.2,2.5);self.fade.setSingleStep(.1);self.fade.setSuffix(' s');self.fade.setValue(c.get('slide_fade',.8));self.fade.valueChanged.connect(lambda x:c.update(slide_fade=x));r.addWidget(self.fade);r.addStretch()
        self.table=QTableWidget(0,3);self.table.setHorizontalHeaderLabels(['Slide','Display mode','Seconds']);self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);v.addWidget(self.table,1)
        r=QHBoxLayout();v.addLayout(r)
        for label,fn in [('Add current design',self.add),('Load into editor',self.load),('Replace with current',self.replace),('Up',lambda:self.move(-1)),('Down',lambda:self.move(1)),('Remove',self.delete)]:
            b=QPushButton(label);b.clicked.connect(fn);r.addWidget(b)
        note=QLabel('Slides are snapshots. Load one into Designer to edit it, then replace the slide. Apply to LCD saves the list and your current manual design. Missing artwork is skipped.');note.setWordWrap(True);v.addWidget(note)
        self.refresh(0)
    def refresh(self,index):
        self.table.setRowCount(0)
        for i,s in enumerate(self.slides):
            self.table.insertRow(i);self.table.setItem(i,0,QTableWidgetItem(s['name']));self.table.setItem(i,1,QTableWidgetItem(s['design']['mode']))
            q=QSpinBox();q.setRange(3,3600);q.setValue(s['seconds']);q.valueChanged.connect(lambda x,item=s:item.update(seconds=x));self.table.setCellWidget(i,2,q);self.table.setRowHeight(i,40)
        if self.slides:self.table.selectRow(max(0,min(index,len(self.slides)-1)))
    def capture(self):
        from pathlib import Path
        from profile_rules import capture
        if self.c['mode']!='Dashboard' and not Path(self.c.get('media','')).is_file():
            QMessageBox.warning(self,'Artwork missing','Choose artwork for this slide first.');return
        return capture(self.c)
    def add(self):
        d=self.capture()
        if not d:return
        name,ok=QInputDialog.getText(self,'New slide','Slide name',text='Scene '+str(len(self.slides)+1))
        if ok and name.strip():self.slides.append(dict(name=name.strip(),design=d,seconds=15));self.refresh(len(self.slides)-1)
    def replace(self):
        i=self.table.currentRow()
        if i<0:return
        d=self.capture()
        if d:self.slides[i]['design']=d;self.refresh(i)
    def load(self):
        from display_orientation import install_design
        i=self.table.currentRow()
        if i<0:return
        self.d.checkpoint();install_design(self.c,self.slides[i]['design']);self.d.refresh(0);self.loaded()
    def move(self,delta):
        i=self.table.currentRow();j=i+delta
        if i>=0 and 0<=j<len(self.slides):self.slides[i],self.slides[j]=self.slides[j],self.slides[i];self.refresh(j)
    def delete(self):
        i=self.table.currentRow()
        if i>=0:self.slides.pop(i);self.refresh(i)
        if not self.slides:self.active.setChecked(False)
