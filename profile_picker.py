"""Local preset and artwork pickers; selecting a profile never edits the main design."""
import copy
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage,QPixmap
from PySide6.QtWidgets import *
from preset_gallery import thumbnail
from display_orientation import DEFAULT,projected,canvas_size
from presets import CATALOG,OVERLAYS,ATELIER_CATEGORIES,LEGACY_NAMES,CLOCKS,CLOCK_OVERLAYS,build
from profile_rules import read_json
from curated_presets import visible_builtins, RETIRED
from preset_index import matches,usage
import preset_collections as pc
from spectrum_presets import NAMES as SPECTRUM_NAMES,preset_design as spectrum_design
from atelier2_presets import NAMES as ATELIER2_NAMES,design as atelier2_design

MEDIA_EXT={'.png','.jpg','.jpeg','.gif','.webp','.bmp','.mp4','.webm','.mov','.mkv','.avi','.m4v'}

def pick_art(parent,root,current=''):
    paths=[p for p in sorted((root/'library').glob('*')) if p.is_file() and p.suffix.lower() in MEDIA_EXT]
    if current and Path(current).is_file() and Path(current) not in paths:paths.insert(0,Path(current))
    d=QDialog(parent);d.setWindowTitle('Choose profile artwork');d.resize(680,540);v=QVBoxLayout(d);v.addWidget(QLabel('Choose artwork from your media library, or browse for a local file.'))
    listing=QListWidget();v.addWidget(listing,1)
    for p in paths:
        i=QListWidgetItem(p.name);i.setToolTip(str(p));i.setData(Qt.UserRole,str(p));listing.addItem(i)
    result=[''];buttons=QHBoxLayout();v.addLayout(buttons)
    def chosen():
        if listing.currentItem():result[0]=listing.currentItem().data(Qt.UserRole);d.accept()
    def browse():
        path,_=QFileDialog.getOpenFileName(d,'Choose media',str(root/'library'),'Media (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.mp4 *.webm *.mov *.mkv *.avi *.m4v)')
        if path:result[0]=path;d.accept()
    for text,fn in [('Browse files…',browse),('Use selected artwork',chosen),('Cancel',d.reject)]:
        b=QPushButton(text);buttons.addWidget(b);b.clicked.connect(fn)
    listing.itemDoubleClicked.connect(lambda _:chosen())
    if paths:listing.setCurrentRow(0)
    return result[0] if d.exec()==QDialog.Accepted else ''

def pick_preset(parent,root,lcd_orientation=DEFAULT,display_size=(480,128),layout_policy="Responsive"):
    data=read_json(root/'presets-v06.json',{});custom=data.get('custom',{});favorites=set(data.get('favorites',[]));items=[]
    d=QDialog(parent);d.setWindowTitle('Choose a profile preset');d.resize(960,690);v=QVBoxLayout(d);r=QHBoxLayout();v.addLayout(r);search=QLineEdit();search.setPlaceholderText('Search selected collection');r.addWidget(search,1);collection=QComboBox();collection.addItems(pc.COLLECTIONS);collection.addItems(['Collection: '+n for n in sorted(data.get('collections',{}))]);collection.setCurrentText('Curated presets');r.addWidget(collection)
    body=QHBoxLayout();v.addLayout(body,1);listing=QListWidget();body.addWidget(listing,1);right=QVBoxLayout();body.addLayout(right,1);name_label=QLabel();name_label.setWordWrap(True);right.addWidget(name_label);preview=QLabel();preview.setAlignment(Qt.AlignCenter);preview.setMinimumSize(380,110);right.addWidget(preview);background=QCheckBox('Use dashboard over background artwork');right.addWidget(background);hint=QLabel('Media overlays require an image, GIF or video. The preview uses demonstration readings and a sample time.');hint.setWordWrap(True);right.addWidget(hint);right.addStretch();buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(buttons);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject)
    selected=[None]
    def update():
        item=listing.currentItem();selected[0]=None;preview.clear();buttons.button(QDialogButtonBox.Ok).setEnabled(bool(item))
        if not item:name_label.setText('No matching presets');background.setEnabled(False);return
        name,mode,is_custom=item.data(Qt.UserRole)
        if is_custom:design=copy.deepcopy(custom[name])
        else:
            bg,layers=build(name);design=atelier2_design(name) if name in ATELIER2_NAMES else spectrum_design(name) if name in SPECTRUM_NAMES else dict(background=bg,layers=layers,layout_axis='Landscape')
        background.setEnabled(mode=='Dashboard');effective='Media + stats' if mode=='Dashboard' and background.isChecked() else mode
        selected[0]={**design,'preset_name':name,'mode':effective};view=projected({**selected[0],'lcd_orientation':lcd_orientation,'display_size':display_size,'layout_policy':layout_policy});name_label.setText(name+' · '+effective)
        if effective=='Media':preview.setText('Media-only preset')
        else:
            im=thumbnail(view.get("background","#101010"),view["layers"],effective,lcd_orientation,display_size);pix=QPixmap.fromImage(QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy());preview.setPixmap(pix.scaled(450,min(390,max(120,round(450*im.height/im.width))),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def refresh(*_):
        listing.clear();q=search.text().casefold();col=collection.currentText()
        for name,mode,isc in pc.entries(data,col,usage(root)):
            key=('custom:' if isc else 'built:')+name
            if not matches(name,key,data,q):continue
            item=QListWidgetItem(name+('  [Custom]' if isc else ''));item.setData(Qt.UserRole,(name,mode,isc));listing.addItem(item)
        if listing.count():listing.setCurrentRow(0)
        else:update()
    search.textChanged.connect(refresh);collection.currentTextChanged.connect(refresh);listing.currentItemChanged.connect(lambda *_:update());background.toggled.connect(lambda _:update());listing.itemDoubleClicked.connect(lambda _:d.accept());refresh()
    return selected[0] if d.exec()==QDialog.Accepted else None
