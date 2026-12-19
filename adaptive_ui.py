"""Editing custom activity rules; no Windows settings or games modified."""
import copy
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt,QTime
from adaptive_rules import KINDS,new_rule,exe
from profile_rules import NAMES
from pathlib import Path
class ApplicationRuleDialog(QDialog):
    """Direct application profile creation; never requires visiting Advanced."""
    def __init__(self,parent,rule=None):
        super().__init__(parent);self.setWindowTitle('Individual application profile');self.resize(700,310)
        self.result_rule=copy.deepcopy(rule or new_rule());v=QVBoxLayout(self)
        title=QLabel('Give a game or application its own LCD design');title.setStyleSheet('font-size:20px;font-weight:600');v.addWidget(title)
        f=QFormLayout();v.addLayout(f);self.profile=QLineEdit(rule.get('target','') if rule else '');self.profile.setPlaceholderText('e.g. World of Warcraft');f.addRow('Profile name',self.profile)
        self.match=QLineEdit(rule.get('match','') if rule else '');self.match.setPlaceholderText('e.g. Wow.exe')
        r=QHBoxLayout();r.addWidget(self.match,1);b=QPushButton('Running apps…');b.clicked.connect(self.running);r.addWidget(b);b=QPushButton('Browse EXE…');b.clicked.connect(self.browse);r.addWidget(b);f.addRow('Executable',r)
        self.kind=QComboBox();self.kind.addItems(['Foreground application','Running application']);self.kind.setCurrentText(rule.get('kind','Foreground application') if rule else 'Foreground application');f.addRow('Activate when',self.kind)
        self.priority=QSpinBox();self.priority.setRange(0,999);self.priority.setValue(rule.get('priority',50) if rule else 50);f.addRow('Priority',self.priority)
        self.music=QCheckBox('This application takes priority over automatic music');self.music.setChecked(rule.get('interrupt_music',False) if rule else True);f.addRow(self.music)
        self.enabled=QCheckBox('Enable this application rule');self.enabled.setChecked(rule.get('enabled',True) if rule else True);f.addRow(self.enabled)
        tip=QLabel('Foreground = only when you are using the application. Running = even when it is minimized. Select the actual game executable rather than its launcher. Higher priority wins when multiple rules match.');tip.setWordWrap(True);v.addWidget(tip)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);buttons.button(QDialogButtonBox.Save).setText('Create & enable' if rule is None else 'Save application rule');buttons.accepted.connect(self.commit);buttons.rejected.connect(self.reject);v.addWidget(buttons)
    def pick(self,name):
        self.match.setText(exe(name))
        if not self.profile.text().strip():self.profile.setText(Path(exe(name)).stem)
    def running(self):
        import psutil
        try:items=sorted({p.info.get('name') for p in psutil.process_iter(['name']) if p.info.get('name')},key=str.casefold)
        except Exception as e:QMessageBox.warning(self,'Running applications',str(e));return
        if not items:QMessageBox.information(self,'Running applications','No process names found. Browse for the executable instead.');return
        name,ok=QInputDialog.getItem(self,'Running applications','Select the application executable',items,0,False)
        if ok:self.pick(name)
    def browse(self):
        path,_=QFileDialog.getOpenFileName(self,'Select game or application executable','','Windows applications (*.exe)')
        if path:self.pick(path)
    def commit(self):
        name=self.profile.text().strip();match=self.match.text().strip()
        if not name or not match:QMessageBox.warning(self,'Application profile','Enter a profile name and executable.');return
        if name.casefold() in {n.casefold() for n in list(NAMES)+['Manual','Spotify','Music']}:QMessageBox.warning(self,'Application profile','Choose a unique name, not a built-in activity name.');return
        self.result_rule.update(name=name+' application',target=name,kind=self.kind.currentText(),match=match,priority=self.priority.value(),interrupt_music=self.music.isChecked(),enabled=self.enabled.isChecked());self.accept()

