"""Daily control center. Live engine frame (not the editable draft),
explicit scoped quick settings and non-destructive shortcut actions."""
import base64,copy,time,io
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QSize
from PySide6.QtGui import QImage,QPixmap,QIcon
from PySide6.QtWidgets import *
from PIL import Image
from ui_utils import PreviewSurface
from profile_ui import ProfileRange
from profile_rules import NAMES,read_config,effective,read_json
from adaptive_rules import names as custom_names
from display_orientation import orientation,install_design,projected,axis
from sentinel_runtime import save_config,read_json as valid_json,set_enabled,request_restart
from sentinel_ui import status_data,summary
from home_runtime import request_frame,upright_image,record_recent,photo_stamp

GLOBAL='Global defaults'

def favorite_design(key,data):
    from preset_gallery import ATELIER2_NAMES,atelier2_design,SPECTRUM_NAMES,spectrum_design
    from presets import CATALOG,OVERLAYS,build
    group,_,name=key.partition(':')
    if group=='custom':
        d=data.get('custom',{}).get(name)
        if not isinstance(d,dict):return None
        return dict(copy.deepcopy(d),preset_name=name,preset_key=key)
    if group!='built' or name not in {row[0] for row in CATALOG}:return None
    mode='Media + stats' if name in OVERLAYS else 'Dashboard'
    if name in ATELIER2_NAMES:d=dict(atelier2_design(name),mode=mode)
    elif name in SPECTRUM_NAMES:d=spectrum_design(name)
    else:
        bg,layers=build(name);d=dict(background=bg,layers=layers,mode=mode,layout_axis='Landscape')
    return dict(d,preset_name=name,preset_key=key)

def label(text='',muted=False):
    q=QLabel(text);q.setWordWrap(True)
    if muted:q.setObjectName('muted')
    return q

