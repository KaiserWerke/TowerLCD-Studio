from PySide6.QtWidgets import *
from PySide6.QtCore import QTimer,Qt,Signal
from PySide6.QtGui import QIntValidator
import time,copy
from pathlib import Path
from media_pipeline import settings
from sentinel_runtime import save_config
from display_orientation import orientation,install_design
from profile_picker import pick_preset,pick_art
from adaptive_rules import names as custom_names
from profile_rules import NAMES,read_config,atomic_write,capture,default_design,read_json,effective

class ProfileRange(QWidget):
    """An always-draggable slider, typed value and explicit default reset.
    A default value is not a disabled control. Any intentional edit opts in."""
    edited=Signal(object)
    def __init__(self,label,lo,hi,step,suffix,parent=None):
        super().__init__(parent);self.lo=lo;self.hi=hi;self.step=step;self.suffix=suffix;self._override=None;self._default=hi;self._sync=False
        row=QHBoxLayout(self);row.setContentsMargins(0,0,0,0);row.setSpacing(6)
        title=QLabel(label);title.setMinimumWidth(105);row.addWidget(title)
        self.minus=QPushButton('−');self.minus.setFixedWidth(35);self.minus.setToolTip('Decrease '+label);row.addWidget(self.minus)
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(lo,hi);self.slider.setSingleStep(step);self.slider.setPageStep(step);self.slider.setTracking(True);self.slider.setMinimumWidth(95);self.slider.setMinimumHeight(32);self.slider.setStyleSheet('QSlider::groove:horizontal {background:#3c4755;height:8px;border-radius:4px;} QSlider::sub-page:horizontal {background:#6ba7ee;border-radius:4px;} QSlider::handle:horizontal {background:#d9edff;width:20px;height:20px;margin:-6px 0;border:1px solid #9ec8fa;border-radius:10px;}');row.addWidget(self.slider,1)
        self.plus=QPushButton('+');self.plus.setFixedWidth(35);self.plus.setToolTip('Increase '+label);row.addWidget(self.plus)
        self.value_box=QLineEdit();self.value_box.setAlignment(Qt.AlignCenter);self.value_box.setValidator(QIntValidator(lo,hi,self));self.value_box.setFixedWidth(62);self.value_box.setToolTip('Type exact '+label+' value, then press Enter');row.addWidget(self.value_box)
        unit=QLabel(suffix);unit.setFixedWidth(32);row.addWidget(unit)
        self.reset_button=QPushButton('Use default');self.reset_button.setMinimumWidth(105);self.reset_button.setToolTip('Remove this profile override');row.addWidget(self.reset_button)
        self.slider.valueChanged.connect(self.on_slider);self.slider.sliderPressed.connect(self.on_press)
        self.value_box.editingFinished.connect(self.commit_text);self.minus.clicked.connect(lambda:self.adjust(-step));self.plus.clicked.connect(lambda:self.adjust(step));self.reset_button.clicked.connect(self.reset)
        self.load(None,hi)
    def value(self):return self.slider.value()
    def override(self):return self._override
    def load(self,override,default):
        self._sync=True;self._default=max(self.lo,min(self.hi,int(default)));self._override=None if override is None else max(self.lo,min(self.hi,int(override)))
        v=self._default if self._override is None else self._override
        self.slider.setValue(v);self.value_box.setText(str(v));self.paint_state();self._sync=False
    def paint_state(self):
        self.reset_button.setText('Default ✓' if self._override is None else 'Use default');self.reset_button.setToolTip('Using global/default value' if self._override is None else 'Remove override and inherit default')
    def setValue(self,v):
        self._override=max(self.lo,min(self.hi,int(v)));self._sync=True;self.slider.setValue(self._override);self.value_box.setText(str(self._override));self.paint_state();self._sync=False;self.edited.emit(self._override)
    def on_slider(self,v):
        if not self._sync:self.setValue(v)
    def on_press(self):
        if self._override is None:self.setValue(self.slider.value())
    def adjust(self,delta):self.setValue(self.slider.value()+delta)
    def commit_text(self):
        raw=self.value_box.text().strip()
        try:v=max(self.lo,min(self.hi,int(raw)))
        except ValueError:self.value_box.setText(str(self.value()));return
        # Blurring an untouched default field must not create an override.
        if v!=self.slider.value():self.setValue(v)
        else:self.value_box.setText(str(v))
    def reset(self):
        self.load(None,self._default);self.edited.emit(None)

