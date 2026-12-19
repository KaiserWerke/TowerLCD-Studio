import sys, os, shutil, subprocess, time, webbrowser
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QPixmap,QImage,QDesktopServices,QIcon,QShortcut,QKeySequence
from PySide6.QtWidgets import *
from PIL import Image,ImageOps,ImageEnhance,ImageDraw,ImageFont

from velocity_render import FrameRenderer
from velocity_runtime import MODES
from designer_ui import Designer
from preset_gallery import Gallery
from monitor_ui import Telemetry
from profile_ui import Profiles
from media_pipeline import Preview,DEFAULTS,signature
from ui_utils import ScrollOnlyWheel,PreviewSurface
from display_orientation import ORIENTATIONS,orientation,canvas_size,axis
from sentinel_ui import Diagnostics
from sentinel_runtime import read_json,set_enabled
import refine_runtime as rr
from refine_ui import choose_color,LiveFullscreen,command_palette
import re
import appearance as ui_theme

def gui(core):
    
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TowerLCD.Studio.Obsidian")
    try:
        import psutil
        from sentinel_runtime import safe_json
        safe_json(core.ROOT/'studio-process.json',dict(pid=os.getpid(),created=psutil.Process().create_time()))
    except Exception:pass
    app=QApplication(sys.argv); app.setWindowIcon(QIcon(str(Path(__file__).with_name('TowerLCD.ico')))); app.setStyle('Fusion')
    wheel_guard=ScrollOnlyWheel(app);app.installEventFilter(wheel_guard)
    app.setStyleSheet('''QWidget{background:#171717;color:#f5f5f5;font-family:Segoe UI;font-size:14px}
    QPushButton,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit{background:#303030;border:1px solid #666;border-radius:5px;padding:4px 7px;min-height:22px}
    QPushButton:hover{background:#454545} QPushButton:pressed{background:#555} QPushButton#primary{background:#235bc0;border:1px solid #6595ff;font-weight:600}
    QListWidget{background:#202020;border:0;padding:3px;outline:0} QListWidget::item{padding:5px;border-radius:4px} QListWidget::item:selected{background:#235bc0;color:white}
    QListWidget#navigation::item{padding:10px 8px} QTabWidget::pane{border:0} QSlider::groove:horizontal{height:5px;background:#555} QSlider::handle:horizontal{background:#80aaff;width:15px;margin:-5px 0;border-radius:7px} QSlider{min-height:22px}
    QScrollArea{border:0} QLabel#heading{font-size:23px;font-weight:600} QLabel#muted{color:#c8c8c8} QGroupBox{border:1px solid #484848;border-radius:6px;margin-top:12px;padding-top:8px;font-weight:600} QGroupBox::title{subcontrol-origin:margin;left:9px;padding:0 4px} QGroupBox QWidget{font-weight:400}
    QHeaderView::section{background:#303030;color:#f5f5f5;padding:5px;border:0} QCheckBox{spacing:6px} QSplitter::handle{background:#333333;width:5px} QScrollBar:vertical{background:#202020;width:11px;margin:0} QScrollBar::handle:vertical{background:#666;border-radius:4px;min-height:24px} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0} QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:none}''')
    w=QMainWindow(); w.setWindowIcon(app.windowIcon()); w.setWindowTitle('TowerLCD Studio 1.0.0-beta.1 | Public Beta'); w.resize(1920,1080); w.setMinimumSize(1000,640)
    prefs=rr.workspace(core.ROOT);journal=rr.DraftJournal(core.ROOT);saved_draft=journal.pending();base_style=app.styleSheet()
    current_theme=None
    def refresh_theme(force=False):
        nonlocal current_theme
        theme=ui_theme.resolve_theme(prefs.get('theme','Dark'))
        if force or theme!=current_theme:
            ui_theme.apply(app,base_style,theme,int(prefs.get('scale',100)));current_theme=theme
    def set_scale(value):
        prefs['scale']=max(90,min(125,int(value)));refresh_theme(True)
    def set_theme(value):
        prefs['theme']=value;refresh_theme(True);rr.save_workspace(core.ROOT,prefs)
    set_scale(prefs.get('scale',100))
    theme_timer=QTimer(w);theme_timer.timeout.connect(lambda:refresh_theme() if prefs.get('theme')=='Follow Windows' else None);theme_timer.start(2000)
    if isinstance(prefs.get('window_size'),list) and len(prefs['window_size'])==2:
        screen=app.primaryScreen().availableGeometry();w.resize(max(1000,min(screen.width(),int(prefs['window_size'][0]))),max(640,min(screen.height(),int(prefs['window_size'][1]))))
    from setup_ui import first_run,SetupDialog
    first_run(w,core)
    c=core.load(); c.update(mode=c.get('mode') if c.get('mode') in ('Media','Media + stats','Dashboard') else 'Dashboard'); c.setdefault('media',''); c.setdefault('fps',5); c.setdefault('performance_mode','Adaptive'); c.setdefault('quality',65); c.setdefault('rotation',0); c.setdefault('fit','Fill'); [c.setdefault(k,v) for k,v in DEFAULTS.items()]
    from display_devices import read_target
    from device_workspace import adapted,switch_workspace
    c=adapted(c,read_target(core.ROOT))
    editor_ready=False;editor_syncing=False;last_edit_key=None;last_edit_at=0
    def checkpoint_edit(key,force=False):
        nonlocal last_edit_key,last_edit_at
        if not editor_ready or editor_syncing:return
        now=time.monotonic()
        if force or key!=last_edit_key or now-last_edit_at>.5:designer.checkpoint()
        last_edit_key=key;last_edit_at=now
    def edit_value(key,value):
        if c.get(key)!=value:checkpoint_edit(key);c[key]=value
    library=core.ROOT/'library'; library.mkdir(exist_ok=True); monitor=getattr(core,'StudioMonitor',core.Monitor)(); root=QWidget(); w.setCentralWidget(root); outer=QVBoxLayout(root); outer.setContentsMargins(12,10,12,10); outer.setSpacing(9)
    top=QHBoxLayout(); brand=QLabel(); brand.setPixmap(app.windowIcon().pixmap(32,32)); top.addWidget(brand);nav_toggle=QPushButton('Hide sidebar');top.addWidget(nav_toggle); title=QLabel('TowerLCD Studio'); title.setObjectName('heading'); top.addWidget(title); top.addStretch();palette_button=QPushButton('Commands · Ctrl+K');top.addWidget(palette_button); top.addWidget(QLabel('LCD orientation'));orientation_box=QComboBox();orientation_box.addItems(ORIENTATIONS);orientation_box.setCurrentText(orientation(c));orientation_box.setToolTip('Physical case position. Changes the entire screen, independently of artwork rotation. Apply to LCD to save.');top.addWidget(orientation_box);size_label=QLabel(' × '.join(map(str,canvas_size(c))));top.addWidget(size_label);status=QLabel('Local playback');status.setTextFormat(Qt.PlainText);status.setWordWrap(True);status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);status.setObjectName('muted');outer.addLayout(top)
    body=QSplitter(Qt.Horizontal);body.setChildrenCollapsible(False);outer.addWidget(body,1);nav=QListWidget();nav.setObjectName('navigation');nav.setAccessibleName('Main navigation');nav.setMinimumWidth(135);nav.setMaximumWidth(300);pages=QStackedWidget();body.addWidget(nav);body.addWidget(pages);body.setStretchFactor(0,0);body.setStretchFactor(1,1);body.setSizes([int(prefs.get('sidebar_width',170)),1500])
    def sidebar():
        show=not nav.isHidden()
        if show:
            prefs['sidebar_width']=max(135,nav.width());nav.hide();nav_toggle.setText('Show sidebar')
        else:
            nav.show();nav_toggle.setText('Hide sidebar');body.setSizes([int(prefs.get('sidebar_width',170)),1500])
        prefs['sidebar_hidden']=show
    nav_toggle.clicked.connect(sidebar)
    if prefs.get('sidebar_hidden'):nav.hide();nav_toggle.setText('Show sidebar')
    def page(name,desc,scrollable=True):
        nav.addItem(name);nav.item(nav.count()-1).setToolTip(desc); p=QWidget(); l=QVBoxLayout(p); l.setContentsMargins(10,6,10,8); l.setSpacing(8)
        h=QLabel(name); h.setObjectName('heading'); l.addWidget(h); d=QLabel(desc); d.setWordWrap(True); d.setObjectName('muted'); l.addWidget(d)
        if scrollable:
            scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(p); pages.addWidget(scroll)
        else:pages.addWidget(p)
        return l
    def button(label,fn,layout,primary=False):
        b=QPushButton(label); b.clicked.connect(fn); layout.addWidget(b); b.setObjectName('primary' if primary else ''); return b
    home=page('Home','Control the LCD, playback and automatic profiles from one place.')
    from home_ui import ControlCenter
    def jump(name):
        for i in range(nav.count()):
            if nav.item(i).text()==name:nav.setCurrentRow(i);return
    center=ControlCenter(core,c,monitor,jump);home.addWidget(center,1)
    presets=page('Presets','Browse clocks, dashboards and media overlays. Try a design for five seconds, apply it or customize its layers.',False); lib=page('Media','Visual library · crop, trim and optimize your artwork without overwriting originals.',False)
    def choose(p,checkpoint=True):
        if checkpoint:checkpoint_edit('choose media',True)
        c['media']=str(p);c['mode']='Media + stats' if mode.currentText()=='Dashboard' else mode.currentText();mode.setCurrentText(c['mode']);reset_media();nav.setCurrentRow(3)
    from forge_ui import ForgePage
    def choose_optimized(p):
        checkpoint_edit('optimized media',True);c.update(DEFAULTS);choose(p,False);sync_editor()
    forge=ForgePage(core.ROOT,c,choose,choose_optimized);lib.addWidget(forge,1)
    def imports():
        files,_=QFileDialog.getOpenFileNames(w,'Import artwork','','Media (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.mp4 *.webm *.mov *.mkv)')
        from media_audit import import_asset
        try:
            for f in files:dest=import_asset(library,f)
        except OSError as e:QMessageBox.warning(w,'Import',str(e));return
        forge.refresh()
        if files:choose(dest)
    edit=page('Editor','Live framing preview · Apply to LCD when finished.',False)
    editor_widgets={};editor_spins={}
    toolbar=QHBoxLayout();edit.addLayout(toolbar);toolbar.addWidget(QLabel('Display mode'));mode=QComboBox();mode.addItems(['Media','Media + stats','Dashboard']);mode.setCurrentText(c['mode']);toolbar.addWidget(mode);mode.currentTextChanged.connect(lambda v:edit_value('mode',v));toolbar.addStretch();button('Import media',imports,toolbar)
    filelabel=QLabel();filelabel.setWordWrap(False);filelabel.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed);edit.addWidget(filelabel)
    edit_body=QBoxLayout(QBoxLayout.TopToBottom);edit_body.setSpacing(10);edit.addLayout(edit_body,1);preview=PreviewSurface(minimum=115,preferred=230,maximum=390);edit_body.addWidget(preview,1)
    # Only the settings pane scrolls. The preview, file and global Apply remain visible.
    control_scroll=QScrollArea();control_scroll.setWidgetResizable(True);control_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded);edit_body.addWidget(control_scroll,2);edit.parentWidget().wheel_scroll_target=control_scroll;edit.parentWidget()._wheel_scroll_target=control_scroll
    panel=QWidget();panel_l=QVBoxLayout(panel);panel_l.setContentsMargins(0,0,3,3);panel_l.setSpacing(6);control_scroll.setWidget(panel)
    columns=QHBoxLayout();columns.setSpacing(8);panel_l.addLayout(columns)
    framing=QGroupBox('Framing');fl=QVBoxLayout(framing);fl.setContentsMargins(9,10,9,8);fl.setSpacing(5);columns.addWidget(framing,1)
    appearance=QGroupBox('Appearance & playback');al=QVBoxLayout(appearance);al.setContentsMargins(9,10,9,8);al.setSpacing(5);columns.addWidget(appearance,1)
    def combo(layout,label,key,options):
        row=QHBoxLayout();row.addWidget(QLabel(label));q=QComboBox();q.addItems([str(x) for x in options]);q.setCurrentText(str(c.get(key,options[0])));q.currentTextChanged.connect(lambda v:edit_value(key,int(v) if isinstance(options[0],int) else v));row.addWidget(q,1);layout.addLayout(row);editor_widgets[key]=q
    combo(fl,'Fit','fit',['Fill','Contain','Stretch']);combo(fl,'Artwork rotation','rotation',[0,90,180,270])
    flips=QHBoxLayout();fl.addLayout(flips)
    for key,label,tip in [('media_mirror_x','Flip horizontal','Swap left and right'),('media_mirror_y','Flip vertical','Swap top and bottom')]:
        q=QPushButton();q.setCheckable(True);q.setToolTip(tip);q.setAccessibleName(label)
        q.setStyleSheet('QPushButton:checked{background:#235bc0;border:1px solid #80aaff;color:white;font-weight:600}')
        q.setChecked(bool(c.get(key)));q.setText(label+(' · ON' if q.isChecked() else ' · OFF'))
        def flip_changed(v,k=key,b=q,name=label):
            edit_value(k,v);b.setText(name+(' · ON' if v else ' · OFF'))
        q.toggled.connect(flip_changed);flips.addWidget(q,1);editor_widgets[key]=q
    def slider(layout,label,key,lo,hi,default,unit=''):
        row=QHBoxLayout();label_widget=QLabel(label);label_widget.setMinimumWidth(92);row.addWidget(label_widget);q=QSlider(Qt.Horizontal);q.setRange(lo,hi);q.setValue(int(c.get(key,default)));val=QSpinBox();val.setRange(lo,hi);val.setSuffix(unit);val.setValue(q.value());val.setFixedWidth(84);q.valueChanged.connect(val.setValue);val.valueChanged.connect(q.setValue);q.valueChanged.connect(lambda v:edit_value(key,v));row.addWidget(q,1);row.addWidget(val);layout.addLayout(row);editor_widgets[key]=q;editor_spins[key]=val
    slider(fl,'Zoom','media_zoom',25,300,100,' %');slider(fl,'X offset','media_x',-canvas_size(c)[0],canvas_size(c)[0],0,' px');slider(fl,'Y offset','media_y',-canvas_size(c)[1],canvas_size(c)[1],0,' px')
    combo(al,'Resampling','media_resample',['Pixel','Smooth']);slider(al,'Speed','media_speed',25,200,100,' %')
    matte=QPushButton('Matte color');al.addWidget(matte)
    def update_matte():matte.setText('Matte color · '+c.get('media_matte','#000000'))
    def matte_color():
        from PySide6.QtGui import QColor
        col=choose_color(w,QColor(c.get('media_matte','#000000')))
        if col.isValid():edit_value('media_matte',col.name());update_matte()
    matte.clicked.connect(matte_color);update_matte()
    def sync_editor():
        nonlocal editor_syncing
        editor_syncing=True
        try:
            mode.blockSignals(True);mode.setCurrentText(c.get('mode','Dashboard'));mode.blockSignals(False);update_matte()
            for key,n in zip(('media_x','media_y'),canvas_size(c)):
                for q in (editor_widgets[key],editor_spins[key]):
                    q.blockSignals(True);q.setRange(-n,n);q.setValue(int(c.get(key,0)));q.blockSignals(False)
            for k,q in editor_widgets.items():
                value=c.get(k,DEFAULTS.get(k,q.value() if isinstance(q,QSlider) else None))
                q.blockSignals(True)
                if isinstance(q,QComboBox):q.setCurrentText(str(value))
                elif isinstance(q,(QCheckBox,QPushButton)):
                    q.setChecked(bool(value))
                    if isinstance(q,QPushButton):q.setText(q.accessibleName()+(' · ON' if value else ' · OFF'))
                elif isinstance(q,QSlider):
                    q.setValue(int(value));spin=editor_spins[k];spin.blockSignals(True);spin.setValue(int(value));spin.blockSignals(False)
                q.blockSignals(False)
        finally:editor_syncing=False
    def reset_framing():
        checkpoint_edit('reset framing',True)
        for key in ('fit','rotation','media_zoom','media_x','media_y','media_mirror_x','media_mirror_y','media_resample','media_matte','media_speed'):c[key]=DEFAULTS[key]
        sync_editor()
    button('Reset media settings',reset_framing,fl);fl.addStretch()
    for label,key in [('Brightness','brightness'),('Contrast','contrast'),('Saturation','saturation')]:slider(al,label,key,0,200,100,' %')
    button('Reset colors',lambda:(checkpoint_edit('reset colors',True),c.update(brightness=100,contrast=100,saturation=100),sync_editor()),al);al.addStretch()
    hint=QLabel('Fill crops • Contain preserves proportions • Stretch fills the display. Wheel scrolls only; drag sliders or type values.');hint.setWordWrap(True);hint.setObjectName('muted');panel_l.addWidget(hint);panel_l.addStretch()
    dash=page('Designer','Edit layers, align instruments and customize properties.',False); designer=Designer(c,monitor);editor_ready=True; designer.mode_changed=lambda m:sync_editor(); dash.addWidget(designer,1)
    if isinstance(prefs.get('designer_split'),list) and len(prefs['designer_split'])==3:designer.splitter.setSizes(prefs['designer_split'])
    def editor_undo(redo=False):
        nonlocal last_edit_key
        last_edit_key=None;(designer.forward if redo else designer.back)();sync_editor()
    button('Undo framing',lambda:editor_undo(False),toolbar);button('Redo framing',lambda:editor_undo(True),toolbar)
    def background_color():
        from PySide6.QtGui import QColor
        v=choose_color(w,QColor(c.get('background','#101010')))
        if v.isValid():designer.checkpoint();c['background']=v.name()
    button('Dashboard background color',background_color,dash)
    sensors=page('Sensors','Browse hardware readings and add instruments to your LCD.',False);sensors.addWidget(Telemetry(monitor,designer,c,mode,lambda:nav.setCurrentRow(4)),1)
    cooling=page('Cooling','Fan and pump speeds, reported PWM percentages, and history.',False);cooling.addWidget(Telemetry(monitor,designer,c,mode,lambda:nav.setCurrentRow(4),cooling=True),1)
    button('Open Fan Control project (external utility)',lambda:webbrowser.open('https://getfancontrol.com/'),cooling)
    profiles=page('Profiles','Assign a design to each activity and automatically switch the selected LCD output.');profile_page=Profiles(core.ROOT,c,designer,mode,core.launch,lambda:(sync_editor(),nav.setCurrentRow(3 if c.get('mode')=='Media' else 4)));profiles.addWidget(profile_page,1)
    from nexus_ui import MusicPage,SourcesPage
    music_page=page('Music','Choose a music preset or design your own automatic now-playing screen.',False);music_studio=MusicPage(core,c,monitor);music_page.addWidget(music_studio,1)
    from spectrum_ui import SpectrumPage
    spectrum_page=page('Spectrum','Real-time Windows system-audio instruments.');spectrum_page.addWidget(SpectrumPage(core,c,designer,lambda:nav.setCurrentRow(4)),1)
    sources_page=page('Data sources','Configure optional frame-time and weather inputs.');sources_page.addWidget(SourcesPage(core),1)
    settings=page('Settings','Playback quality, workspace and local tools.')
    workspace_box=QGroupBox('Workspace');ws=QHBoxLayout(workspace_box);settings.addWidget(workspace_box);ws.addWidget(QLabel('Interface scale'));scale=QComboBox();scale.addItems(['90%','100%','110%','115%','125%']);scale.setCurrentText(str(prefs.get('scale',100))+'%');scale.currentTextChanged.connect(lambda v:set_scale(int(v[:-1])));ws.addWidget(scale);ws.addStretch();button('Toggle sidebar',sidebar,ws);button('Reset workspace layout',lambda:(set_scale(100),scale.setCurrentText('100%'),body.setSizes([170,1500]),designer.splitter.setSizes([205,1050,320])),ws)
    theme_box=QGroupBox('Appearance');theme_row=QHBoxLayout(theme_box);settings.addWidget(theme_box);theme_row.addWidget(QLabel('Interface theme'));theme_select=QComboBox();theme_select.addItems(ui_theme.THEMES);theme_select.setCurrentText(prefs.get('theme','Dark'));theme_select.currentTextChanged.connect(set_theme);theme_row.addWidget(theme_select);theme_row.addStretch();theme_row.addWidget(QLabel('Changes Studio only, not the LCD.'))
    perf=QGroupBox('Performance');pl=QVBoxLayout(perf);settings.addWidget(perf)
    combo(pl,'Playback policy','performance_mode',list(MODES))
    perf_hint=QLabel('Adaptive: keeps healthy LCD sessions open across designs; reuses native media JPEGs on repeated loops. Moving media retains its selected FPS; still images and clocks use fewer render checks. Explicit profile FPS values are retained. Gaming saver: low-priority media decoder and 5 FPS cap in Gaming unless explicitly overridden. Compatibility: bypass loop JPEG caching and reopen the LCD when ordinary designs change; redraw at the selected FPS.');perf_hint.setWordWrap(True);perf_hint.setObjectName('muted');pl.addWidget(perf_hint)
    slider(pl,'FPS','fps',2,12,5);slider(pl,'JPEG quality','quality',40,90,65)
    live=QGroupBox('Background engine · performance');ll=QVBoxLayout(live);settings.addWidget(live);metrics=QLabel('Waiting for the playback engine…');metrics.setWordWrap(True);metrics.setMinimumHeight(56);ll.addWidget(metrics)
    totals_label=QLabel('Waiting for resource totals…');totals_label.setWordWrap(True);ll.addWidget(totals_label)
    timing_label=QLabel('Waiting for frame timings…');timing_label.setWordWrap(True);ll.addWidget(timing_label)
    metric_hint=QLabel('Total includes the supervisor, playback worker, tray, Studio and their child processes (including FFmpeg), but excludes external LibreHardwareMonitor. CPU is logical-core percent; RAM is summed working sets, not unique memory. P95 is a rolling sample of playback loop work; overruns are work exceeding the frame budget, not measured game FPS or dropped LCD frames.');metric_hint.setWordWrap(True);metric_hint.setObjectName('muted');ll.addWidget(metric_hint)
    from sensor_provider import provider_mode,helper_path
    from bridge_runtime import bridge_info
    protected_sensor=bridge_info()
    sensor_box=QGroupBox('Hardware monitoring & privacy');sensor_form=QVBoxLayout(sensor_box);settings.addWidget(sensor_box)
    sensor_row=QHBoxLayout();sensor_form.addLayout(sensor_row);sensor_row.addWidget(QLabel('Sensor provider'))
    sensor_select=QComboBox()
    for text,value in [('Integrated (private)','private'),('Legacy local web monitor','legacy'),('Windows metrics only','off')]:sensor_select.addItem(text,value)
    sensor_select.setCurrentIndex(sensor_select.findData(provider_mode(core.ROOT)));sensor_row.addWidget(sensor_select);sensor_row.addStretch()
    sensor_note=QLabel();sensor_note.setWordWrap(True);sensor_form.addWidget(sensor_note)
    def update_sensor_note():
        mode=provider_mode(core.ROOT)
        sensor_note.setText(('Protected administrator sensor reader installed. Starts automatically when needed; no web server or network connection.' if protected_sensor else 'Standard-user reader installed; some CPU sensors may be unavailable. Re-run Setup and approve sensor permissions.' if helper_path() else 'Private reader unavailable. Re-run Setup with integrated monitoring selected.') if mode=='private' else 'Legacy mode reads 127.0.0.1:8085. Restrict the external monitor to localhost and do not allow network access.' if mode=='legacy' else 'Extra hardware readings disabled; basic Windows metrics remain available.')
    def choose_provider(*_):
        mode=sensor_select.currentData();old=provider_mode(core.ROOT)
        if mode=='legacy' and old!='legacy' and QMessageBox.question(w,'Use legacy web monitoring?','This mode requires the separate LibreHardwareMonitor web server. Use loopback only and keep network access blocked. Enable legacy mode?',QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes:
            sensor_select.blockSignals(True);sensor_select.setCurrentIndex(sensor_select.findData(old));sensor_select.blockSignals(False);return
        from sentinel_runtime import atomic_json
        atomic_json(core.ROOT/'sensor-provider.json',{'mode':mode});update_sensor_note()
    sensor_select.currentIndexChanged.connect(choose_provider);update_sensor_note()
    setup_box=QGroupBox('Setup and support');ss=QHBoxLayout(setup_box);settings.addWidget(setup_box);button('Setup assistant',lambda:SetupDialog(w,core).exec(),ss);button('Open logs and settings',lambda:os.startfile(core.ROOT),ss)
    def about_studio():
        from sentinel_runtime import VERSION
        d=QDialog(w);d.setWindowTitle('About TowerLCD Studio');d.resize(650,420);layout=QVBoxLayout(d);heading=QLabel('TowerLCD Studio '+VERSION);heading.setObjectName('heading');layout.addWidget(heading)
        body=QTextBrowser();body.setPlainText('GPL-3.0-or-later • Free open-source project candidate\n\nBuilt around the Thermaltake HID controller from Kraken LCD Studio, with retained credit to ttlcd for protocol validation. Studio design and development are ChatGPT-assisted.\n\nUses FFmpeg / FFprobe, Qt for Python, Python, Pillow, psutil and other open-source components. Optional integrated hardware monitoring uses LibreHardwareMonitor. See the supplied LICENSE and THIRD_PARTY.md for attribution and distribution details.\n\nUnofficial; no affiliation with Thermaltake, Kraken, Spotify or Valve. This source distribution is a pre-release candidate. Standalone third-party binaries require a separate distribution review.');layout.addWidget(body,1)
        def notice(name):
            folders=(Path(sys.executable).parent,Path(__file__).parent) if getattr(sys,'frozen',False) else (Path(__file__).parent,)
            for folder in folders:
                p=folder/name
                if p.is_file():
                    viewer=QDialog(d);viewer.setWindowTitle(name);viewer.resize(740,560);box=QVBoxLayout(viewer);contents=QTextBrowser()
                    contents.setPlainText(p.read_text(encoding='utf-8',errors='replace'));box.addWidget(contents,1);button('Close',viewer.accept,box);viewer.exec();return
            QMessageBox.information(d,'Source package','Read '+name+' in your downloaded source package.')
        r=QHBoxLayout();layout.addLayout(r)
        for name in ('LICENSE','CREDITS.md','THIRD_PARTY.md','PRIVACY.md'):
            button(name,lambda checked=False,n=name:notice(n),r)
        button('Close',d.accept,layout);d.exec()
    button('About & licenses',about_studio,ss);ss.addStretch();settings.addStretch()
    def refresh_metrics():
        if not live.isVisible() or w.isMinimized():return
        from sentinel_ui import status_data
        guard,_=status_data(core.ROOT)
        t=read_json(core.ROOT/'process-totals.json',{}) or {}
        valid=guard and t.get('supervisor_pid')==guard.get('pid') and 0<=time.time()-t.get('updated',0)<12
        cpu=t.get('cpu_pct');mem=t.get('rss_mb')
        totals_label.setText(f"All TowerLCD processes: {cpu if cpu is not None else '—'}% CPU · {mem if mem is not None else '—'} MB RAM · {t.get('processes',0)} processes · FFmpeg {t.get('ffmpeg_rss_mb',0)} MB" if valid else 'Waiting for current process totals…')
        try:
            import json
            p=json.loads((core.ROOT/'performance.json').read_text(encoding='utf-8'))
            if time.time()-p.get('updated',0)>8:raise ValueError('stale')
            cpu=p.get('engine_cpu');ram=p.get('engine_rss_mb')
            if p.get('timing_samples'):
                timing_label.setText(f"P95 work {p.get('work_p95_ms',0):.1f} ms · decode {p.get('decode_p95_ms',0):.1f} ms · render {p.get('render_p95_ms',0):.1f} ms · encode / output / mirror {p.get('usb_p95_ms',0):.1f} ms\nFrame-budget overruns: {p.get('deadline_overruns',0)} of {p.get('frame_loops',0)} loops (current playback session)")
            else:timing_label.setText('No active frame timing sample.')
            metrics.setText(f"{p.get('status','')}  •  {p.get('profile','')}  •  {p.get('policy','')}  |  Target {p.get('target_fps',0)} FPS\n"
                            f"Render {p.get('render_fps',0):.1f}/s   ·   Output {p.get('usb_fps',0):.1f}/s   ·   Reused {p.get('reused_fps',0):.1f}/s\n"
                            f"Engine CPU: {str(cpu)+'%' if cpu is not None else '—'}   ·   RAM: {str(ram)+' MB' if ram is not None else '—'}   ·   Media cache: {p.get('cached_media_mb',0):.1f} MB\n"
                            f"Native JPEG loop cache: {p.get('native_jpeg_cache_mb',0):.1f} MB · {p.get('native_jpeg_cache_hits',0)} encoding reuses")
        except (OSError,ValueError,TypeError):metrics.setText('No recent engine report. Apply a layout to start playback.');timing_label.setText('No current frame timing report.')
    metrics_timer=QTimer(w);metrics_timer.timeout.connect(refresh_metrics);metrics_timer.start(1000)
    recovery_reload=False
    def close_after_recovery():
        nonlocal recovery_reload
        recovery_reload=True;save_timer.stop();w.close()
    diag=page('Diagnostics','Playback health, recovery, output acknowledgements and saved configuration backups.');diag.addWidget(Diagnostics(core.ROOT,core.launch,reload_close=close_after_recovery),1)
    def apply():
        if c['mode']!='Dashboard' and not Path(c['media']).is_file(): QMessageBox.warning(w,'Media required','Import artwork first.'); return
        if c.get('playlist_enabled') and not c.get('playlist'):
            QMessageBox.information(w,'Playlist','Add a slide first or turn off the slideshow in Playlist.');return
        gallery.cancel_trial();c['enabled']=True;core.save(c);journal.commit(c);
        from home_runtime import record_recent
        record_recent(core.ROOT,c);core.launch();
        from assurance_runtime import safe_state
        status.setText('Saved · Exit safe mode to display' if safe_state(core.ROOT)['active'] else 'Slideshow saved • activity profiles take priority' if c.get('playlist_enabled') else 'Manual layout saved • automatic profiles may override it')
    from playlist_ui import PlaylistEditor
    slides=page('Playlist','Rotate through saved designs. Gaming, Cinema, Photo editing and Idle profiles take priority.',False)
    playlist_editor=PlaylistEditor(c,apply,designer,lambda:(sync_editor(),nav.setCurrentRow(3 if c['mode']=='Media' else 4)));slides.addWidget(playlist_editor,1)
    from device_ui import DevicesPage
    devices=page('Devices','Choose a real display or run Studio without any LCD connected.');devices.addWidget(DevicesPage(core,lambda screen:full_live(screen),lambda target,policy:switch_device(target,policy),lambda screen,target:open_auxiliary(screen,target)),1)
    def select_preset(m,customize):
        c['mode']=m;sync_editor()
        if customize: nav.setCurrentRow(4)
    gallery=Gallery(core.ROOT,designer,c,select_preset,apply,core.launch); presets.addWidget(gallery,1)
    designer.save_preset_requested.connect(gallery.save_as_new);button('Save as new preset',gallery.save_as_new,toolbar,True)
    def home_install(d):
        from display_orientation import install_design
        designer.checkpoint();install_design(c,d);designer.refresh(0);sync_editor();journal.commit(c)
    center.bind(gallery,profile_page,music_studio,playlist_editor,lambda:(sync_editor(),journal.accept_external(c,('fps',))),home_install)
    def stop_playback():
        try:gallery.cancel_trial();set_enabled(core.ROOT,False);status.setText('Playback stopped')
        except Exception as e:QMessageBox.warning(w,'Playback',str(e))
    bottom=QHBoxLayout(); outer.addLayout(bottom); stop_btn=button('Stop playback',stop_playback,bottom);bottom.addWidget(status,1);draft_status=QLabel('');draft_status.setObjectName('muted');draft_status.setToolTip('The draft is local to Studio. Apply to LCD saves it as the manual display; automatic profiles may take priority.');bottom.addWidget(draft_status); apply_btn=button('Apply to LCD',apply,bottom,True)
    decoder=Preview();pending_key=None;pending_since=0;preview_renderer=FrameRenderer();last_pix=None;last_target=None;preview_active=False;music_context={};music_poll=0;audio_context={};audio_poll=0
    def reset_media():
        nonlocal pending_key,pending_since
        pending_key=None;pending_since=0;decoder.close()
    def update_orientation(o):
        nonlocal preview_renderer,last_pix,last_target
        designer.change_orientation(o);W,H=canvas_size(c);size_label.setText(f'{W} × {H}');portrait=H>W
        edit_body.setDirection(QBoxLayout.LeftToRight if portrait else QBoxLayout.TopToBottom);preview.preferred=340 if portrait else 230;preview.setMaximumWidth(480 if portrait else 16777215);preview.setMaximumHeight(850 if portrait else 390);preview.updateGeometry()
        sync_editor();reset_media();preview_renderer=FrameRenderer();last_pix=None;last_target=None;gallery.refresh();status.setText('Orientation changed • Apply to LCD to save')
    orientation_box.currentTextChanged.connect(update_orientation)
    if axis(c)=='Portrait':update_orientation(orientation(c))
    def switch_device(target,policy):
        nonlocal preview_renderer,last_pix,last_target,last_edit_key
        if c.get('mode') not in ('Dashboard','Media','Media + stats'):c['mode']='Dashboard'
        # Stash only the editor draft; saved playback is never replaced by an unapplied edit.
        gallery.cancel_trial()
        saved,draft=switch_workspace(core.ROOT,target,c,policy)
        has_draft=rr.fingerprint(rr.editor_state(saved))!=rr.fingerprint(rr.editor_state(draft))
        # Retain list identity for the existing Designer and Playlist widgets.
        layers=designer.layers;slides=playlist_editor.slides
        import copy
        layers[:]=copy.deepcopy(draft.get('layers',[]));slides[:]=copy.deepcopy(draft.get('playlist',[]))
        c.clear();c.update(copy.deepcopy(draft));c['layers']=layers;c['playlist']=slides
        c.setdefault('mode','Dashboard');c.setdefault('media','');c.setdefault('fps',5);c.setdefault('quality',65);c.setdefault('performance_mode','Adaptive')
        for k,v in DEFAULTS.items():c.setdefault(k,v)
        journal.commit(saved)
        designer.undo.clear();designer.redo.clear();designer.scope=[];designer.solo.clear();designer.solo_button.setText('Solo preview');designer.canvas.im=None;designer.canvas.set_zoom(designer.canvas.zoom);designer.refresh(0)
        orientation_box.blockSignals(True);orientation_box.setCurrentText(orientation(c));orientation_box.blockSignals(False)
        for q,value in ((playlist_editor.active,bool(c.get('playlist_enabled'))),(playlist_editor.transition,c.get('slide_transition','Crossfade')),(playlist_editor.fade,c.get('slide_fade',.8))):
            q.blockSignals(True)
            if isinstance(q,QCheckBox):q.setChecked(value)
            elif isinstance(q,QComboBox):q.setCurrentText(value)
            else:q.setValue(value)
            q.blockSignals(False)
        playlist_editor.refresh(0);music_studio.reload_workspace();last_edit_key=None
        update_orientation(orientation(c));center.status_cache=None;center.revert()
        if has_draft:journal.poll(c)
        else:journal.commit(c)
        status.setText('Display workspace loaded · Apply to save any editor draft');core.launch()
    def tick():
        nonlocal pending_key,pending_since,preview_renderer,last_pix,last_target,preview_active,music_context,music_poll,audio_context,audio_poll
        try:
            gallery.resume_previews();minimized=w.isMinimized();current=nav.currentItem().text() if nav.currentItem() else '';monitor.set_active(bool(auxiliary_windows) or (not minimized and current in ('Home','Editor','Designer','Sensors','Cooling','Music','Diagnostics')))
            target=None if minimized else (preview if preview.isVisible() else designer if designer.isVisible() else None)
            interval=83 if target is not None else 500 if minimized else 250
            if timer.interval()!=interval:timer.setInterval(interval)
            if target is None:
                if preview_active:
                    decoder.close();pending_key=None;pending_since=0;preview_active=False;last_target=None
                    # Drop cached pixels/layers as well as the decoder's media cache.
                    preview_renderer=FrameRenderer();last_pix=None
                return
            preview_active=True
            p=c['media'];now=time.monotonic();key=signature(c) if p and c.get('mode')!='Dashboard' else None
            if key!=pending_key:
                pending_key=key;pending_since=now
                # Avoid showing a stale frame from a previous asset while waiting.
                if decoder.key!=key:decoder.close(release_cache=False)
            if now-pending_since>=.18:decoder.update(c,key)
            if target is preview:
                text=Path(p).name if p else 'No media selected'
                if decoder.error:text+=' — '+decoder.error
                if filelabel.text()!=text:filelabel.setText(text);filelabel.setToolTip((p or text)+('\n'+decoder.error if decoder.error else ''))
            adaptive=c.get('performance_mode','Adaptive')!='Compatibility'
            if preview_renderer.adaptive!=adaptive:preview_renderer=FrameRenderer(adaptive=adaptive)
            readings,history,units=monitor.snapshot
            raw=decoder.raw if c.get('mode')!='Dashboard' else None
            if now>=music_poll:
                from nexus_ui import status_track
                music_context=status_track(core.ROOT);music_poll=now+.5
            from music_widgets import KINDS
            from nexus_music import SAMPLE
            has_music=any(l.get('kind') in KINDS for l in c.get('layers',[]))
            demo=has_music and music_context.get('state')!='Playing'
            from spectrum import needs_audio,read_status,preview_request
            cfg=designer.preview_config() if target is designer else c
            if needs_audio(cfg):
                preview_request(core.ROOT)
                if now>=audio_poll:audio_context=read_status(core.ROOT);audio_poll=now+.15
            else:audio_context={}
            if target is designer:
                designer.audio_context=audio_context;designer.music_track=SAMPLE if demo else music_context;designer.preview_raw=raw
                designer.foot.setText(f'{canvas_size(c)[0]} × {canvas_size(c)[1]} · drag layers or resize using the corner handle'+(' · music preview uses sample when idle' if demo else ''))
            im,changed=preview_renderer.update(raw,cfg,readings,history,units,music=SAMPLE if demo else music_context,audio=audio_context)
            if changed or last_pix is None:
                last_pix=QPixmap.fromImage(QImage(preview_renderer.pixels,im.width,im.height,im.width*3,QImage.Format_RGB888).copy())
            if changed or target is not last_target:
                if target is designer:designer.update_preview(last_pix)
                else:target.setPixmap(last_pix)
            last_target=target
        except Exception as e:status.setText('Preview: '+str(e))
    live_windows=[];auxiliary_windows=[]
    def open_auxiliary(screen,target):
        from auxiliary_ui import AuxiliaryDisplay
        if len(auxiliary_windows)>=2:raise ValueError('Close an independent display before opening another (maximum two).')
        if any(d.screen_name==screen.name() for d in auxiliary_windows):raise ValueError('Close the existing independent output on this monitor first.')
        d=AuxiliaryDisplay(w,core.ROOT,target,monitor,screen);auxiliary_windows.append(d)
        d.finished.connect(lambda *_:auxiliary_windows.remove(d) if d in auxiliary_windows else None);d.showFullScreen()
    def full_live(screen=None):
        d=LiveFullscreen(w,core.ROOT)
        if screen is None:d.showFullScreen();d.exec();return
        d.setAttribute(Qt.WA_DeleteOnClose);d.winId();d.windowHandle().setScreen(screen);d.setGeometry(screen.geometry());live_windows.append(d)
        d.finished.connect(lambda *_:live_windows.remove(d) if d in live_windows else None);d.showFullScreen()
    def search_page():
        if gallery.isVisible():gallery.search.setFocus();gallery.search.selectAll()
        elif designer.isVisible():designer.property_search.setFocus();designer.property_search.selectAll()
    def workspace_help():
        dialog=QDialog(w);dialog.setWindowTitle('Workspace guide');dialog.resize(650,440);layout=QVBoxLayout(dialog)
        browser=QTextBrowser();browser.setPlainText('Home: check the actual LCD output, change playback and reconnect.\n\nPresets: sample previews use illustrative readings. Try on LCD temporarily displays a preset for five seconds; Customize opens a local draft; Apply saves the manual display. Automatic profiles may take priority.\n\nEditor / Designer: use Editor to frame media. Save as new preset stores the draft under Presets → My presets without changing the current LCD output. Select layers in Designer and search its property controls. Ctrl-click selects multiple layers. Shift-resize preserves proportions; Alt disables snapping.\n\nProfiles: choose layouts per activity or application. Edit priorities to control which rules win.\n\nDiagnostics: view sensor and USB status, repair startup, restore backups or exit safe mode.\n\nShortcuts: Ctrl+K — commands; Ctrl+F — search presets or properties; F11 — live LCD preview; Ctrl+Enter — apply from Editor or Designer; Ctrl+Shift+S — save as new preset; F1 — this guide.');layout.addWidget(browser,1);done=QPushButton('Close');done.clicked.connect(dialog.accept);layout.addWidget(done);dialog.exec()
    def run_palette():
        commands=[('Open '+nav.item(i).text(),lambda n=nav.item(i).text():jump(n)) for i in range(nav.count())]
        commands += [('Workspace guide · F1',workspace_help),('Search current workspace · Ctrl+F',search_page),('Full-screen live LCD preview · F11',full_live),('Toggle sidebar',sidebar),('Apply current manual design · Ctrl+Enter',apply),('Save as new preset · Ctrl+Shift+S',gallery.save_as_new),('Reconnect LCD',center.reconnect),('Pause or resume LCD',center.toggle_play),('Undo design edit',lambda:(jump('Designer'),editor_undo(False))),('Redo design edit',lambda:(jump('Designer'),editor_undo(True)))]
        command_palette(w,commands)
    palette_button.clicked.connect(run_palette);button('Live LCD · F11',lambda:full_live(),top)
    for sequence,fn in [('Ctrl+K',run_palette),('Ctrl+F',search_page),('F1',workspace_help),('F11',full_live),('Ctrl+Enter',lambda:apply() if pages.currentIndex() in (3,4) else None),('Ctrl+Shift+S',lambda:gallery.save_as_new() if pages.currentIndex() in (3,4) else None)]:
        sh=QShortcut(QKeySequence(sequence),w);sh.setContext(Qt.WindowShortcut);sh.activated.connect(fn)
    # Widget-level Designer shortcuts remain local; editor framing shortcuts use the same history.
    for sequence,redo in [('Ctrl+Z',False),('Ctrl+Y',True),('Ctrl+Shift+Z',True)]:
        sh=QShortcut(QKeySequence(sequence),edit.parentWidget());sh.setContext(Qt.WidgetWithChildrenShortcut);sh.activated.connect(lambda r=redo:editor_undo(r))
    def persist():
        if recovery_reload:return
        journal.poll(c)
        if not nav.isHidden():prefs['sidebar_width']=max(135,nav.width())
        prefs.update(window_size=[w.normalGeometry().width(),w.normalGeometry().height()],maximized=w.isMaximized(),designer_split=designer.splitter.sizes())
        rr.save_workspace(core.ROOT,prefs)
    def recover_draft():
        if not saved_draft:return
        if QMessageBox.question(w,'Recover unsaved design','An unapplied editor draft was saved before the last close. Restore it in Designer? It will not be transmitted until you Apply. Choose No to discard the recovered draft.')==QMessageBox.Yes:
            designer.checkpoint();rr.restore_editor(c,saved_draft);designer.refresh(0);orientation_box.blockSignals(True);orientation_box.setCurrentText(orientation(c));orientation_box.blockSignals(False);update_orientation(orientation(c));sync_editor();jump('Designer');status.setText('Recovered draft · Apply to LCD when ready')
        else:journal.commit(c)
    show_token=(read_json(core.ROOT/'show-studio.json',{}) or {}).get('request')
    def show_requested():
        nonlocal show_token
        token=(read_json(core.ROOT/'show-studio.json',{}) or {}).get('request')
        if token and token!=show_token:
            show_token=token
            if w.isMinimized():w.showMaximized()
            w.raise_();w.activateWindow()
    show_timer=QTimer(w);show_timer.timeout.connect(show_requested);show_timer.start(1000)
    def poll_draft():
        ok=journal.poll(c);dirty=rr.fingerprint(rr.editor_state(c))!=journal.baseline
        label=('Design draft backed up · not applied' if dirty else 'No unapplied design changes') if ok else 'Draft backup unavailable'
        if draft_status.text()!=label:draft_status.setText(label)
    timer=QTimer(w);timer.timeout.connect(tick);timer.start(83);nav.currentRowChanged.connect(pages.setCurrentIndex);nav.currentRowChanged.connect(lambda i:(sync_editor(),stop_btn.setVisible(i!=0),apply_btn.setVisible(i!=0)));nav.setCurrentRow(0);app.aboutToQuit.connect(lambda:[d.stop.set() for d in auxiliary_windows]);app.aboutToQuit.connect(monitor.close);app.aboutToQuit.connect(decoder.close);app.aboutToQuit.connect(forge.close);app.aboutToQuit.connect(gallery.close_previews);journal.start(c);poll_draft();save_timer=QTimer(w);save_timer.timeout.connect(poll_draft);save_timer.start(2000);app.aboutToQuit.connect(persist);w.showMaximized() if prefs.get('maximized',True) else w.show();core.launch();QTimer.singleShot(0,recover_draft)
    if core.CONFIG.exists() and read_json(core.CONFIG) is None:
        QMessageBox.warning(w,'Settings need recovery','The saved settings file is invalid. Studio loaded an available backup for review without overwriting it. Open Diagnostics to restore a snapshot, or Apply a valid design.')
    app.exec()