class ControlCenter(QWidget):
    def __init__(self,core,c,monitor,jump):
        super().__init__();self.core=core;self.root=Path(core.ROOT);self.c=c;self.monitor=monitor;self.jump=jump;self.gallery=None;self.profile_page=None;self.music_page=None;self.playlist_page=None;self.editor_changed=lambda:None;self.editor_install=lambda _:None;self.dirty=False;self.scope_key=GLOBAL;self.last_photo=None;self.last_request=0;self.last_lists=None;self.ack_state={};self.list_timer=0;self.status_timer=0;self.status_cache=None;self.ready=False
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0);outer.setSpacing(10)
        # Large, honest live display pane and compact controls stay above the fold.
        row=QHBoxLayout();row.setSpacing(10);outer.addLayout(row,3)
        live=QGroupBox('Live LCD');left=QVBoxLayout(live);left.setContentsMargins(12,14,12,10);left.setSpacing(7);row.addWidget(live,3)
        topline=QHBoxLayout();left.addLayout(topline);self.active=label('Waiting for playback');self.active.setStyleSheet('font-size:22px;font-weight:600');topline.addWidget(self.active,1);self.connection=label('Connecting',True);topline.addWidget(self.connection)
        self.now=label('No live frame yet',True);left.addWidget(self.now)
        self.preview=PreviewSurface(minimum=150,preferred=290,maximum=465,preferred_width=780);self.preview.setStyleSheet('background:#090c10');left.addWidget(self.preview,1)
        self.frame_note=label('Waiting for a rendered output frame. This is not a camera view.',True);left.addWidget(self.frame_note)
        actions=QHBoxLayout();left.addLayout(actions)
        self.pause=QPushButton('Pause playback');self.pause.setObjectName('primary');self.pause.clicked.connect(self.toggle_play);actions.addWidget(self.pause,1)
        b=QPushButton('Reconnect LCD');b.clicked.connect(self.reconnect);actions.addWidget(b,1)
        b=QPushButton('Open Designer');b.clicked.connect(lambda:self.jump('Designer'));actions.addWidget(b,1)
        b=QPushButton('Devices');b.clicked.connect(lambda:self.jump('Devices'));actions.addWidget(b,1)
        # Three honest health metrics are reported from the current worker / monitor.
        metrics=QHBoxLayout();left.addLayout(metrics)
        self.labels={}
        for title in ('CPU','GPU','TowerLCD total','Output'):
            card=QFrame();card.setObjectName('metricCard');v=QVBoxLayout(card);v.setContentsMargins(9,7,9,7);v.setSpacing(3);v.addWidget(label(title,True));q=label('—');q.setStyleSheet('font-size:17px;font-weight:600');v.addWidget(q);self.labels[title]=q;metrics.addWidget(card,1)
        self.sensors=label('Sensor connection: waiting',True);left.addWidget(self.sensors)
        controls=QGroupBox('Quick controls');right=QVBoxLayout(controls);right.setContentsMargins(12,14,12,10);right.setSpacing(8);row.addWidget(controls,2)
        sr=QHBoxLayout();right.addLayout(sr);sr.addWidget(label('Adjust'));self.scope=QComboBox();self.scope.addItem(GLOBAL,GLOBAL);sr.addWidget(self.scope,1);self.active_scope=QPushButton('Use active profile');self.active_scope.clicked.connect(self.select_active);sr.addWidget(self.active_scope)
        self.fps=ProfileRange('Refresh rate',2,12,1,'FPS');right.addWidget(self.fps)
        self.brightness=ProfileRange('Brightness',0,100,5,'%');self.brightness.setToolTip('Rendered image brightness, not hardware backlight. 0% is black.');right.addWidget(self.brightness)
        self.fps.edited.connect(self.changed);self.brightness.edited.connect(self.changed);self.fps.value_box.textEdited.connect(self.changed);self.brightness.value_box.textEdited.connect(self.changed)
        self.scope.currentIndexChanged.connect(self.scope_changed)
        self.scope_hint=label('Global defaults apply when a profile does not override them.',True);right.addWidget(self.scope_hint)
        r=QHBoxLayout();right.addLayout(r);self.save_btn=QPushButton('Save display settings');self.save_btn.setObjectName('primary');self.save_btn.clicked.connect(self.save_quick);r.addWidget(self.save_btn,2);self.revert_btn=QPushButton('Revert');self.revert_btn.clicked.connect(self.revert);r.addWidget(self.revert_btn,1)
        # Use the same real saved preferences as the specialist tabs.
        automation=QGroupBox('Automation');av=QVBoxLayout(automation);av.setContentsMargins(7,10,7,6);right.addWidget(automation)
        self.toggles={}
        for key,title,dest in [('profiles','Automatic activity profiles','Profiles'),('music','Music takeover','Music'),('playlist','Desktop playlist','Playlist')]:
            r=QHBoxLayout();av.addLayout(r);q=QCheckBox(title);r.addWidget(q,1);self.toggles[key]=q;q.toggled.connect(lambda value,k=key:self.toggle(k,value));b=QPushButton('Configure');b.clicked.connect(lambda _,page=dest:self.jump(page));r.addWidget(b)
        self.music_note=label('',True);right.addWidget(self.music_note)
        self.action_note=label('',True);right.addWidget(self.action_note);right.addStretch()
        # Favorites and recent saved designs are distinct; neither stores media bytes.
        row2=QHBoxLayout();row2.setSpacing(10);outer.addLayout(row2,2)
        self.lists={};self.shortcut_buttons={}
        for kind,title in [('favorites','Favorite presets'),('recent','Recently applied designs')]:
            box=QGroupBox(title);v=QVBoxLayout(box);v.setContentsMargins(10,12,10,8);row2.addWidget(box,1)
            listing=QListWidget();listing.setMinimumHeight(105);listing.setIconSize(QSize(144,40));listing.setSpacing(3);v.addWidget(listing,1);self.lists[kind]=listing
            rr=QHBoxLayout();v.addLayout(rr);self.shortcut_buttons[kind]=[]
            b=QPushButton('Try on LCD · 5 s');b.clicked.connect(lambda _,k=kind:self.shortcut(k,False));rr.addWidget(b,1);self.shortcut_buttons[kind].append(b)
            b=QPushButton('Apply as manual design');b.setObjectName('primary');b.clicked.connect(lambda _,k=kind:self.shortcut(k,True));rr.addWidget(b,1);self.shortcut_buttons[kind].append(b)
            if kind=='favorites':
                b=QPushButton('Browse presets');b.clicked.connect(lambda:self.jump('Presets'));rr.addWidget(b)
            listing.currentItemChanged.connect(lambda *_args,k=kind:self.update_shortcut_buttons(k))
            self.update_shortcut_buttons(kind)
            listing.itemDoubleClicked.connect(lambda _,k=kind:self.shortcut(k,False))
        self.ready=True;self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(250)
        self.revert()
    def bind(self,gallery,profiles,music,playlist,editor_changed,editor_install):
        self.gallery=gallery;self.profile_page=profiles;self.music_page=music;self.playlist_page=playlist;self.editor_changed=editor_changed;self.editor_install=editor_install;self.refresh_lists(True)
    def saved(self):
        path=self.core.CONFIG
        if path.exists() and valid_json(path) is None:raise ValueError('Recover invalid saved settings in Diagnostics first.')
        return self.core.load()
    def profile_config(self):
        p=self.root/'profiles.json'
        if p.exists() and valid_json(p) is None:raise ValueError('Recover invalid profile settings in Diagnostics first.')
        return read_config(self.root)
    def sync_check(self,q,value):
        q.blockSignals(True);q.setChecked(bool(value));q.blockSignals(False)
    def profile_names(self,cfg):
        return [GLOBAL]+list(dict.fromkeys(list(NAMES)+custom_names(cfg)))
    def refresh_scope(self,cfg):
        names=self.profile_names(cfg)
        if [self.scope.itemData(i) for i in range(self.scope.count())]==names:return
        name=self.scope.currentData() or GLOBAL;self.scope.blockSignals(True);self.scope.clear()
        for n in names:self.scope.addItem(n,n)
        i=self.scope.findData(name);self.scope.setCurrentIndex(max(0,i));self.scope.blockSignals(False)
    def select_active(self):
        s=read_json(self.root/'profile-status.json',{});name=s.get('profile')
        if time.time()-s.get('updated',0)>8 or name=='Manual':name=GLOBAL
        i=self.scope.findData(name)
        if i>=0:self.scope.setCurrentIndex(i)
        else:self.action_note.setText('No active profile available. Use global defaults.')
    def scope_changed(self,*_):
        if self.ready:self.revert()
    def changed(self,*_):
        self.dirty=True;self.scope.setEnabled(False);self.active_scope.setEnabled(False);self.revert_btn.setEnabled(True);self.save_btn.setEnabled(True)
        self.scope_hint.setText(f'Unsaved · {self.scope_key} · {self.fps.value()} FPS · {self.brightness.value()}% image brightness')
    def revert(self):
        try:
            c=self.saved();cfg=self.profile_config();self.refresh_scope(cfg);n=self.scope.currentData() or GLOBAL;self.scope_key=n
            for control in (self.fps,self.brightness):control.reset_button.setVisible(n!=GLOBAL)
            if n==GLOBAL:self.fps.load(c.get('fps'),5);self.brightness.load(c.get('display_brightness'),100)
            else:
                o=cfg.get('overrides',{}).get(n,{});self.fps.load(o.get('fps'),c.get('fps',5));self.brightness.load(o.get('brightness'),c.get('display_brightness',100))
            self.dirty=False;self.scope.setEnabled(True);self.active_scope.setEnabled(True);self.save_btn.setEnabled(False);self.revert_btn.setEnabled(False)
            self.scope_hint.setText(f'{n} · {self.fps.value()} FPS · {self.brightness.value()}% image brightness'+(' · profiles can override these defaults' if n==GLOBAL else ' · applies whenever this activity is active'))
        except Exception as e:self.action_note.setText(str(e))
    def save_quick(self):
        try:
            self.fps.commit_text();self.brightness.commit_text();n=self.scope_key
            if n==GLOBAL:
                c=self.saved();c.update(fps=self.fps.value(),display_brightness=self.brightness.value());self.core.save(c);self.c.update(fps=c['fps'],display_brightness=c['display_brightness']);self.editor_changed()
            else:
                p=self.profile_config();o=p.setdefault('overrides',{}).setdefault(n,{})
                for k,control in [('fps',self.fps),('brightness',self.brightness)]:
                    if control.override() is None:o.pop(k,None)
                    else:o[k]=control.override()
                save_config(self.root/'profiles.json',p)
                if self.profile_page is not None:
                    self.profile_page.cfg.setdefault('overrides',{})[n]=copy.deepcopy(o)
                    if self.profile_page.slot.currentText()==n:self.profile_page.describe()
            self.core.launch();self.status_cache=None;self.revert();self.action_note.setText('Display settings saved. Active profiles take effect automatically.')
        except Exception as e:self.action_note.setText('Could not save: '+str(e))
    def toggle(self,key,on):
        if not self.ready:return
        try:
            if key=='profiles':
                cfg=self.profile_config();cfg['enabled']=bool(on);save_config(self.root/'profiles.json',cfg)
                if self.profile_page is not None:
                    self.profile_page.cfg['enabled']=bool(on);self.sync_check(self.profile_page.enabled,on)
            else:
                c=self.saved();name='music_enabled' if key=='music' else 'playlist_enabled'
                if key=='playlist' and on and not c.get('playlist'):raise ValueError('Save at least one slide in Playlist before enabling it.')
                c[name]=bool(on);self.core.save(c);self.c[name]=bool(on)
                if key=='music' and self.music_page is not None:
                    self.music_page.options[name]=bool(on);self.sync_check(self.music_page.checks[name],on)
                if key=='playlist' and self.playlist_page is not None:self.sync_check(self.playlist_page.active,on)
            self.core.launch();self.status_cache=None;self.action_note.setText(('Enabled ' if on else 'Disabled ')+self.toggles[key].text().lower()+'.')
        except Exception as e:
            self.action_note.setText(str(e));self.status_cache=None;self.tick()
    def toggle_play(self):
        try:
            from assurance_runtime import safe_state,set_safe_mode
            if safe_state(self.root)['active']:
                if QMessageBox.question(self,'Exit safe mode','Resume normal playback with your saved settings?')==QMessageBox.Yes:
                    set_safe_mode(self.root,False);self.core.launch();self.status_cache=None
                return
            c=self.saved();on=not c.get('enabled',True);set_enabled(self.root,on);self.c['enabled']=on;self.core.launch();self.status_cache=None;self.action_note.setText('Playback resumed' if on else 'Playback paused')
        except Exception as e:self.action_note.setText(str(e))
    def reconnect(self):
        try:
            from assurance_runtime import safe_state
            if safe_state(self.root)['active']:
                self.action_note.setText('Exit safe mode before reconnecting.');return
            g,_=status_data(self.root)
            if g:request_restart(self.root)
            else:self.core.launch()
            self.action_note.setText('Reconnect requested · the background engine will reopen the LCD.')
        except Exception as e:self.action_note.setText('Reconnect failed: '+str(e))
    def refresh_lists(self,force=False):
        data=read_json(self.root/'presets-v06.json',{}) or {};recent=read_json(self.root/'home-recents.json',{}).get('items',[])
        signature=(tuple(data.get('favorites',[])),tuple(x.get('id') for x in recent),orientation(self.c))
        if not force and signature==self.last_lists:return
        self.last_lists=signature
        for kind,items in [('favorites',data.get('favorites',[])),('recent',recent)]:
            listing=self.lists[kind];current=listing.currentItem();prev=current.data(Qt.UserRole) if current else None;listing.clear()
            for value in items:
                design=favorite_design(value,data) if kind=='favorites' else value.get('design')
                if not design:continue
                name=design.get('preset_name') or (value.split(':',1)[-1] if kind=='favorites' else value.get('name','Custom dashboard'))
                item=QListWidgetItem(name+'  ·  '+design.get('mode','Dashboard'))
                item.setData(Qt.UserRole,value if kind=='favorites' else value.get('id'))
                item.setToolTip(name);listing.addItem(item)
                if item.data(Qt.UserRole)==prev:listing.setCurrentItem(item)
            if not listing.currentItem() and listing.count():listing.setCurrentRow(0)
            if not listing.count():
                item=QListWidgetItem('Star presets in Presets' if kind=='favorites' else 'Apply a design to start your history');item.setFlags(Qt.NoItemFlags);listing.addItem(item)
            self.update_shortcut_buttons(kind)
    def update_shortcut_buttons(self,kind):
        item=self.lists[kind].currentItem()
        for b in self.shortcut_buttons[kind]:b.setEnabled(bool(item and item.data(Qt.UserRole) is not None))
    def shortcut(self,kind,apply):
        try:
            item=self.lists[kind].currentItem()
            if not item or item.data(Qt.UserRole) is None:return
            key=item.data(Qt.UserRole)
            if kind=='favorites':d=favorite_design(key,read_json(self.root/'presets-v06.json',{}))
            else:d=next((x['design'] for x in read_json(self.root/'home-recents.json',{}).get('items',[]) if x.get('id')==key),None)
            if not d:raise ValueError('Design no longer exists.')
            saved=self.saved();d=copy.deepcopy(d)
            if d.get('mode')!='Dashboard':
                art=d.get('media') or saved.get('media','')
                if not art or not Path(art).is_file():
                    from profile_picker import pick_art
                    art=pick_art(self,self.root,art)
                    if not art:return
                d['media']=art
            if apply:
                install_design(saved,d);saved['enabled']=True
                from lcd_trial import cancel
                cancel(self.root);self.core.save(saved);record_recent(self.root,saved);self.c['enabled']=True
                # Only the chosen design is installed into the editor, not unrelated
                # saved settings: unsaved profile/playlist changes stay intact.
                self.editor_install(d);self.core.launch();self.status_cache=None;self.refresh_lists(True);self.action_note.setText('Manual design applied. Active automation may override it.')
            else:
                from lcd_trial import request
                request(self.root,d,saved,d.get('preset_name','Home preset'));self.core.launch();self.action_note.setText('Five-second LCD audition requested.')
        except Exception as e:self.action_note.setText('Could not use design: '+str(e))
    def tick(self):
        if not self.isVisible() or self.window().isMinimized():return
        now=time.time()
        if now-self.last_request>.75:request_frame(self.root);self.last_request=now
        if self.status_cache is None or now-self.status_timer>=.8:
            from assurance_runtime import safe_state
            self.safe_active=safe_state(self.root)['active']
            self.status_timer=now;self.status_cache=(read_json(self.core.CONFIG,{}) or {},read_config(self.root),*status_data(self.root),read_json(self.root/'performance.json',{}),read_json(self.root/'process-totals.json',{}))
        c,cfg,guard,h,p,total=self.status_cache
        self.sync_check(self.toggles['profiles'],cfg.get('enabled',False));self.sync_check(self.toggles['music'],c.get('music_enabled',True));self.sync_check(self.toggles['playlist'],c.get('playlist_enabled',False))
        self.pause.setText('Exit safe mode' if self.safe_active else 'Pause playback' if c.get('enabled',True) else 'Resume playback');self.connection.setText(summary(self.root) if now-self.status_timer<.26 else self.connection.text())
        frame=read_json(self.root/'home-preview.json',{})
        from display_devices import read_target,VIRTUAL,is_virtual,target_label
        target=read_target(self.root);virtual=is_virtual(target)
        trial=read_json(self.root/'try-status.json',{}) or {}
        audition=str(frame.get('profile','')).startswith('Try · ') and trial.get('state')=='Showing' and now<trial.get('until',0)
        # Guard against an old worker/file from a prior session. No claim that
        # acknowledgement confirms the physical panel pixels.
        fresh=bool(guard and h and frame.get('token')==guard.get('token') and frame.get('pid')==guard.get('worker_pid') and 0<=now-frame.get('updated',0)<4 and frame.get('output_target','physical')==target and h.get('output_target','physical')==target and h.get('phase')!='Retrying' and frame.get('sent_at',0)>=(h.get('last_connected') or 0) and 0<=now-frame.get('sent_at',frame.get('updated',0))<5 and (c.get('enabled',True) or audition))
        if fresh:
            try:
                stamp=photo_stamp(frame)
                if stamp!=self.last_photo:
                    with Image.open(io.BytesIO(base64.b64decode(frame['jpeg']))) as im:pic=upright_image(im.convert('RGB'),frame.get('orientation'))
                    self.preview.setPixmap(QPixmap.fromImage(QImage(pic.tobytes(),pic.width,pic.height,pic.width*3,QImage.Format_RGB888).copy()));self.last_photo=stamp
                    self.preview.preferred=410 if pic.height>pic.width else 260;self.preview.updateGeometry()
                self.active.setText(frame.get('profile','Manual'));self.now.setText(frame.get('preset','Custom display')+'   ·   '+' × '.join(map(str,frame.get('logical_size',[480,128])))+'   ·   '+str(frame.get('fps','—'))+' FPS target   ·   '+str(frame.get('brightness',100))+'% image brightness')
                self.frame_note.setText(('Virtual LCD · rendered frame, no USB traffic · ' if virtual else 'Last transmitted frame · USB acknowledgement reported · ')+str(max(0,int(now-frame.get('sent_at',frame['updated']))))+' s ago')
            except Exception as e:self.frame_note.setText('Could not decode live frame: '+str(e)[:100])
        else:
            self.active.setText('Playback paused' if not c.get('enabled',True) else h.get('profile') or 'Waiting for playback')
            self.now.setText('Last frame is not live' if self.last_photo else 'Awaiting live frame')
            self.frame_note.setText('Paused · last transmitted frame retained' if not c.get('enabled',True) else ('Waiting for a fresh virtual frame · ' if virtual else 'Waiting for a fresh USB frame · ')+'last displayed preview may be stale')
        readings=self.monitor.snapshot[0]
        def val(k,unit):
            x=readings.get(k)
            return f'{x:.0f}{unit}' if isinstance(x,(int,float)) else '—'
        self.labels['CPU'].setText(val('CPU temperature','°C')+' / '+val('CPU load','%'))
        self.labels['GPU'].setText(val('GPU temperature','°C')+' / '+val('GPU load','%'))
        ok=bool(h and h.get('output_target','physical')==target and now-p.get('updated',0)<7)
        def stat(k,unit):
            x=p.get(k)
            return f'{x:.1f}{unit}' if ok and isinstance(x,(int,float)) else '—'
        total_ok=bool(guard and total.get('supervisor_pid')==guard.get('pid') and now-total.get('updated',0)<12)
        def total_val(key,unit):
            v=total.get(key);return f'{v:.1f}{unit}' if total_ok and isinstance(v,(int,float)) else '—'
        self.labels['TowerLCD total'].setText(total_val('cpu_pct','%')+' / '+total_val('rss_mb',' MB'))
        self.labels['Output'].setText(stat('usb_fps',' /s'))
        self.sensors.setText('Sensor connection: '+str(getattr(self.monitor,'health',h.get('sensors',{})).get('state','Waiting'))+'   ·   System RAM: '+val('RAM usage','%')+'   ·   TowerLCD total includes FFmpeg; excludes LibreHardwareMonitor.')
        music=read_json(self.root/'music-status.json',{})
        self.music_note.setText(('Now playing: '+music.get('title','')+' — '+music.get('artist','')) if music.get('state')=='Playing' and now-music.get('updated',0)<12 else 'No active music session')
        if now-self.list_timer>1.2:
            self.list_timer=now;self.refresh_lists()
            if not self.dirty:
                n=self.scope.currentData() or GLOBAL;before=(n,self.fps.value(),self.brightness.value(),self.fps.override(),self.brightness.override())
                self.refresh_scope(cfg)
                n=self.scope.currentData() or GLOBAL
                o=cfg.get('overrides',{}).get(n,{})
                vals=(n,c.get('fps',5),c.get('display_brightness',100),c.get('fps'),c.get('display_brightness')) if n==GLOBAL else (n,o.get('fps',c.get('fps',5)),o.get('brightness',c.get('display_brightness',100)),o.get('fps'),o.get('brightness'))
                if before!=vals:self.revert()
