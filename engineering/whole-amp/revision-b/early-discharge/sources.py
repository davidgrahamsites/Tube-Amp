"""Read only checked project sources and the stored mainland public receipts."""
from pathlib import Path
from hashlib import sha256
import json
import sys

D=Path(__file__).resolve().parent
R=D.parent
W=R.parent
L=W/'revision-b-layout'
E=R/'evidence'
G=R/'sequence-protection'/'program'
A=R/'power'
U=W.parent/'component-selection'/'current-build'
sys.path.insert(0,str(A))
import passive_tail as base


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs():
    files=[D/k for k in ('china.json','china.py','sources.py','decay.py','resistors.py','record.py')]
    files.extend([A/'passive_tail.py',A/'restart.py',A/'restart_limits.py',G/'discharge.py',
          G/'evidence/tail.json',Path(base.rl.old.__file__),U/'power-rail-filter-parts.json',
          L/'cad/library/Renegade_B1.pretty/PAC5_P32.kicad_mod',L/'power-review/power/PowerControl_B.kicad_dru'])
    files.extend(E/k for k in ('monitor-range.json','passive-tail.json','power-packages.json',
                                 'bias-floor.json','bias-quiet.json'))
    files.extend(L/'evidence'/('loss-drive-'+str(q)+'-64.json') for q in (132,220,242))
    files.extend(L/'evidence'/('thermal-'+tag+'-1-453-drive-64.json') for tag in ('target','shielded'))
    return {str(p.relative_to(W.parent)):digest(p) for p in files}


def linked():
    archive=read(G/'evidence/tail.json')
    current=archive['analysis']
    for f in (A/'passive_tail.py',A/'restart_limits.py',E/'passive-tail.json',E/'monitor-range.json'):
        assert current['inputs'][f.name]==digest(f)
    assert not archive['release'] and not current['service_wait']
    assert current['credit_ohm']=={'no credit':0,'original':42400,'proposed':49122,'one 12 kΩ open':51122}
    assert current['reset_floor_V']==base.FLOOR
    assert read(E/'passive-tail.json')['base']['preamp']==json.loads(json.dumps(base.PAIRS['preamp']))
    listed={p['ref']:p for p in read(E/'power-packages.json')['parts']}
    assert listed['R17']['pins']=={'1':'B_PRE','2':'B_EARLY'}
    assert listed['R17']['mpn']=='PAC500001002FAC000'
    for k,pin in [('C12','B_EARLY'),('C13','B_PRE'),('C25','B_PRE')]:
        assert listed[k]['pins']=={'1':pin,'2':'GND'} and listed[k]['value']=='50u 600V'
    old=read(U/'power-rail-filter-parts.json')['R17']
    assert old['simulation_resistance_window_ohm']==[9900,10100]
    assert old['CB348_diagnostic']['B_EARLY_initial_V']==550
    rules=(L/'power-review/power/PowerControl_B.kicad_dru').read_text().splitlines()
    for tag in ('clearance (min 5.5mm)','creepage (min 8mm)'):
        assert any(tag in x and 'B_PRE' in x and 'B_EARLY' in x for x in rules)
    pac=(L/'cad/library/Renegade_B1.pretty/PAC5_P32.kicad_mod').read_text()
    assert '(at 32 0)' in pac and pac.count('(drill 1.3)')==2
    public=read(D/'china.json')
    assert not any(public[k]for k in ('payment','Shanghai','order','quote'))
    named={'C172928':'MFR1WSFTE52-1M','C1373811':'MF0207FTE52-1M',
           'C513723':'MF0207FTE52-470K','C714088':'MF1/2W-680KΩ±1%T52'}
    for code,model in named.items():
        row=next(q for q in public['rows'] if q['record']['productCode']==code)
        assert row['record']['productModel']==row['model']==model and row['total']>2
    return current,old['CB348_diagnostic']


def thermal():
    warm={}
    for q in (132,220,242):
        waves=read(L/'evidence'/('loss-drive-'+str(q)+'-64.json'))
        assert waves['line_V']==q and waves['profile']=='drive' and not waves['hardware_verified']
        rows=[r['cards']['R17']for r in waves['windows']]
        assert len(rows)==2 and all(r['nodes']==['b_pre','b_early'] and r['value']=='10k'for r in rows)
        warm[str(q)]=[dict(rms_V=r['rms_V'],mean_W=r['mean_W']) for r in rows]
    peak=max(r['rms_V'] for rows in warm.values() for r in rows)
    lands={}
    for k in ('target','shielded'):
        case=read(L/'evidence'/('thermal-'+k+'-1-453-drive-64.json'))
        assert case['parts']['R17']['inputs']['rms_V']==peak
        lands[k]=dict(air_C=case['condition']['air'],**case['land_C']['R17'])
    rows=[]
    for key in ('bias-floor','bias-quiet'):
        record=read(E/(key+'.json'))
        for group,values in record.items():
            if isinstance(values,list):
                for i,row in enumerate(values):
                    rows.append(dict(source=key,group=group,index=i,peak_W=row['observed']['R17_W']['peak_after']))
    return dict(drive_64=warm,reference_V=peak,land_C=lands,bias_rows=len(rows),
                peak_bias=max(rows,key=lambda q:q['peak_W']))
