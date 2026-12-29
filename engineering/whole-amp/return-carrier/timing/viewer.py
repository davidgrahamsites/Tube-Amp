"""Build a small offline board view and selection table from named numerical records."""
from pathlib import Path
from hashlib import sha256
import json,sys
import shapely as sh
import copper as c
import capacitors as sourcing

HERE=c.HERE
E=HERE/'evidence'
OUTPUT=E/'viewer.js'
NAMES=('fields.json','centers.json','capacitors.json')
MODELS=('lighter','bare','center','masked','heavier')


def path(net,clip):
    def ring(r):
        return 'M'+' L'.join(f'{x:.4f} {y:.4f}' for x,y in list(r.coords)[:-1])+' Z'
    return ' '.join(' '.join(ring(t) for t in [p.exterior,*p.interiors]) for p in
        sh.get_parts(net.intersection(clip)) if p.geom_type=='Polygon' and p.area>0.)


def plot(field):
    geom,plane,_=c.extract()
    bounds=field['scenes']['fine']['grid']['window_mm']
    clip=sh.box(*bounds)
    assert plane.covers(clip) and all(clip.contains(geom[k]) for k in c.PORTS)
    bits={k:path(geom[k],clip) for k in c.NODES}
    assert all(bits.values())
    raw=c.native.base.geom.prepare(c.native.BOARD,False)
    labels={}
    for ref in ['R3','R4','R5','R6','C4','C5','C6','C7','C8','C9']:
        f=raw.footprint(ref)
        assert f is not None and len(f.pads)==2
        labels[ref]=[[p.x,p.y,p.net.rsplit('/',1)[-1]] for p in f.pads]
    pin,=[p for p in raw.pads() if p.ref=='U1' and str(p.number)=='3']
    assert pin.net.endswith('/LP_IN')
    return dict(paths=bits,pads=labels,input_pin=[pin.x,pin.y],bounds=bounds)


def rows(data,centers):
    options=sourcing.products(data['receipts'])
    assert options==data['records']
    choices=[x for x in options if x['listed'] and x['ref']=='C9']
    choices.sort(key=lambda x:(x['nominal_pF'],x['tolerance_pF'],x['step']))
    out=[]
    for target in centers['table']:
        fb,shunt=target['banks_pF']
        p=min(choices,key=lambda v:(abs(shunt-736.-v['nominal_pF']),v['tolerance_pF'],v['step']))
        required=shunt-p['nominal_pF']
        assert 736-36.8<=required<=736+36.8
        assert 1180.-19.<=fb-18.<=1180.+19.
        out.append(dict(**target,nominal_choice=p['code'],fixed_pair_pF=[fb-18.,required]))
    assert len(out)==9 and len({(i['shunt_pF'],i['low_ohm']) for i in out})==9
    return out,choices


def document():
    files={k:E/k for k in NAMES}
    sources={k:sha256(f.read_bytes()).hexdigest()for k,f in files.items()}
    field,centers,offers=[json.loads(f.read_bytes())for f in files.values()]
    assert all(not (d['release'] or d['hardware_verified'])for d in (field,centers,offers))
    assert centers['source']['fields.json']==sources['fields.json']
    assert field['sources'][c.native.BOARD.name]==c.native.sha(c.native.BOARD)
    assert offers['sources']['capacitors.py']==c.native.sha(HERE/'capacitors.py')
    selection,stock=rows(offers,centers)
    for rec in stock:
        src=offers['receipts'][rec['id']]
        rec['min_units']=src['product']['minBuyNumber']
        rec['total']=src['total']
        rec['link']=src['url']
    return dict(plot=plot(field),area=field['area_mm2'],sources=sources,ports=list(c.PORTS),
       matrices={k:field['branches_pF'][k]for k in MODELS},table=selection,stock=stock,
       references={k:offers['receipts'][entry[0]]['url']for k,entry in sourcing.BASE.items()},
       release=False,operation_authorized=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    result=document()
    text='window.TimingEvidence='+json.dumps(result,allow_nan=False,ensure_ascii=False,separators=(',',':'))+';\n'
    if '--check' not in sys.argv:OUTPUT.write_text(text)
    assert OUTPUT.read_text()==text
    print('viewer.py verified',len(result['table']),len(result['stock']),len(result['matrices']),len(text))
