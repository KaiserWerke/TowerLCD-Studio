"""Portable catalog and preview worker tests; no USB or Qt needed."""
import sys,time,threading,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import preset_collections as pc
from presets import CATALOG
from curated_presets import RETIRED
from polish_runtime import filter_catalog,match_text,next_layer,PreviewQueue
import appearance
data={'custom':{'Écran noir':{'mode':'Media','layers':[]}},'favorites':['custom:Écran noir'],'tags':{'custom:Écran noir':['Café noir']},'collections':{'My art':['custom:Écran noir']}}
rows=filter_catalog(data,'All presets')
assert len(rows)==len(CATALOG)+1==346
assert len(set(rows))==len(rows)
assert len(filter_catalog(data,'Curated presets'))==len(CATALOG)-len(RETIRED)
assert filter_catalog(data,'All presets',query='ecran cafe',mode='Media')==[('Écran noir','Media',True)]
assert filter_catalog(data,'All presets',query='my art',style='Custom')==[('Écran noir','Media',True)]
assert filter_catalog(data,'All presets',sort='Favorites first')[0][0]=='Écran noir'
assert all(r[1]=='Dashboard' for r in filter_catalog(data,'All presets',mode='Dashboard'))
assert all(r[1]=='Media + stats' for r in filter_catalog(data,'All presets',mode='Media + stats'))
for group in pc.COLLECTIONS:
    assert filter_catalog(data,group)==pc.entries(data,group)
for name,*_ in CATALOG:
    assert filter_catalog(data,'All presets',query=name)
names=[r[0].casefold() for r in filter_catalog(data,'All presets',sort='Name A–Z')]
assert names==sorted(names)
assert match_text('cpu-temp','CPU temperature') and not match_text('cpu-temp','GPU temperature')
layers=[{'name':'CPU label','kind':'Text'},{'name':'GPU','kind':'Gauge'},{'name':'CPU value','kind':'Value'}];before=copy.deepcopy(layers)
assert next_layer(layers,'cpu',0)==2 and next_layer(layers,'cpu',2)==0 and next_layer(layers,'gauge')==1 and next_layer(layers,'nothing') is None and layers==before
entered=threading.Event();release=threading.Event()
def render(value):
    if value=='hold':entered.set();assert release.wait(5)
    if value=='fail':raise ValueError()
    return value
q=PreviewQueue(render,limit=2)
assert q.submit('old','hold') and entered.wait(3)
assert q.submit('old2','discard') and not q.submit('extra','extra')
gen=q.reset();assert q.submit('new','ok') and not q.submit('new','again')
release.set()
def wait_results(n):
    out=[];deadline=time.monotonic()+4
    while len(out)<n and time.monotonic()<deadline:out+=q.drain();time.sleep(.01)
    return out
assert wait_results(1)==[((gen,'new'),'ok',False)]
assert q.submit('err','fail')
assert wait_results(1)==[((gen,'err'),None,True)]
q.close();assert not q.submit('closed','no')
assert 'font-size:18px' in appearance.stylesheet('QWidget{font-size:14px}', 'Dark',125)
assert '#f5f6f8' in appearance.stylesheet('QWidget{background:#171717}', 'Light',100)
assert '#181b20' in appearance.stylesheet('QWidget{background:#171717}', 'Dark',100)
print('Polish: full catalog, all collections, style/layout/search/sort, layer search, bounded worker cancellation, preview failures and theme scaling passed.')
