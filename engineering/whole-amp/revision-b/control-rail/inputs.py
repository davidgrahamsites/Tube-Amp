"""Read the assigned carrier, supply paths, current ledgers and manufacturer-code receipt."""
from pathlib import Path
from hashlib import sha256
import sys
import json

D=Path(__file__).resolve().parent
R=D.parent
W=R.parent
C=W/'return-carrier/revision-c'
Z=C/'analysis/evidence'
HI=W/'return-carrier/high-rail/evidence/matched-c.json'
P=R/'rail-drive'
CASES=R/'evidence/fitted-switching.json'
LOG=W.parent/'scope-link/evidence/2026-12-23-usb/readings.jsonl'
sys.path.insert(1,str(R/'rules'))
import metal
CACHE=Path.home()/'Library/Caches/RenegadeEngineering/current/model/fitted-drive'
sys.path.insert(1,str(R/'control-bounds'))
import receipt as prior


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    with p.open('rb') as f:
        h=sha256()
        for b in iter(lambda:f.read(65536),b''):
            h.update(b)
    return h.hexdigest()


def path(net,foil):
    return Z/f'rail-{net}-{foil}-80.json'


def stamps():
    files=[CASES,HI,Z/'board-loads.json',C/'evidence/intent.json',C/'evidence/seal.json',
        R/'bridge-support/offers.json',R/'return-duration/resistors.json',R/'control-margin/results.json',
        R/'control-bounds/receipt.py',R/'control-loss/rail.py',R/'control-margin/bias.py',
        R/'control-margin/dynamic.py',R/'driven/fit_review.py',R/'return-duration/wire.py',
        W/'return-carrier/revision-b/analysis/loads_b.py',P/'integrate.py',W/'return-carrier/current/excitation.py']
    files.extend(path(n,f) for n in ('BENCH_15V','GND') for f in ('nominal','thin'))
    files.extend(P/f'pulse-bound-low-{k}-424.json' for k in ('fixed','increased'))
    files.extend(D/f for f in ('inputs.py','pulses.py','paths.py','cut.py','analog.py','check.py'))
    files.extend([R/'rules/metal.py',LOG])
    return {str(p.relative_to(W.parent)):digest(p)for p in files}


def native_input():
    # D and OD in the library name describe the wire. Read the actual pads.
    pcb=C/'board/T05_Return.kicad_pcb'
    raw=pcb.read_text()
    section,=[s for s in raw.split('\n\t(footprint ')[1:] if '(property "Reference" "J2"' in s]
    assert '(at 159 124)' in section and 'conductor diameter 0.9mm, outer diameter 2.1mm' in section
    for n,xy,net in [(1,'0 0','BENCH_15V'),(2,'4.6 0','GND')]:
        pad=section.split(f'(pad "{n}" thru_hole ')[1].split('\n\t\t)')[0]
        assert '(size 2.15 2.15)' in pad and '(drill 1.15)' in pad
        assert f'(at {xy})' in pad and f'(net "{net}")' in pad
    return dict(drill_mm=1.15,pad_mm=2.15,pitch_mm=4.6,design_wire_mm=.9,
                minimum_finished_hole_mm=None,sha=digest(pcb))


