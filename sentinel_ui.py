"""Lightweight tray and Studio health workspace. All status is local."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QIcon,QAction
from PySide6.QtWidgets import (QApplication,QSystemTrayIcon,QMenu,QMessageBox,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,
                              QGroupBox,QLabel,QPushButton,QPlainTextEdit,QComboBox,QFileDialog)
from startup_runtime import resolve_tool,shortcut
from assurance_runtime import (safe_state,set_safe_mode,RESET_LABELS,reset_section,installed_integrity,diagnostic_report,performance_summary)
from display_devices import read_target,VIRTUAL,is_virtual,target_label
from sentinel_runtime import (read_json,request_restart,set_enabled,backup_safely,VERSION,CREATE_FLAGS,single_instance,CONFIG_FILES,restore_snapshot)

def status_data(root):
    root=Path(root)
    guard=read_json(root/'sentinel-status.json',{}) or {};engine=read_json(root/'engine-health.json',{}) or {}
    try:fresh=0<=time.time()-float(guard.get('updated',0))<5
    except (TypeError,ValueError):fresh=False
    valid=fresh and guard.get('token') and guard.get('token')==engine.get('token') and guard.get('worker_pid')==engine.get('pid')
    return guard if fresh else {},engine if valid else {}

def age(ts):
    if not ts:return '—'
    seconds=max(0,round(time.time()-ts))
    return f'{seconds} s ago' if seconds<60 else f'{seconds//60} min ago'

def summary(root):
    guard,h=status_data(root)
    c=read_json(Path(root)/'settings.json',{}) or {}
    if safe_state(root)['active']:return 'Safe mode · custom playback stopped'
    if not guard:return 'Supervisor offline'
    if not c.get('enabled',True):return 'Playback paused'
    if not h:return 'Starting playback worker'
    if time.time()-h.get('updated',0)>8:return 'Worker not responding — watchdog active'
    if h.get('output_target','physical')!=read_target(root):return 'Switching display output'
    if h.get('phase')=='Retrying':return h.get('error_type','Playback')+' — retrying'
    if h.get('phase')=='Waiting for design':return 'Waiting for a saved design'
    if is_virtual(h.get('output_target')):
        return 'Virtual LCD active' if h.get('last_virtual_frame') and time.time()-h['last_virtual_frame']<6 else h.get('phase','Starting virtual LCD')
    if h.get('last_ack') and time.time()-h['last_ack']<6:return 'LCD communication active'
    return h.get('phase','Starting')

def open_folder(path):
    Path(path).mkdir(exist_ok=True,parents=True);os.startfile(str(path))

def tray_main(root,script):
    with single_instance('TowerLCDTrayV1') as acquired:
        if not acquired:return
        app=QApplication(sys.argv[:1]);app.setQuitOnLastWindowClosed(False)
        if not QSystemTrayIcon.isSystemTrayAvailable():return
        icon=QIcon(str(Path(script).with_name('TowerLCD.ico')));app.setWindowIcon(icon)
        tray=QSystemTrayIcon(icon);menu=QMenu();headline=menu.addAction('TowerLCD Studio');headline.setEnabled(False);menu.addSeparator()
        status=menu.addAction('Starting…');status.setEnabled(False)
        def open_studio():
            # Open the editor separately so closing it leaves the lightweight tray.
            try:
                from app_launch import app_command
                subprocess.Popen(app_command(script),creationflags=CREATE_FLAGS)
            except OSError as e:tray.showMessage('TowerLCD',str(e))
        menu.addAction('Open Studio',open_studio)
        pause=menu.addAction('Pause playback')
        def toggle():
            try:
                if safe_state(root)['active']:
                    if QMessageBox.question(None,'Exit safe mode','Resume normal playback using your saved settings?')==QMessageBox.Yes:set_safe_mode(root,False)
                    refresh();return
                c=read_json(Path(root)/'settings.json',{}) or {};set_enabled(root,not c.get('enabled',True))
            except Exception as e:tray.showMessage('TowerLCD',str(e))
            refresh()
        pause.triggered.connect(toggle)
        def reconnect():
            if safe_state(root)['active']:
                tray.showMessage('TowerLCD','Exit safe mode before reconnecting.');return
            try:request_restart(root);tray.showMessage('TowerLCD','Reconnecting playback. Your design is unchanged.')
            except OSError as e:tray.showMessage('TowerLCD',str(e))
        menu.addAction('Reconnect LCD',reconnect)
        def enter_safe():
            try:set_safe_mode(root,True);refresh()
            except OSError as e:tray.showMessage('TowerLCD',str(e))
        menu.addAction('Enter safe mode',enter_safe)
        def recovery_tools():
            try:
                from app_launch import app_command
                subprocess.Popen(app_command(script,'--recovery'),creationflags=CREATE_FLAGS)
            except OSError as e:tray.showMessage('TowerLCD',str(e))
        menu.addAction('Recovery tools',recovery_tools)
        menu.addAction('Open logs and backups',lambda:open_folder(root))
        menu.addSeparator();menu.addAction('Exit tray (playback continues)',app.quit)
        tray.setContextMenu(menu);tray.setToolTip('TowerLCD Studio');tray.activated.connect(lambda reason:open_studio() if reason==QSystemTrayIcon.ActivationReason.DoubleClick else None)
        def refresh():
            msg=summary(root);status.setText(msg);tray.setToolTip('TowerLCD Studio · '+msg)
            c=read_json(Path(root)/'settings.json',{}) or {};pause.setText('Pause playback' if c.get('enabled',True) else 'Resume playback');pause.setEnabled(bool(c.get('mode')));
            if safe_state(root)['active']:pause.setText('Exit safe mode');pause.setEnabled(True)
        timer=QTimer();timer.timeout.connect(refresh);timer.start(2000);refresh();tray.show();app.exec();tray.hide()

class Diagnostics(QWidget):
    def __init__(self,root,launch,parent=None,reload_close=None):
        super().__init__(parent);self.root=Path(root);self.launch=launch;self.fields={};self.last_backup_refresh=0;self.startup_checked=False;self.startup_inflight=False;self.startup_result=None;self.reload_close=reload_close or (lambda:self.window().close());self.integrity_result=None;self.integrity_progress=None;self.integrity_busy=False;self.device_result=None;self.device_busy=False
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(9)
        self.head=QLabel('Checking playback…');self.head.setStyleSheet('font-size:21px;font-weight:600;padding:8px 4px');layout.addWidget(self.head)
        actions=QHBoxLayout();layout.addLayout(actions)
        for name,fn in [('Reconnect LCD',self.reconnect),('Copy private-safe report',self.copy_report),('Save report…',self.save_report),('Open logs',lambda:open_folder(self.root))]:
            b=QPushButton(name);b.clicked.connect(fn);actions.addWidget(b)
            if name=='Reconnect LCD':b.setObjectName('primary')
        actions.addStretch()
        recovery=QGroupBox('Assurance · recovery');rl=QVBoxLayout(recovery);layout.addWidget(recovery)
        self.safe_label=QLabel('Normal playback');self.safe_label.setWordWrap(True);rl.addWidget(self.safe_label)
        row=QHBoxLayout();rl.addLayout(row)
        self.safe_button=QPushButton('Enter safe mode');self.safe_button.clicked.connect(self.toggle_safe);row.addWidget(self.safe_button)
        self.verify_button=QPushButton('Check installed files');self.verify_button.clicked.connect(self.check_integrity);row.addWidget(self.verify_button)
        repair=QPushButton('Repair from installer…');repair.clicked.connect(self.repair);row.addWidget(repair)
        self.detect_button=QPushButton('Check LCD detection');self.detect_button.clicked.connect(self.check_device);row.addWidget(self.detect_button);row.addStretch()
        self.integrity_label=QLabel('File integrity: not checked');self.integrity_label.setWordWrap(True);rl.addWidget(self.integrity_label)
        self.device_label=QLabel('USB detection: not checked');self.device_label.setWordWrap(True);rl.addWidget(self.device_label)
        self.history_label=QLabel('Recovery history: no entries');self.history_label.setWordWrap(True);rl.addWidget(self.history_label)
        resetrow=QHBoxLayout();rl.addLayout(resetrow);resetrow.addWidget(QLabel('Reset only'))
        self.reset_choice=QComboBox()
        for key,label in RESET_LABELS.items():self.reset_choice.addItem(label,key)
        resetrow.addWidget(self.reset_choice,1);reset=QPushButton('Reset selected section…');reset.clicked.connect(self.reset);resetrow.addWidget(reset)
        hint=QLabel('Safe mode stops the background worker and releases USB. It does not erase a design or change the selected output. The physical screen may retain its last image. Reset archives only the selected configuration; saved presets and media remain.');hint.setObjectName('muted');hint.setWordWrap(True);rl.addWidget(hint)
        perf=QGroupBox('Measured playback cost');pl=QVBoxLayout(perf);layout.addWidget(perf)
        self.perf_label=QLabel('Waiting for live frame timings…');self.perf_label.setWordWrap(True);pl.addWidget(self.perf_label)
        startup=QGroupBox('Automatic startup');sl=QHBoxLayout(startup);layout.addWidget(startup)
        self.startup_label=QLabel('Checking the sign-in shortcut when this page opens…');self.startup_label.setWordWrap(True);sl.addWidget(self.startup_label,1)
        self.startup_check=QPushButton('Check startup');self.startup_check.clicked.connect(lambda:self.check_startup(False));sl.addWidget(self.startup_check)
        self.startup_repair=QPushButton('Repair startup');self.startup_repair.clicked.connect(lambda:self.check_startup(True));sl.addWidget(self.startup_repair)
        panels=QGridLayout();panels.setSpacing(9);layout.addLayout(panels)
        groups=[('Playback supervisor',[('Supervisor','supervisor'),('Worker process','worker'),('Worker heartbeat','heartbeat'),('Automatic / manual restarts','restarts'),('Last recovery','recovery')]),
                ('Display output',[('Saved output','output'),('Worker output','worker_output'),('Last virtual frame','virtual'),('Virtual frames (worker)','virtual_count'),('Engine phase','phase'),('Active profile','profile'),('Last frame acknowledgement','ack'),('Acknowledged frames (worker)','frames'),('Connection retries (worker)','retries'),('Output sessions opened','opens'),('Current session','session'),('Session opened','connected')]),
                ('Hardware and media',[('Hardware sensor provider','lhm'),('Last sensor response','lhm_last'),('Sensor readings reported','lhm_count'),('FFmpeg','ffmpeg'),('Shared media cache','cache')])]
        for i,(name,fields) in enumerate(groups):
            card=QGroupBox(name);grid=QGridLayout(card);grid.setHorizontalSpacing(12);grid.setVerticalSpacing(7)
            for j,(label,key) in enumerate(fields):
                l=QLabel(label);l.setObjectName('muted');v=QLabel('—');v.setWordWrap(True);v.setTextInteractionFlags(Qt.TextSelectableByMouse);grid.addWidget(l,j,0);grid.addWidget(v,j,1);self.fields[key]=v
            grid.setColumnStretch(1,1);panels.addWidget(card,i//2,i%2)
        errors=QGroupBox('Last playback error');er=QVBoxLayout(errors);self.err=QLabel('No recent error.');self.err.setWordWrap(True);self.err.setTextInteractionFlags(Qt.TextSelectableByMouse);er.addWidget(self.err)
        caution=QLabel('A USB acknowledgement means the hardware replied, not that its pixels visibly changed. Virtual frames never count as USB acknowledgements.');caution.setWordWrap(True);caution.setObjectName('muted');er.addWidget(caution);panels.addWidget(errors,1,1)
        backup=QGroupBox('Configuration backups');bl=QVBoxLayout(backup);layout.addWidget(backup)
        self.backups=QComboBox();bl.addWidget(self.backups);row=QHBoxLayout();bl.addLayout(row)
        for name,fn in [('Back up now',self.backup),('Restore selected backup',self.restore),('Open selected backup',self.open_backup),('Open backups folder',lambda:open_folder(self.root/'backups'))]:
            b=QPushButton(name);row.addWidget(b);b.clicked.connect(fn)
        row.addStretch()
        note=QLabel('Up to 20 distinct saved snapshots of settings, automatic profiles and custom presets. Artwork files are not duplicated. Restore closes Studio so the recovered configuration can be reloaded cleanly. A pre-restore safety copy is kept.');note.setWordWrap(True);note.setObjectName('muted');bl.addWidget(note)
        layout.addStretch()
        self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(1000);self.refresh_backups();self.refresh()
    def check_startup(self,repair=False):
        if self.startup_inflight:return
        self.startup_checked=True;self.startup_inflight=True;self.startup_result=None
        self.startup_label.setText('Repairing shortcut…' if repair else 'Checking shortcut…')
        self.startup_check.setEnabled(False);self.startup_repair.setEnabled(False)
        def work():
            try:self.startup_result=shortcut(self.root,repair)
            except Exception as e:self.startup_result=dict(ok=False,state=str(e))
        threading.Thread(target=work,daemon=True).start()
    def reconnect(self):
        if safe_state(self.root)['active']:
            QMessageBox.information(self,'Reconnect','Exit safe mode before reconnecting the LCD.');return
        try:
            # If the supervisor isn't running, starting it already reconnects.
            guard,_=status_data(self.root)
            if guard:request_restart(self.root)
            else:self.launch()
            self.head.setText('Reconnect requested')
        except OSError as e:QMessageBox.warning(self,'Reconnect',str(e))
    def backup(self):
        if backup_safely(self.root):self.refresh_backups();QMessageBox.information(self,'Backup','Saved configuration snapshot is available.')
        else:QMessageBox.warning(self,'Backup','No valid saved configuration to back up, or the backup could not be written.')
    def refresh_backups(self):
        chosen=self.backups.currentData();self.backups.clear()
        for p in sorted((self.root/'backups').glob('snapshot-*'),reverse=True):
            m=read_json(p/'manifest.json')
            if m and m.get('files'):
                try:
                    files=m['files']
                    if not isinstance(files,list) or any(not isinstance(n,str) or n not in CONFIG_FILES for n in files):continue
                    label=datetime.fromtimestamp(float(m.get('created',0))).strftime('%Y-%m-%d %I:%M:%S %p')
                    self.backups.addItem(label+' · '+', '.join(files),str(p))
                except (ValueError,TypeError,OverflowError,OSError):continue
        if not self.backups.count():self.backups.addItem('No saved snapshots yet',None)
        i=self.backups.findData(chosen)
        if i>=0:self.backups.setCurrentIndex(i)
        self.last_backup_refresh=time.monotonic()
    def open_backup(self):
        p=self.backups.currentData()
        if p:open_folder(p)
    def restore(self):
        p=self.backups.currentData()
        if not p:return
        if QMessageBox.question(self,'Restore saved configuration','Restore the selected settings, profiles and presets? Unsaved Studio edits will be discarded. Restored playback settings take effect automatically. Studio will close after restoration; reopen it from the tray or desktop. A pre-restore safety copy will be kept.')!=QMessageBox.Yes:return
        try:
            safety=restore_snapshot(self.root,p);self.launch()
            QMessageBox.information(self,'Restored','Configuration restored. Safety copy saved in '+safety.name+'. Reopen Studio from the tray or desktop.')
            self.reload_close()
        except Exception as e:QMessageBox.warning(self,'Restore failed',str(e))
    def refresh(self):
        if not self.isVisible() or self.window().isMinimized():return
        if not self.startup_checked:self.check_startup(False)
        if self.startup_inflight and self.startup_result is not None:
            result=self.startup_result;self.startup_inflight=False;self.startup_check.setEnabled(True);self.startup_repair.setEnabled(True)
            self.startup_label.setText(result.get('state','Unknown startup status')+(' · Enable Tower LCD in Task Manager.' if result.get('disabled') else ''))
        guard,h=status_data(self.root);s=h.get('sensors',{}) or {};self.refresh_assurance(guard,h)
        msg=summary(self.root);self.head.setText(msg)
        self.head.setObjectName('diagnosticGood' if msg in ('LCD communication active','Virtual LCD active') else 'diagnosticWarning' if 'retry' in msg.lower() or 'not responding' in msg else '');self.head.style().unpolish(self.head);self.head.style().polish(self.head)
        values=dict(output=target_label(read_target(self.root)),worker_output=h.get('output_target','physical') if h else '—',virtual=age(h.get('last_virtual_frame')),virtual_count=str(h.get('virtual_frames','—')),supervisor=str(guard.get('pid','Offline')),worker=str(guard.get('worker_pid') or '—'),heartbeat=age(h.get('updated')),
                    restarts=str(guard.get('restarts','—')),recovery=guard.get('last_recovery','—'),phase=h.get('phase','—'),profile=h.get('profile','—'),
                    ack=age(h.get('last_ack')),frames=str(h.get('acknowledged_frames','—')),retries=str(h.get('retries','—')),opens=str(h.get('connection_opens','—')),session=('Open' if h.get('connection_open') else 'Released') if 'connection_open' in h else '—',connected=age(h.get('last_connected')),
                    lhm=(str(s.get('source',''))+' · '+str(s.get('state','—'))).strip(' ·'),lhm_last=age(s.get('last_ok')),lhm_count=str(s.get('sensor_count','—')),
                    ffmpeg='Found' if resolve_tool('ffmpeg',self.root) else 'Not found',cache=f"{h.get('shared_cache_mb',0):.1f} MB / 24 MB · {h.get('shared_cache_hits',0)} reuses" if h else '—')
        for k,v in values.items():self.fields[k].setText(str(v))
        last=h.get('last_failure') or {}
        if h.get('error'):
            hint={'LCD disconnected':'Check the Tower 300 LCD USB connection and Windows Device Manager.','USB busy':'Close TT RGB Plus, Kraken LCD Studio, or any other app holding the LCD.','USB communication':'If Windows still detects the LCD, try Reconnect LCD. If it remains frozen, shut down and power-cycle the LCD safely.'}.get(h.get('error_type'),'')
            self.err.setText(h.get('error_type','')+': '+h.get('error','')+f"\nRetry in approximately {h.get('retry_in',0)} s"+('\n'+hint if hint else ''))
        elif last:self.err.setText('Recovered · last '+str(last.get('type','error'))+' '+age(last.get('time'))+'\n'+str(last.get('message','')))
        else:self.err.setText('No recent error reported by the active worker.')
        if time.monotonic()-self.last_backup_refresh>15:self.refresh_backups()
    def report(self):
        guard,h=status_data(self.root)
        return diagnostic_report(self.root,guard,h,bool(resolve_tool('ffmpeg',self.root)))
    def copy_report(self):
        QApplication.clipboard().setText(json.dumps(self.report(),indent=2));QMessageBox.information(self,'Copied','The report contains only allowlisted technical fields, not media paths, song titles or raw logs. Review it before sharing.')
    def save_report(self):
        path,_=QFileDialog.getSaveFileName(self,'Save diagnostic summary','TowerLCD-diagnostics.json','JSON files (*.json)')
        if not path:return
        try:
            Path(path).write_text(json.dumps(self.report(),indent=2)+'\n',encoding='utf-8')
            QMessageBox.information(self,'Saved','Diagnostic summary saved. Nothing was uploaded.')
        except OSError as e:QMessageBox.warning(self,'Save failed',str(e))
    def toggle_safe(self):
        active=safe_state(self.root)['active']
        message='Resume normal playback with your currently saved design and profile rules?' if active else 'Stop the background worker and release the LCD connection? Your saved configuration is kept. You can leave safe mode here or from the tray.'
        if QMessageBox.question(self,'Assurance',message)!=QMessageBox.Yes:return
        try:set_safe_mode(self.root,not active);self.launch();self.refresh()
        except OSError as e:QMessageBox.warning(self,'Safe mode',str(e))
    def check_integrity(self):
        if self.integrity_busy:return
        self.integrity_busy=True;self.integrity_result=None;self.integrity_progress=None;self.verify_button.setEnabled(False);self.integrity_label.setText('Checking installed file hashes…')
        def work():
            try:self.integrity_result=installed_integrity(self.root,lambda a,b:setattr(self,'integrity_progress',(a,b)))
            except Exception:self.integrity_result={'state':'check failed','checked':0,'issues':[]}
        threading.Thread(target=work,daemon=True).start()
    def check_device(self):
        if self.device_busy:return
        self.device_busy=True;self.device_result=None;self.detect_button.setEnabled(False);self.device_label.setText('Enumerating HID interfaces without opening the LCD…')
        def work():
            try:
                from display_devices import detect_physical
                self.device_result=detect_physical()[0]
            except Exception:self.device_result='Detection unavailable'
        threading.Thread(target=work,daemon=True).start()
    def repair(self):
        QMessageBox.information(self,'Repair installation','Choose the trusted same-version TowerLCDSetup.exe you originally built or downloaded. Setup verifies its package and reinstalls program files while preserving personal data. Do not select the small maintenance executable in the installed folder.')
        path,_=QFileDialog.getOpenFileName(self,'Select original TowerLCDSetup.exe',str(Path.home()/'Downloads'),'TowerLCD setup (TowerLCDSetup.exe)')
        if not path:return
        p=Path(path)
        if p.name.lower()!='towerlcdsetup.exe' or not p.is_file() or p.resolve().is_relative_to(self.root.resolve()):
            QMessageBox.warning(self,'Repair','Choose the original standalone installer outside the installed TowerLCD data folder.');return
        if QMessageBox.question(self,'Launch trusted setup','Launch this selected installer normally? Save your edits first. Setup will ask before closing Studio.')!=QMessageBox.Yes:return
        try:subprocess.Popen([str(p)],cwd=str(p.parent))
        except OSError as e:QMessageBox.warning(self,'Repair failed',str(e))
    def reset(self):
        key=self.reset_choice.currentData()
        if QMessageBox.question(self,'Reset configuration','Reset '+RESET_LABELS[key]+'? Saved presets and media are kept. A raw safety copy of the affected files is retained. Studio will close; save your work before continuing.')!=QMessageBox.Yes:return
        try:
            safety=reset_section(self.root,key)
            QMessageBox.information(self,'Reset complete','Safety copy: '+safety.name+'\nReopen Studio to use the reset configuration. Safe mode, if active, remains active.')
            self.reload_close()
        except Exception as e:QMessageBox.warning(self,'Reset failed',str(e))
    def refresh_assurance(self,guard,h):
        mode=safe_state(self.root);active=mode['active']
        self.safe_label.setText(('Safe mode active · '+mode['reason']+' · saved design preserved') if active else 'Normal playback · automatic recovery enabled')
        self.safe_button.setText('Exit safe mode' if active else 'Enter safe mode')
        if self.integrity_busy:
            if self.integrity_result is not None:
                self.integrity_busy=False;self.verify_button.setEnabled(True);r=self.integrity_result
                issues=r['issues'];detail=' · '+', '.join(n for n,_ in issues[:4]) if issues else ''
                self.integrity_label.setText(f"File integrity: {r['state']} · {r['checked']} checked · {len(issues)} issues"+detail)
            elif self.integrity_progress:
                i,total=self.integrity_progress;self.integrity_label.setText(f'Checking file integrity · {i}/{total}')
        if self.device_busy and self.device_result is not None:
            self.device_busy=False;self.detect_button.setEnabled(True);self.device_label.setText('USB detection: '+self.device_result+' · detection does not prove visible output')
        events=(read_json(self.root/'recovery-history.json',{}) or {}).get('events',[])
        if isinstance(events,list):
            names=[str(e.get('reason','')) for e in events[-4:] if isinstance(e,dict)]
            self.history_label.setText('Recent recovery: '+('  ·  '.join(names) if names else 'No entries'))
        perf=performance_summary((read_json(self.root/'performance.json',{}) or {}) if h else {},read_json(self.root/'process-totals.json',{}) or {})
        deffmt=lambda v,unit: '—' if v is None else f'{v:g}{unit}'
        stage=perf['slowest_stage'];stage_label={'decode':'media decoding','render':'composition / widgets','usb':'encoding / output / mirror'}.get(stage,'waiting for timings')
        self.perf_label.setText(f"Decode {deffmt(perf['decode'],' ms')}  ·  Render {deffmt(perf['render'],' ms')}  ·  Encode/output {deffmt(perf['usb'],' ms')}  (P95)\nSlowest measured stage: {stage_label}  ·  Frame-budget overruns: {deffmt(perf['missed_budget_pct'],'%')}\nTowerLCD process group: {deffmt(perf['cpu_pct'],'% CPU')}  ·  {deffmt(perf['rss_mb'],' MB RAM')}")
