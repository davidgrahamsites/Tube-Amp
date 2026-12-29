"""Build chip packages from the drawing schedule. Group by dimensions and end wrap."""
import json,collections
from pathlib import Path
DRAW=Path(__file__).resolve().parent.parent/'drawings'
def sizes():return json.loads((DRAW/'chip_sizes.json').read_bytes())
def describe(v):
    spec=v['spec']
    l,w,h=[spec[k][0]for k in 'LWT']
    wrap=spec.get('B',spec.get('B2',[.35 if l<=2 else .45]))[0]
    return l,w,h,wrap

def name(row):
    return ('Film_R_'if row['kind']=='res'else'Ceramic_C_')+'_'.join(str(round(q*1000))for q in describe(row))
def selected(row):
    return row.get('upgrade',False)
def binding():
    rows=sizes()
    return {k:name(r) for k,r in rows.items() if selected(r)}
def profiles():
    opts={}
    for pn,row in sizes().items():
        if not selected(row):continue
        key=name(row)
        x,y,z,b=describe(row)
        if key not in opts:
            opts[key]=dict(x=x,y=y,z=z,lead=b,pitch=0,stand=0,source=[],step=key+'.step',
                       basis='nominal',style='thickfilm'if row['kind']=='res'else'mlcc',
                       fit='seat',note='Use the part drawing for the nominal body. Treat the wrap and finish as a model. Check the solder fillet separately.')
        if row.get('basis')=='family':opts[key]['basis']='family'
        opts[key]['source'].append('chip/'+pn)
    return opts
def documents():
    archive=json.loads((DRAW/'receipts.json').read_text())
    docs={}
    for k,v in sizes().items():
        if not selected(v):continue
        part=archive[v['source']].copy()
        if v.get('link'):part=dict(url=v['link'],mode='Manufacturer dimensions')
        if v.get('page') and 'url'in part:part['url']=part['url'].split('#')[0]+'#page='+str(v['page'])
        docs['chip/'+k]=part
    return docs

def build(p):
    from solids import box
    import math
    w=p.d;x=p.x;y=p.y;h=p.z
    assert len(p.pins)==2 and 0<w<x/2
    for n,lx,ly in p.pins:
        assert abs(ly)<1e-4 and abs(lx)>0
        p.put(box(math.copysign((x-w)/2,lx),0,0,w,y,h,.025),'tin','pin'+n)
    if p.style=='mlcc':
        p.put(box(0,0,.019,x-2*w,y-.028,h-.038,.016),'cotton')
    else:
        p.put(box(0,0,.018,x-2*w,y-.022,h-.088,.016),'ceramic')
        p.put(box(0,0,h-.07,x-2*w,y-.03,.06,.017),'graphite')