def board():
    checked=prior.board()
    d=read(C/'evidence/intent.json')
    assert d['J2']['pad_only'] and not d['J2']['fields']['Trial part']
    assert d['J2']['footprint']=='Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm'
    assert d['J2']['pins']=={'1':'BENCH_15V','2':'GND'}
    assert d['U1']['pins']['8']=='BENCH_15V'
    assert d['C2']['pins']=={'1':'MID_RAW','2':'GND'}
    rail={n:a['value']for n,a in d.items() if n.startswith('C') and a['pins']==d['J2']['pins']}
    assert rail=={'C'+str(n):v for v,ns in [('100n',(3,20,23,25)),('820p',(19,22)),
          ('1u',(26,)),('100u',(21,24))] for n in ns}
    row,=[w for w in read(R/'bridge-support/offers.json')['offers'] if w['product']['productCode']=='C178702']
    k=row['product']
    for n in ('C21','C24'):
        assert d[n]['fields']['China code']==k['productCode']
        assert d[n]['fields']['Trial part']==k['productModel']=='EEUFR1H101'
        assert d[n]['footprint']=='Capacitor_THT:CP_Radial_D8.0mm_P3.50mm'
    assert d['U1']['value']=='TLV9152IDR'
    assert list(d['U1']['pins'].values())=='EQ_OUT EQ_OUT LP_IN GND MID_RAW EQMID EQMID BENCH_15V'.split()
    assert d['U2']['pins']['10']=='LINP' and d['U2']['pins']['11']=='LINN'
    for n,nodes in {'C1':'FX_LV_GAIN_OUT ACIN','R1':'BENCH_15V MID_RAW','R2':'MID_RAW GND',
                    'R3':'ACIN DIV','R4':'DIV EQMID','R5':'DIV SUM_LP','R6':'SUM_LP LP_IN',
                    'C10':'EQ_OUT LINP','C11':'GND LINN'}.items():
        assert list(d[n]['pins'].values())==nodes.split()
    assert [d[f'R{i}']['value']for i in range(1,7)]=='22k 22k 43.2k 5.10k 5.49k 10k'.split()
    assert d['C2']['fields']['Trial part']=='EEUFR1H470'
    assert d['C20']['fields']['Trial part']=='CC0805KRX7R9BB104'
    for n in ['C10','C11']:
        assert d[n]['fields']['Trial part']=='B32529C0155K189'
    res,=[w for w in read(R/'return-duration/resistors.json')['offers']if w['product']['productCode']=='C394535']
    item=res['product']
    assert item['productModel']==d['R6']['fields']['Trial part']=='PTFR0603B10K0N9'
    trial=dict(model=item['productModel'],number=item['productCode'],page=res['url'],
               minimum=item['minBuyNumber'],step=item['theRatio'],unit_CNY=res['page_price_CNY'],
               time=res['as_of_utc'],sample_qty=res['total'])
    return {**checked,'native_J2':native_input(),'proposed_input_resistor':trial,'supply':d['J2'],'rail_caps':rail,'bulk':dict(model=k['productModel'],
        number=k['productCode'],page=row['url'],unit_CNY=row['page_price_CNY'],time=row['as_of_utc'],
        minimum=k['minBuyNumber'],step=k['theRatio'],sample_qty=row['total'])}


def loads():
    base=read(Z/'board-loads.json')
    high=read(HI)
    for v in (base,high):assert not v['release'] and not v['hardware_verified']
    for n,v in base['electrical'].items():
        if n.startswith('rail-') and n.endswith('-80.json'):assert digest(Z/n)==v
    rows={n:d for n,d in base['results'].items() if d['controls']=='B'}
    assert len(rows)==144 and all(d['control_nominal_ohm']==[1e5,22e3,43.2e3] for d in rows.values())
    up={n:d['rail_A'] for n,d in high['results'].items() if '-B-' in n}
    assert len(up)==5 and up['reference-B-C20-stress']==rows['thin-bound-low-424-C20-stress-B']['active_15V_A']
    def peak(key):
        k=max(rows,key=lambda n:rows[n][key])
        return dict(name=k,A=rows[k][key])
    values=dict(count=len(rows),max_mean=peak('active_15V_A'),max_ac=peak('feed_rms_A'),same_C_A=up)
    return rows,values


def source():
    # Historical reads only. No connection to the instrument.
    items=[json.loads(k)for k in LOG.read_text().splitlines()]
    a=[v for v in items if v['instrument']=='GW Instek GPD-3303S']
    assert len(a)==3
    for v in a:
        r=v['reading']
        assert r['output']=='Off' and r['tracking']=='Independent'
        assert [h['setV']for h in r['rails']]==[32,32]
        assert [h['limitA']for h in r['rails']]==[2.7,3.2]
        for h in r['rails']:assert h['measuredA']==h['measuredV']==0
    return dict(history=a[0],reads=len(a),board_source_qualified=False,
        rho20=metal.rho(20),rho80=metal.rho(80))