class Profiles(QWidget):
    def __init__(self,root,c,designer,mode,launch,show_designer):
        super().__init__();self.root=root;self.c=c;self.designer=designer;self.mode=mode;self.launch=launch;self.show_designer=show_designer;self.cfg=read_config(root);l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(7)
        self.status=QLabel();self.status.setWordWrap(True);l.addWidget(self.status);self.live_detail=QLabel();self.live_detail.setWordWrap(True);l.addWidget(self.live_detail)
        switches=QHBoxLayout();l.addLayout(switches);self.enabled=QCheckBox('Enable automatic screen switching');self.enabled.setChecked(self.cfg['enabled']);switches.addWidget(self.enabled)
        self.manual=QCheckBox('Use last manually applied design for Desktop');self.manual.setChecked(self.cfg['use_manual_desktop']);switches.addWidget(self.manual);switches.addStretch()
        columns=QHBoxLayout();columns.setSpacing(8);l.addLayout(columns);rules=QGroupBox('Detection rules');rule_layout=QVBoxLayout(rules);rule_layout.setSpacing(5);form=QFormLayout();form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows);rule_layout.addLayout(form);self.idle=QSpinBox();self.idle.setRange(1,120);self.idle.setValue(self.cfg['idle_minutes']);form.addRow('Idle after (minutes)',self.idle);self.hold=QSpinBox();self.hold.setRange(0,60);self.hold.setValue(self.cfg['hold_seconds']);form.addRow('Switch delay (seconds)',self.hold)
        self.apps={}
        for name in ('Gaming','Photo editing','Cinema'):
            q=QLineEdit(self.cfg['apps'].get(name,''));self.apps[name]=q;form.addRow(name+' executable names',q)
        self.browsers=QLineEdit(self.cfg['cinema_browsers']);form.addRow('Cinema browser executables',self.browsers)
        self.titles=QLineEdit(self.cfg['cinema_titles']);form.addRow('Cinema title keywords',self.titles)
        help=QLabel('Cinema matches the foreground browser window title or configured media-player executable. Add a show title if the service name is missing. Opening a normal browser tab does not trigger Cinema. Cinema, Gaming and Photo editing take priority over idle. This detects the viewing window, not actual video playback; paused videos and service browsing may also trigger it. Separate rules with commas.');help.setWordWrap(True);rule_layout.addWidget(help);rule_layout.addStretch()
        group=QGroupBox('LCD design for each activity');g=QVBoxLayout(group);g.setSpacing(6);columns.addWidget(group,1);columns.addWidget(rules,1)
        r=QHBoxLayout();g.addLayout(r);self.slot=QComboBox();self.slot.addItems(list(NAMES)+[n for n in custom_names(self.cfg) if n not in NAMES]);r.addWidget(self.slot,1);self.info=QLabel();self.info.setWordWrap(True);r.addWidget(self.info,2)
        for actions in [[('Choose preset…',self.preset),('Media only…',self.media_only)],[('Change artwork…',self.artwork),('Assign current design',self.assign)],[('Load into editor',self.edit),('Reset to built-in',self.reset)]]:
            row=QHBoxLayout();g.addLayout(row)
            for label,fn in actions:
                b=QPushButton(label);b.clicked.connect(fn);row.addWidget(b)
        r=QHBoxLayout();g.addLayout(r);direct=QPushButton('Add game / application profile…');direct.setObjectName('primary');direct.clicked.connect(self.add_application);r.addWidget(direct);advanced=QPushButton('Advanced rules · schedule & temperatures');advanced.clicked.connect(self.advanced);r.addWidget(advanced)
        overrides=QGroupBox('Display settings for selected profile');ovbox=QVBoxLayout(overrides);ovbox.setContentsMargins(8,12,8,7);ovbox.setSpacing(4);g.addWidget(overrides)
        self.profile_fps=ProfileRange('Refresh rate',2,12,1,'FPS');ovbox.addWidget(self.profile_fps)
        self.profile_brightness=ProfileRange('Brightness',0,100,5,'%');self.profile_brightness.setToolTip('Software brightness of rendered pixels, not physical LCD backlight. 0% is black.');ovbox.addWidget(self.profile_brightness)
        self.profile_fps.edited.connect(self.update_override);self.profile_brightness.edited.connect(self.update_override)
        row=QHBoxLayout();ovbox.addLayout(row);self.override_hint=QLabel('');self.override_hint.setWordWrap(True);row.addWidget(self.override_hint,1)
        test=QPushButton('Try on LCD · 5 s');test.clicked.connect(self.try_selected);row.addWidget(test)
        save=QPushButton('Save profile settings');save.setObjectName('primary');save.clicked.connect(self.save);row.addWidget(save)
        self.try_token=None;self.try_started=0
        self.overview=QLabel();self.overview.setWordWrap(True);g.addWidget(self.overview)
        note=QLabel('Choose a preset or artwork here without leaving Profiles. Save automatic profiles to commit all assignments. To fine-tune framing or layers, load the profile into the editor, adjust it and assign the current design again.');note.setWordWrap(True);g.addWidget(note);g.addStretch()
        ap=QGroupBox('Individual games and applications');av=QVBoxLayout(ap);l.addWidget(ap)
        self.app_table=QTableWidget(0,5);self.app_table.setHorizontalHeaderLabels(['Profile','Executable','Condition','LCD layout','Match']);self.app_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.app_table.setSelectionBehavior(QAbstractItemView.SelectRows);self.app_table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.app_table.setMinimumHeight(115);self.app_table.setMaximumHeight(215);av.addWidget(self.app_table)
        self.app_table.cellDoubleClicked.connect(lambda row,col:self.edit_application())
        rr=QHBoxLayout();av.addLayout(rr)
        for label,fn in [('Select profile',self.select_application),('Edit application rule',self.edit_application),('Remove application rule',self.remove_application)]:
            a=QPushButton(label);a.clicked.connect(fn);rr.addWidget(a)
        rr.addStretch()
        self.app_indices=[];self.app_rows()
        b=QPushButton('Save automatic profiles');b.setObjectName('primary');b.clicked.connect(self.save);l.addWidget(b);l.addStretch();self.slot.currentTextChanged.connect(self.describe);self.manual.toggled.connect(self.describe);self.describe();self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(1500);self.refresh()
    def describe(self,*_):
        def detail(n):
            if n=='Desktop' and self.manual.isChecked():return 'Last manual design'
            p=self.cfg['designs'].get(n)
            if not p:return 'Built-in design'
            return (p.get('preset_name') or ('Media only' if p.get('mode')=='Media' else 'Custom design'))+(' · '+Path(p['media']).name if p.get('media') and p.get('mode')!='Dashboard' else '')
        ov=self.cfg.get('overrides',{}).get(self.slot.currentText(),{});self.profile_fps.load(ov.get('fps'),self.c.get('fps',5));self.profile_brightness.load(ov.get('brightness'),self.c.get('display_brightness',100));self.show_override_hint()
        self.info.setText(detail(self.slot.currentText()));self.app_rows();self.overview.setText('  |  '.join(n+': '+detail(n) for n in list(NAMES)+[n for n in custom_names(self.cfg) if n not in NAMES]))
    def show_override_hint(self,changed=False):
        self.override_hint.setText(('Unsaved · ' if changed else '')+f'{self.slot.currentText()} · {self.profile_fps.value()} FPS · {self.profile_brightness.value()}% image brightness')
    def update_override(self,*_):
        n=self.slot.currentText()
        if not n:return
        o=self.cfg.setdefault('overrides',{}).setdefault(n,{})
        for key,control in (('fps',self.profile_fps),('brightness',self.profile_brightness)):
            value=control.override()
            if value is None:o.pop(key,None)
            else:o[key]=value
        self.show_override_hint(True)
    def try_selected(self):
        from lcd_trial import request
        self.profile_fps.commit_text();self.profile_brightness.commit_text()
        n=self.slot.currentText()
        try:
            cfg={**self.cfg,'use_manual_desktop':self.manual.isChecked()};scene=effective(self.c,cfg,n)
            self.try_token=request(self.root,scene,scene,n+' settings');self.try_started=time.time();self.launch()
            self.override_hint.setText('Sending selected profile to LCD for 5 seconds…')
        except Exception as e:QMessageBox.warning(self,'Profile audition',str(e))
    def advanced(self):
        from adaptive_ui import AdaptiveDialog
        d=AdaptiveDialog(self,self.cfg)
        if d.exec()!=QDialog.Accepted:return
        self.cfg=d.cfg;self.reload_slots(self.slot.currentText());self.describe()
        self.status.setText('Advanced rules updated. Enable automatic switching and Save automatic profiles to activate.')
    def reload_slots(self,name):
        self.slot.blockSignals(True);self.slot.clear();self.slot.addItems(list(NAMES)+[v for v in custom_names(self.cfg) if v not in NAMES]);self.slot.setCurrentText(name);self.slot.blockSignals(False)
    def app_rows(self):
        if not hasattr(self,'app_table'):return
        selected=self.app_table.currentRow();checks={q.get('id'):q for q in read_json(self.root/'profile-status.json',{}).get('rule_checks',[])}
        self.app_indices=[idx for idx,r in enumerate(self.cfg.get('rules',[])) if isinstance(r,dict) and r.get('kind') in ('Foreground application','Running application')]
        self.app_table.setRowCount(len(self.app_indices))
        for j,idx in enumerate(self.app_indices):
            r=self.cfg['rules'][idx];name=r['target'];d=self.cfg['designs'].get(name,{})
            layout=d.get('preset_name') or ('Custom design' if d else 'Choose preset')
            state=checks.get(r.get('id'),{});match='Disabled' if not r.get('enabled',True) else ('Matched' if state.get('matched') else state.get('reason','Not evaluated'))
            for k,t in enumerate((name,r.get('match',''),r['kind'].replace(' application',''),layout,match)):
                it=self.app_table.item(j,k)
                if it is None:self.app_table.setItem(j,k,QTableWidgetItem(str(t)))
                else:it.setText(str(t))
        if 0<=selected<len(self.app_indices):self.app_table.selectRow(selected)
    def selected_app(self):
        row=self.app_table.currentRow()
        return self.app_indices[row] if 0<=row<len(self.app_indices) else None
    def select_application(self):
        idx=self.selected_app()
        if idx is not None:self.slot.setCurrentText(self.cfg['rules'][idx]['target']);self.describe()
    def add_application(self):
        from adaptive_ui import ApplicationRuleDialog
        d=ApplicationRuleDialog(self)
        if d.exec()!=QDialog.Accepted:return
        r=d.result_rule;name=r['target']
        if name.casefold() in {n.casefold() for n in self.cfg.get('custom_profiles',[])}:
            QMessageBox.warning(self,'Application profile','That profile already exists. Edit its existing application rule or choose a unique name.');return
        self.cfg.setdefault('custom_profiles',[]).append(name);self.cfg.setdefault('rules',[]).append(r);self.reload_slots(name);self.describe()
        self.enabled.setChecked(True)
        # Give the new profile an explicit design instead of silently looking like Desktop.
        self.preset()
        self.save()
    def edit_application(self):
        from adaptive_ui import ApplicationRuleDialog
        idx=self.selected_app()
        if idx is None:return
        old=self.cfg['rules'][idx];d=ApplicationRuleDialog(self,old)
        if d.exec()!=QDialog.Accepted:return
        r=d.result_rule;name=r['target'];previous=old['target']
        if name!=previous:
            if name.casefold() in {n.casefold() for n in custom_names(self.cfg)}:QMessageBox.warning(self,'Application profile','That name is already used.');return
            for key in ('designs','overrides'):
                if previous in self.cfg.get(key,{}):self.cfg[key][name]=copy.deepcopy(self.cfg[key][previous])
            self.cfg.setdefault('custom_profiles',[]).append(name)
        self.cfg['rules'][idx]=r;self.reload_slots(name);self.describe();self.save()
    def remove_application(self):
        idx=self.selected_app()
        if idx is None:return
        if QMessageBox.question(self,'Remove rule','Remove the selected matching rule? Its saved LCD layout will be retained.')!=QMessageBox.Yes:return
        self.cfg['rules'].pop(idx);self.reload_slots(self.slot.currentText());self.describe();self.save()

    def store(self,d):
        self.cfg['designs'][self.slot.currentText()]=capture(d)
        if self.slot.currentText()=='Desktop':self.manual.setChecked(False)
        self.describe()
    def preset(self):
        p=pick_preset(self,self.root,orientation(self.c),self.c.get("display_size",(480,128)),self.c.get("layout_policy","Responsive"))
        if not p:return
        p={**settings({}),**p}
        if p['mode']!='Dashboard':
            existing=p.get('media','') or self.cfg['designs'].get(self.slot.currentText(),{}).get('media','') or self.c.get('media','')
            path=pick_art(self,self.root,existing)
            if not path:return
            p['media']=path
        else:p['media']=''
        self.store(p)
    def media_only(self):
        existing=self.cfg['designs'].get(self.slot.currentText(),{}).get('media','') or self.c.get('media','')
        path=pick_art(self,self.root,existing)
        if path:self.store({**settings({}), 'mode':'Media','media':path,'background':'#000000','layers':[],'preset_name':'Media only'})
    def artwork(self):
        import copy
        p=copy.deepcopy(self.cfg['designs'].get(self.slot.currentText()) or default_design(self.slot.currentText()))
        path=pick_art(self,self.root,p.get('media','') or self.c.get('media',''))
        if not path:return
        p['media']=path
        if p['mode']=='Dashboard':p['mode']='Media + stats'
        self.store(p)
    def assign(self):
        if self.c.get('mode')!='Dashboard' and not Path(self.c.get('media','')).is_file():QMessageBox.warning(self,'Media required','Import artwork before assigning this design.');return
        d=capture(self.c);d.pop('preset_name',None);self.store(d)
    def edit(self):
        import copy
        d=copy.deepcopy(self.cfg['designs'].get(self.slot.currentText()) or default_design(self.slot.currentText()));self.designer.checkpoint();install_design(self.c,{**settings(d),**d});self.mode.setCurrentText(self.c['mode']);self.designer.refresh(0);self.info.setText('Loaded into editor; adjust and assign again.');self.show_designer()
    def reset(self):self.cfg['designs'].pop(self.slot.currentText(),None);self.describe()
    def save(self):
        self.profile_fps.commit_text();self.profile_brightness.commit_text()
        self.cfg.update(enabled=self.enabled.isChecked(),use_manual_desktop=self.manual.isChecked(),idle_minutes=self.idle.value(),hold_seconds=self.hold.value(),apps={k:q.text() for k,q in self.apps.items()},cinema_browsers=self.browsers.text(),cinema_titles=self.titles.text())
        try:save_config(self.root/'profiles.json',self.cfg);self.launch();self.status.setText('Saved. Automatic switching runs in playback engine.');self.show_override_hint()
        except Exception as e:QMessageBox.warning(self,'Save automatic profiles',str(e))
    def refresh(self):
        if not self.isVisible() or self.window().isMinimized():return
        s=read_json(self.root/'profile-status.json',{});stale=time.time()-s.get('updated',0)>8
        actual=s.get('actual',{});self.status.setText(('Engine status stale · ' if stale else '')+'Active LCD: '+str(actual.get('profile') or s.get('profile','Engine not reporting'))+'   |   Activity: '+s.get('profile','—')+'   |   Foreground: '+(s.get('foreground') or '—')+'   |   Rule: '+(s.get('rule') or '—'))
        pending=s.get('pending','');wait=' · Waiting to switch to '+pending if pending and pending!=s.get('profile') else ''
        rd=s.get('readings',{});temp=lambda k:('—' if rd.get(k) is None else f"{rd[k]:.1f} °C")
        value=('Waiting for engine status' if stale else 'Automation ON' if s.get('enabled') else 'Automation OFF — enable and save')+wait+'   |   Local '+s.get('local_time','—')+'   |   CPU '+temp('CPU temperature')+'   |   GPU '+temp('GPU temperature')+'   |   FPS '+str(actual.get('fps','—'))+'   |   Dim '+str(actual.get('brightness','—'))+'%'
        if actual.get('reason'):value+='   |   '+actual['reason']
        if s.get('errors'):value+='   |   '+'; '.join(s['errors'])
        self.live_detail.setText(value);self.app_rows()
        if self.try_token:
            t=read_json(self.root/'try-status.json',{})
            if t.get('token')==self.try_token:
                state=t.get('state','')
                if state=='Showing':self.override_hint.setText('On LCD now · '+str(max(0,int(t.get('until',time.time())-time.time()+.99)))+' s remaining')
                elif state in ('Finished','Failed'):
                    self.try_token=None
                    if state=='Failed':self.override_hint.setText('LCD trial failed: '+t.get('error','Unknown error'))
                    else:self.show_override_hint()
            elif time.time()-self.try_started>12:self.try_token=None;self.override_hint.setText('LCD trial did not start · check Diagnostics')