class RuleEditor(QDialog):
    def __init__(self,parent,rule,targets):
        super().__init__(parent);self.result_rule=copy.deepcopy(rule);self.setWindowTitle('Adaptive · Edit rule');self.resize(650,470);v=QVBoxLayout(self);f=QFormLayout();v.addLayout(f)
        self.name=QLineEdit(rule['name']);f.addRow('Rule name',self.name);self.kind=QComboBox();self.kind.addItems(KINDS);self.kind.setCurrentText(rule['kind']);f.addRow('Condition',self.kind)
        self.target=QComboBox();self.target.setEditable(True);self.target.addItems(list(dict.fromkeys(targets+[rule['target']])));self.target.setCurrentText(rule['target']);f.addRow('Target profile (type a new name)',self.target)
        self.priority=QSpinBox();self.priority.setRange(0,999);self.priority.setValue(rule.get('priority',50));f.addRow('Priority (highest wins)',self.priority)
        self.match=QLineEdit(rule.get('match',''));self.match.setPlaceholderText('game.exe, photoshop.exe');rr=QHBoxLayout();rr.addWidget(self.match,1);self.browse=QPushButton('Running apps…');rr.addWidget(self.browse);self.browse.clicked.connect(self.browse_apps);f.addRow('Executable names',rr)
        self.start=QTimeEdit(QTime.fromString(rule.get('start','18:00'),'HH:mm'));self.start.setDisplayFormat('HH:mm');self.end=QTimeEdit(QTime.fromString(rule.get('end','23:00'),'HH:mm'));self.end.setDisplayFormat('HH:mm');r=QHBoxLayout();r.addWidget(self.start);r.addWidget(QLabel('to'));r.addWidget(self.end);f.addRow('Local time',r)
        r=QHBoxLayout();self.days=[]
        for i,n in enumerate(['M','T','W','T','F','S','S']):
            q=QCheckBox(n);q.setChecked(i in rule.get('days',list(range(7))));r.addWidget(q);self.days.append(q)
        f.addRow('Days (Mon–Sun)',r)
        self.threshold=QSpinBox();self.threshold.setRange(20,120);self.threshold.setSuffix(' °C');self.threshold.setValue(rule.get('threshold',80));f.addRow('Temperature threshold',self.threshold)
        self.hyst=QSpinBox();self.hyst.setRange(0,30);self.hyst.setSuffix(' °C');self.hyst.setValue(rule.get('hysteresis',5));f.addRow('Clear below threshold minus',self.hyst)
        self.enable=QCheckBox('Enabled');self.enable.setChecked(rule.get('enabled',True));f.addRow(self.enable);self.interrupt=QCheckBox('This rule takes priority over automatic music');self.interrupt.setChecked(rule.get('interrupt_music',False));f.addRow(self.interrupt)
        tip=QLabel('Application conditions match executable names. Running application may match minimized apps. Overnight time ranges use the start day. Missing temperatures never trigger.');tip.setWordWrap(True);v.addWidget(tip)
        self.kind.currentTextChanged.connect(self.update_fields);self.update_fields();buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);buttons.accepted.connect(self.commit);buttons.rejected.connect(self.reject);v.addWidget(buttons)
    def update_fields(self,*_):
        k=self.kind.currentText();self.match.setEnabled('application' in k);self.browse.setEnabled('application' in k);self.start.setEnabled(k=='Time range');self.end.setEnabled(k=='Time range')
        for q in self.days:q.setEnabled(k=='Time range')
        self.threshold.setEnabled('temperature' in k);self.hyst.setEnabled('temperature' in k)
    def browse_apps(self):
        import psutil
        try:items=sorted({p.info.get('name') for p in psutil.process_iter(['name']) if p.info.get('name')},key=str.casefold)
        except Exception:items=[]
        if not items:return
        name,ok=QInputDialog.getItem(self,'Running applications','Executable',items,0,False)
        if ok:self.match.setText((self.match.text().strip()+', ' if self.match.text().strip() else '')+name)
    def commit(self):
        name=self.name.text().strip();target=self.target.currentText().strip()
        if not name or not target:QMessageBox.warning(self,'Rule','Enter a rule and target name.');return
        if 'application' in self.kind.currentText() and not self.match.text().strip():QMessageBox.warning(self,'Rule','Enter an executable name.');return
        self.result_rule.update(name=name,target=target,kind=self.kind.currentText(),priority=self.priority.value(),match=self.match.text(),start=self.start.time().toString('HH:mm'),end=self.end.time().toString('HH:mm'),days=[i for i,q in enumerate(self.days) if q.isChecked()],threshold=self.threshold.value(),hysteresis=self.hyst.value(),enabled=self.enable.isChecked(),interrupt_music=self.interrupt.isChecked());self.accept()
class AdaptiveDialog(QDialog):
    def __init__(self,parent,cfg):
        super().__init__(parent);self.cfg=copy.deepcopy(cfg);self.setWindowTitle('Adaptive · Advanced rules');self.resize(1000,630);v=QVBoxLayout(self);h=QLabel('Priority rules');h.setStyleSheet('font-size:22px;font-weight:600');v.addWidget(h);v.addWidget(QLabel('Advanced rules take precedence over built-in detection; higher priority wins. Ties use the displayed order.'))
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['Enabled','Rule','Condition','Target profile','Priority']);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);v.addWidget(self.table,1)
        row=QHBoxLayout();v.addLayout(row)
        for text,fn in [('New rule',lambda:self.edit(-1)),('Edit selected',lambda:self.edit(self.table.currentRow())),('Delete',self.remove),('Move up',lambda:self.move(-1)),('Move down',lambda:self.move(1))]:
            b=QPushButton(text);row.addWidget(b);b.clicked.connect(fn)
        self.table.cellDoubleClicked.connect(lambda r,c:self.edit(r));self.populate()
        b=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);b.button(QDialogButtonBox.Ok).setText('Keep rule changes');b.accepted.connect(self.accept);b.rejected.connect(self.reject);v.addWidget(b)
    def populate(self):
        rows=self.cfg.setdefault('rules',[]);self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,t in enumerate(('Yes' if r.get('enabled',True) else 'No',r['name'],r['kind'],r['target'],str(r['priority']))):self.table.setItem(i,j,QTableWidgetItem(t))
    def edit(self,i):
        rows=self.cfg['rules'];q=RuleEditor(self,rows[i] if i>=0 else new_rule(),list(NAMES)+self.cfg.get('custom_profiles',[]))
        if q.exec()!=QDialog.Accepted:return
        rule=q.result_rule
        if rule['target'] not in NAMES and rule['target'] not in self.cfg.setdefault('custom_profiles',[]):self.cfg['custom_profiles'].append(rule['target'])
        if i<0:rows.append(rule);i=len(rows)-1
        else:rows[i]=rule
        self.populate();self.table.selectRow(i)
    def remove(self):
        i=self.table.currentRow()
        if i>=0:self.cfg['rules'].pop(i);self.populate()
    def move(self,d):
        i=self.table.currentRow();j=i+d;rows=self.cfg['rules']
        if i>=0 and 0<=j<len(rows):rows[i],rows[j]=rows[j],rows[i];self.populate();self.table.selectRow(j)
