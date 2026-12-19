"""Local preset creation, persistence and reloading without applying to the LCD."""
import copy,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from designer_render import layer
from display_orientation import DEFAULT,ORIENTATIONS,switch,install_design,variant
from sentinel_runtime import save_config,read_json
from preset_index import new_preset,suggested_name,design_for
from preset_collections import entries

with tempfile.TemporaryDirectory() as td:
    root=Path(td);asset=root/'original.gif';asset.write_bytes(b'sample media reference')
    c={'mode':'Media + stats','media':str(asset),'background':'#123456',
       'layers':[layer('Text',text='My modified design',x=13,y=9)],
       'layout_axis':'Landscape','layout_resolution':[480,128],
       'lcd_orientation':DEFAULT,'display_size':[480,128],
       'media_mirror_x':True,'media_zoom':145,'media_x':17,
       'music_background_role':'Accent','music_accent':'Artwork',
       'designer_guides':{'Landscape':{'x':[15],'y':[]}},
       'preset_name':'Minimal OLED','preset_key':'built:Minimal OLED',
       'enabled':True,'fps':10,'playlist_enabled':True}
    c['axis_variants']={'Landscape':variant(c)}
    switch(c,ORIENTATIONS[1]);c['layers'][0]['text']='Portrait custom';c['media_x']=4
    original=copy.deepcopy(c)
    library={'custom':{'Existing':{'mode':'Dashboard','layers':[]}},
             'favorites':['custom:Existing'],'versions':{'Existing':[{'saved':1,'design':{}}]}}
    previous=copy.deepcopy(library)
    assert suggested_name(c,library)=='Minimal OLED copy'
    for bad in ('','Existing','  existing  ','minimal oled','a\nb','x'*121):
        try:new_preset(library,bad,c)
        except ValueError:pass
        else:raise AssertionError('Invalid or duplicate name accepted')
    assert library==previous and c==original
    name,updated=new_preset(library,'  My Personalized Layout  ',c)
    assert name=='My Personalized Layout' and library==previous and c==original
    assert updated['custom']['Existing']==previous['custom']['Existing']
    assert updated['versions']==previous['versions'] and updated['favorites']==previous['favorites']
    d=updated['custom'][name]
    assert d['mode']=='Media + stats' and d['media']==str(asset)
    assert d['layers'][0]['text']=='Portrait custom'
    assert d['media_mirror_x'] and d['media_zoom']==145 and d['media_x']==4
    assert d['axis_variants']['Landscape']['layers'][0]['text']=='My modified design'
    assert d['axis_variants']['Portrait']['layers']==d['layers']
    assert not {'enabled','fps','playlist_enabled','lcd_orientation','display_size','preset_key','preset_name'}&d.keys()
    # The saved design remains independent of subsequent editing.
    c['layers'][0]['text']='Unsaved edit';assert d['layers'][0]['text']=='Portrait custom'
    p=root/'presets-v06.json';save_config(p,updated);saved=read_json(p,{})
    assert (name,'Media + stats',True) in entries(saved,'My presets')
    assert (name,'Media + stats',True) in entries(saved,'All presets')
    config={'layers':[],'lcd_orientation':ORIENTATIONS[1],'display_size':[480,128],'enabled':False,'fps':5}
    install_design(config,design_for('custom:'+name,saved))
    assert config['layers']==saved['custom'][name]['layers'] and config['media_x']==4 and config['media']==str(asset)
    assert config['enabled'] is False and config['fps']==5
    switch(config,DEFAULT)
    assert config['layers'][0]['text']=='My modified design' and config['media_x']==17
    assert config['media_mirror_x'] and config['media_zoom']==145
    assert not (root/'settings.json').exists()
    assert suggested_name({'preset_name':name},saved)==name+' copy'
    for mode in ('Dashboard','Media'):
        _,u=new_preset(saved,mode+' personal',dict(c,mode=mode))
        entry=u['custom'][mode+' personal']
        assert entry['mode']==mode and ('media' in entry)==(mode=='Media')
print('New custom preset: unique names, safe copy, orientation variants, media framing, persistence, no playback changes.')
