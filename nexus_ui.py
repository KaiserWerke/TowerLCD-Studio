"""Music layout gallery, fully editable music canvas and automatic player settings."""
import copy,time,json
from PySide6.QtCore import Qt,QTimer,QSize
from PySide6.QtGui import QImage,QPixmap,QIcon,QColor
from PySide6.QtWidgets import *
from ui_utils import PreviewSurface
from nexus_music import DEFAULTS,PLAYER_POLICIES,SAMPLE,live_position
import spectrum as sp
from music_design import STYLES,design_for,build,filtered,SAMPLE_VALUES
from music_widgets import ROLES,palette,art_key
from velocity_render import FrameRenderer
from designer_render import compose
from display_orientation import orientation,axis,canvas_size
from sensor_data import infer_unit
from sentinel_runtime import read_json
from lcd_trial import request,cancel
from designer_ui import Designer
from PIL import Image

def pixmap(im):
    return QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy())

def status_track(root):
    data=read_json(root/'music-status.json',{}) or {}
    if time.time()-data.get('updated',0)>12:return {'state':'Waiting for engine'}
    return data

class MusicPage(QWidget):
    def __init__(self,core,c,monitor):
        super().__init__();self.core=core;self.c=c;self.monitor=monitor;self.options={k:copy.deepcopy(c.get(k,v)) for k,v in DEFAULTS.items()};self.checks={};self.combos={}
        if self.options['music_style'] not in STYLES:self.options['music_style']=STYLES[0]
        self.style=self.options['music_style'];self.last_axis=axis(c);self.last_orientation=orientation(c);self.renderer=FrameRenderer();self.pix=None;self.last_target=None;self.token=None;self.started=0;self.gallery_dirty=True
        self.draft={**design_for({**c,**self.options},True),'lcd_orientation':orientation(c),'music_accent':self.options['music_accent']}
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0);outer.setSpacing(7)
        top=QHBoxLayout();outer.addLayout(top)
        self.status=QLabel('Waiting for music player');self.status.setStyleSheet('font-size:17px;font-weight:600');self.status.setWordWrap(True);self.status.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred);top.addWidget(self.status,1)
        self.try_btn=QPushButton('Try on LCD · 5s');self.try_btn.clicked.connect(self.audition);top.addWidget(self.try_btn)
        save=QPushButton('Save music setup');save.setObjectName('primary');save.clicked.connect(self.save);top.addWidget(save)
        self.saved=QLabel('Your current Spotify display is unchanged until you save this music setup.');self.saved.setWordWrap(True);self.saved.setObjectName('muted');outer.addWidget(self.saved)
        self.tabs=QTabWidget();outer.addWidget(self.tabs,1)
        layout_page=QWidget();lp=QHBoxLayout(layout_page);lp.setContentsMargins(0,6,0,0);lp.setSpacing(10);self.tabs.addTab(layout_page,'Music presets')
        self.gallery=QListWidget();self.gallery.setViewMode(QListView.IconMode);self.gallery.setResizeMode(QListView.Adjust);self.gallery.setMovement(QListView.Static);self.gallery.setWordWrap(True);self.gallery.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel);self.gallery.setSpacing(5);lp.addWidget(self.gallery,3)
        right=QWidget();r=QVBoxLayout(right);r.setContentsMargins(5,0,0,0);r.setSpacing(7);right.setMinimumWidth(325);lp.addWidget(right,2)
        self.title=QLabel(self.style);self.title.setObjectName('heading');r.addWidget(self.title)
        self.preview=PreviewSurface(minimum=130,preferred=245,maximum=400);r.addWidget(self.preview,1)
        self.caption=QLabel();self.caption.setWordWrap(True);self.caption.setObjectName('muted');r.addWidget(self.caption)
        edit=QPushButton('Customize every layer');edit.clicked.connect(lambda:self.tabs.setCurrentIndex(1));r.addWidget(edit)
        prefs=QGroupBox('Automatic music display');pref=QFormLayout(prefs);pref.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow);r.addWidget(prefs)
        self.check(pref,'Enable takeover while playing','music_enabled')
        self.combo(pref,'Media players','music_players',PLAYER_POLICIES)
        self.combo(pref,'Activity priority','music_priority',('All activities','Desktop / idle only'))
        self.combo(pref,'Color palette','music_accent',('Artwork','Neutral'))
        self.check(pref,'Show album name','music_album')
        self.check(pref,'Show progress bar','music_progress')
        self.player_hint=QLabel();self.player_hint.setWordWrap(True);self.player_hint.setObjectName('muted');r.addWidget(self.player_hint)
        self.palette_label=QLabel();self.palette_label.setWordWrap(True);r.addWidget(self.palette_label)
        r.addStretch()
        # Use the same real Designer canvas, layer selection, multiselect, inspector and widget tools.
        editor_page=QWidget();el=QVBoxLayout(editor_page);el.setContentsMargins(0,5,0,0);el.setSpacing(5);self.tabs.addTab(editor_page,'Music Designer')
        row=QHBoxLayout();el.addLayout(row)
        self.edit_label=QLabel(self.style+' · '+self.last_axis);self.edit_label.setStyleSheet('font-weight:600');row.addWidget(self.edit_label)
        row.addStretch();row.addWidget(QLabel('Background'))
        self.bgrole=QComboBox();self.bgrole.addItems(['Fixed','Dark surface','Light surface']);self.bgrole.setCurrentText(self.draft.get('music_background_role','Fixed'));self.bgrole.currentTextChanged.connect(self.change_bg_role);row.addWidget(self.bgrole)
        bg=QPushButton('Color…');bg.clicked.connect(self.change_bg);row.addWidget(bg)
        reset=QPushButton('Reset this layout');reset.clicked.connect(self.reset);row.addWidget(reset)
        self.editor=Designer(self.draft,monitor);self.editor.music_editor=True;self.editor.save_preset_button.hide();self.editor.kind.setMaximumWidth(255);self.editor.refresh(0);el.addWidget(self.editor,1)
        self.gallery.currentItemChanged.connect(self.select);self.gallery.itemDoubleClicked.connect(lambda _:self.tabs.setCurrentIndex(1))
        self.tabs.currentChanged.connect(lambda _:self.tick())
        self.rebuild_gallery();self.edit_fingerprint=self.fingerprint()
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(150)
    def check(self,r,label,k):
        q=QCheckBox(label);self.checks[k]=q;q.setChecked(bool(self.options[k]));q.toggled.connect(lambda v:self.set(k,v));r.addRow(q)
    def combo(self,r,label,k,values):
        q=QComboBox();self.combos[k]=q;q.addItems(values);q.setCurrentText(self.options[k]);q.currentTextChanged.connect(lambda v:self.set(k,v));r.addRow(label,q)
    def set(self,k,v):
        self.options[k]=v
        if k=='music_accent':self.draft[k]=v;self.stash();self.rebuild_gallery()
        self.saved.setText('Unsaved music setup');self.tick()
    def fingerprint(self):
        return json.dumps([self.style,self.last_axis,self.draft.get('background'),self.draft.get('music_background_role'),self.editor.layers],sort_keys=True,separators=(',',':'))
    def snapshot(self):
        return dict(mode='Dashboard',background=self.draft.get('background','#101010'),music_background_role=self.draft.get('music_background_role','Fixed'),layout_axis=self.last_axis,layout_resolution=list(canvas_size(self.draft)),layers=copy.deepcopy(self.editor.layers))
    def stash(self):
        self.options['music_designs'].setdefault(self.style,{})[self.last_axis]=self.snapshot()
    def load_draft(self,style,o,reset=False):
        self.style=style;self.options['music_style']=style;self.last_axis=axis({**self.c,'lcd_orientation':o});self.last_orientation=o
        cfg={**self.c,**self.options,'lcd_orientation':o}
        d=build(style,cfg) if reset else design_for(cfg,True)
        self.draft.update(d);self.editor.layers[:]=d['layers'];self.draft['layers']=self.editor.layers
        self.draft.update(lcd_orientation=o,display_size=self.c.get('display_size',[480,128]),layout_resolution=list(canvas_size(cfg)),layout_axis=self.last_axis,axis_variants={},music_accent=self.options['music_accent'])
        self.editor.undo.clear();self.editor.redo.clear();self.editor.canvas.im=None;self.editor.canvas.set_zoom(self.editor.canvas.zoom);self.editor.refresh(0)
        self.bgrole.blockSignals(True);self.bgrole.setCurrentText(d.get('music_background_role','Fixed'));self.bgrole.blockSignals(False)
        self.title.setText(style);self.edit_label.setText(style+' · '+self.last_axis);self.renderer=FrameRenderer();self.pix=None;self.last_target=None
    def reload_workspace(self):
        self.options={k:copy.deepcopy(self.c.get(k,v)) for k,v in DEFAULTS.items()}
        if self.options['music_style'] not in STYLES:self.options['music_style']=STYLES[0]
        for k,q in self.checks.items():
            q.blockSignals(True);q.setChecked(bool(self.options[k]));q.blockSignals(False)
        for k,q in self.combos.items():
            q.blockSignals(True);q.setCurrentText(self.options[k]);q.blockSignals(False)
        self.load_draft(self.options['music_style'],orientation(self.c));self.rebuild_gallery()
        self.edit_fingerprint=self.fingerprint();self.saved.setText('Music settings loaded for selected display.')
    def select(self,current,previous):
        if not current:return
        style=current.data(Qt.UserRole)
        if style==self.style:return
        self.stash();self.load_draft(style,orientation(self.c));self.saved.setText('Unsaved music layout');self.tick()
    def resizeEvent(self,event):
        super().resizeEvent(event);QTimer.singleShot(0,self.fit_gallery)
    def fit_gallery(self):
        if not hasattr(self,'gallery'):return
        width=max(250,self.gallery.viewport().width()-12);portrait=axis(self.c)=='Portrait'
        cw,ch=canvas_size(self.c);cols=max(1,min(5,width//(180 if portrait else 300)));card=width//cols;pic=min(480,card-20);h=min(315,max(48,round(pic*ch/cw)));self.gallery.setIconSize(QSize(min(pic,max(1,round(h*cw/ch))),h));self.gallery.setGridSize(QSize(card,h+38))
    def rebuild_gallery(self):
        if not self.isVisible():self.gallery_dirty=True;return
        self.gallery_dirty=False;self.gallery.blockSignals(True);self.gallery.clear()
        p=axis(self.c)=='Portrait';self.gallery.setIconSize(QSize(84,315) if p else QSize(288,77));self.gallery.setGridSize(QSize(145,355) if p else QSize(304,111))
        demo={**SAMPLE,'demo':True};cfg={**self.c,**self.options}
        values=SAMPLE_VALUES;units={k:infer_unit(k) for k in values}
        for style in STYLES:
            c={**cfg,'music_style':style,'music_progress':False};design=filtered(design_for(c),c)
            im=compose(Image.new('RGB',canvas_size(c)),design,values,units=units,music=demo,audio=sp.sample_audio())
            item=QListWidgetItem(QIcon(pixmap(im)),style);item.setData(Qt.UserRole,style);item.setTextAlignment(Qt.AlignCenter);self.gallery.addItem(item)
            if style==self.style:self.gallery.setCurrentItem(item)
        self.gallery.blockSignals(False);QTimer.singleShot(0,self.fit_gallery)
    def reset(self):
        if QMessageBox.question(self,'Reset music layout','Restore this orientation to the built-in design?')!=QMessageBox.Yes:return
        self.load_draft(self.style,orientation(self.c),True);self.saved.setText('Unsaved reset');self.tick()
    def change_bg_role(self,v):self.draft['music_background_role']=v;self.saved.setText('Unsaved music setup')
    def change_bg(self):
        col=QColorDialog.getColor(QColor(self.draft.get('background','#101010')),self)
        if col.isValid():self.editor.checkpoint();self.draft['background']=col.name();self.bgrole.setCurrentText('Fixed');self.saved.setText('Unsaved music setup')
    def save(self):
        try:
            self.stash();self.options['music_editable']=True
            saved=self.core.load()
            if self.core.CONFIG.exists() and read_json(self.core.CONFIG) is None:raise ValueError('Recover saved settings in Diagnostics first.')
            self.core.save({**saved,**self.options});self.c.update(copy.deepcopy(self.options));self.core.launch();self.saved.setText('Music setup saved · automatic playback is ready.');self.edit_fingerprint=self.fingerprint()
            self.rebuild_gallery()
        except Exception as e:self.saved.setText('Could not save: '+str(e))
    def current_track(self):
        data=status_track(self.core.ROOT)
        return data if data.get('state')=='Playing' and data.get('title') else SAMPLE
    def audition(self):
        try:
            track=dict(self.current_track());p=live_position(track) if not track.get('demo') else (102,285)
            if p:track.update(position=p[0],duration=p[1],frozen=True)
            cfg=filtered(self.snapshot(),{**self.c,**self.options})
            cfg['music_context']=track
            self.token=request(self.core.ROOT,cfg,self.c,self.style);self.started=time.time();self.core.launch();self.saved.setText('Preparing a temporary five-second preview…')
        except Exception as e:self.saved.setText('Preview failed: '+str(e))
    def trial_status(self):
        if not self.token:return
        s=read_json(self.core.ROOT/'try-status.json',{}) or {}
        if s.get('token')!=self.token:
            if time.time()-self.started>12:self.saved.setText('LCD did not respond. Check Diagnostics.');self.token=None
            return
        state=s.get('state')
        if state=='Showing':
            if time.time()>s.get('until',0)+8:self.saved.setText('Preview did not finish. Check Diagnostics.');self.token=None;return
            self.saved.setText('LCD preview · '+str(max(0,int(s.get('until',0)-time.time()+.99)))+'s remaining')
        elif state=='Finished':self.saved.setText('Preview complete · previous display restored');self.token=None
        elif state=='Failed':self.saved.setText('Preview failed: '+str(s.get('error','Check Diagnostics')));self.token=None
    def tick(self):
        if not self.isVisible() or self.window().isMinimized():return
        o=orientation(self.c)
        if o!=self.last_orientation:
            self.stash();self.load_draft(self.style,o);self.rebuild_gallery()
        if self.gallery_dirty:self.rebuild_gallery()
        self.trial_status()
        key=self.fingerprint()
        if key!=self.edit_fingerprint:
            self.edit_fingerprint=key
            if not self.token:self.saved.setText('Unsaved music layout · save the music setup to activate it.')
        data=status_track(self.core.ROOT);playing=data.get('state')=='Playing' and data.get('title');track=data if playing else SAMPLE
        self.status.setText((str(data.get('player') or 'Spotify')+' · '+data['title']) if playing else data.get('state','Waiting for music'))
        caption=(data.get('artist','')+' · '+data.get('album','')+(' · Artwork unavailable' if not data.get('art') else '')) if playing else (data.get('detail') or 'Sample track and original artwork · start a player to preview your own music.')
        if self.caption.text()!=caption:self.caption.setText(caption)
        policy=self.options['music_players']
        self.player_hint.setText('All media sessions may also include browser videos or movies.' if policy=='All media sessions' else 'Only recognized music applications that publish to Windows media controls.' if policy=='Music players' else 'Spotify desktop only · no account linking or API key.')
        p=palette(art_key(track));self.palette_label.setText('<span style="color:#d1d9e7">Cover palette</span> &nbsp; '+' '.join(f'<span style="background:{p[k]};color:{p[k]}">████</span>' for k in ('Dark surface','Accent','Muted light','Light surface')))
        self.editor.music_track=track
        audio=sp.read_status(self.core.ROOT);self.editor.audio_context=audio
        if sp.needs_audio(self.draft):sp.preview_request(self.core.ROOT)
        reads,hist,units=self.monitor.snapshot;cfg=filtered(self.editor.preview_config() if self.tabs.currentIndex()==1 else self.draft,{**self.c,**self.options});cfg['lcd_orientation']=o
        im,changed=self.renderer.update(None,cfg,reads,hist,units,music=track,audio=audio)
        refresh=changed or self.pix is None
        if refresh:self.pix=pixmap(im)
        target=self.editor if self.tabs.currentIndex()==1 else self.preview
        if refresh or target is not self.last_target:
            if target is self.editor:self.editor.update_preview(self.pix)
            else:target.setPixmap(self.pix)
        self.last_target=target

class SourcesPage(QWidget):
    def __init__(self,core):
        super().__init__();self.core=core
        from nexus_sources import CONFIG
        self.path=core.ROOT/CONFIG;c=read_json(self.path,{}) or {}
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0)
        f=QGroupBox('Game FPS and frame time · PresentMon');fl=QFormLayout(f);l.addWidget(f)
        self.csv=QLineEdit(c.get('frame_csv',''));b=QPushButton('Browse CSV');row=QHBoxLayout();row.addWidget(self.csv,1);row.addWidget(b);fl.addRow('Live capture file',row)
        b.clicked.connect(lambda:self.csv.setText(QFileDialog.getOpenFileName(self,'Choose PresentMon CSV','','CSV files (*.csv)')[0] or self.csv.text()))
        self.exe=QLineEdit(c.get('frame_app',''));self.exe.setPlaceholderText('Example: Wow.exe');fl.addRow('Game executable',self.exe)
        self.frame_status=QLabel();self.frame_status.setWordWrap(True);fl.addRow('Status',self.frame_status)
        link=QLabel('Requires a running external <a href="https://github.com/GameTechDev/PresentMon/releases">PresentMon console capture</a> writing a CSV. The FPS shown is the application present rate, not the LCD transmission rate.');link.setOpenExternalLinks(True);link.setWordWrap(True);fl.addRow(link)
        wf=QGroupBox('Weather · optional internet data');wl=QFormLayout(wf);l.addWidget(wf)
        self.weather=QCheckBox('Fetch weather every 15 minutes');self.weather.setChecked(bool(c.get('weather_enabled')));wl.addRow(self.weather)
        self.lat=QLineEdit(str(c.get('weather_lat','')));self.lon=QLineEdit(str(c.get('weather_lon','')));self.lat.setPlaceholderText('City latitude');self.lon.setPlaceholderText('City longitude')
        wl.addRow('Latitude',self.lat);wl.addRow('Longitude',self.lon)
        self.weather_status=QLabel();self.weather_status.setWordWrap(True);wl.addRow('Status',self.weather_status)
        link=QLabel('Use approximate city coordinates. No location detection. Coordinates are sent to <a href="https://open-meteo.com/">Open-Meteo</a> only when enabled.');link.setWordWrap(True);link.setOpenExternalLinks(True);wl.addRow(link)
        b=QPushButton('Save data sources');b.setObjectName('primary');b.clicked.connect(self.save);l.addWidget(b)
        self.saved=QLabel('Add the new readings from Sensors to any preset. No values are invented when a source is unavailable.');self.saved.setWordWrap(True);l.addWidget(self.saved);l.addStretch()
        timer=QTimer(self);timer.timeout.connect(self.tick);timer.start(1000)
    def save(self):
        from sentinel_runtime import save_config
        try:
            cfg=dict(frame_csv=self.csv.text().strip(),frame_app=self.exe.text().strip(),weather_enabled=self.weather.isChecked(),weather_lat=self.lat.text().strip(),weather_lon=self.lon.text().strip())
            if cfg['weather_enabled']:
                if not -90<=float(cfg['weather_lat'])<=90 or not -180<=float(cfg['weather_lon'])<=180:raise ValueError('Enter valid city coordinates.')
            save_config(self.path,cfg);self.core.launch();self.saved.setText('Data sources saved. See Sensors to use these values.')
        except Exception as e:self.saved.setText('Could not save: '+str(e))
    def tick(self):
        if not self.isVisible() or self.window().isMinimized():return
        for label,file,ttl in [(self.frame_status,'frame-status.json',5),(self.weather_status,'weather-status.json',1200)]:
            data=read_json(self.core.ROOT/file,{}) or {}
            label.setText(data.get('state','Waiting for engine') if time.time()-data.get('updated',0)<ttl else 'Waiting for engine')
