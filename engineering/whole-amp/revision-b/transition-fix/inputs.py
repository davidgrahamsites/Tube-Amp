"""Read E's native contract and existing ledgers. Never write the carrier or shared records."""
from pathlib import Path
import json,hashlib
from market import CANDIDATES

D=Path(__file__).resolve().parent
R=D.parent
W=R.parent
E=W/'return-carrier/revision-e'
Z=E/'analysis/evidence'
SEAL=E/'evidence/seal.json'
INTENT=E/'evidence/intent.json'
PCB=E/'board/T05_Return.kicad_pcb'
TRAY=Z/'tray-thin-0.125-restricted.json'
OLD=R/'control-rail/evidence.json'
LOAD=Z/'board-loads.json'


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def signature():
    scripts=['inputs','edge','park','market','maker','check']
    sources=[D/(n+'.py')for n in scripts]+[D/(n+'.json')for n in ['front','offers','trim','passive','ti']]
    sources.extend([PCB,SEAL,INTENT,TRAY,OLD,LOAD,R/'shunt-parts/supplier.py'])
    return {str(p.relative_to(W)):sha(p)for p in sources}


def carrier():
    seal,d=read(SEAL),read(INTENT)
    assert not any(seal[k]for k in ['operation_authorized','release','hardware_verified'])
    assert sha(INTENT)==seal['evidence'][INTENT.name] and sha(PCB)==seal['files'][PCB.name]
    for name,pins in {'R1':'BENCH_15V MID_RAW','R2':'MID_RAW GND','C2':'MID_RAW GND',
            'C10':'EQ_OUT LINP','C11':'GND LINN','R17':'MID_RAW BIAS5',
            'J2':'BENCH_15V GND','J4':'BENCH_15V SD_CMD','J5':'MUTE_CMD GND',
            'U1':'EQ_OUT EQ_OUT LP_IN GND BIAS5 EQMID EQMID BENCH_15V'}.items():
        assert list(d[name]['pins'].values())==pins.split()
    for k,v in [('U1','TLV9152IDR'),('U2','TPA3128D2DAPR'),('R17','PTFR0603A10K0N9'),
                ('C2','EEUFR1H470'),('C10','B32529C0155K189'),('C11','B32529C0155K189')]:
        assert d[k]['fields']['Trial part']==v
    assert d['R17']['fields']['China code']=='C47115530'
    assert [d[k]['value']for k in ['R1','R2','R3','R4','R17','C10','C11']]==\
             '22k 22k 43.2k 5.10k 10k 1.5u 1.5u'.split()
    assert [d['U2']['pins'][i]for i in '2 3 4 5 10 11 12'.split()]==\
             'SDZ FAULTZ GND GND LINP LINN MUTE'.split()
    assert not {'J7','R18','R19'}.intersection(d)
    raw=PCB.read_text()
    section,=[s for s in raw.split('\n\t(footprint ')[1:] if '(property "Reference" "J2"' in s]
    assert '(at 159 124)' in section and 'conductor diameter 0.9mm, outer diameter 2.1mm' in section
    for n,xy,net in [(1,'0 0','BENCH_15V'),(2,'4.6 0','GND')]:
        pad=section.split(f'(pad "{n}" thru_hole ')[1].split('\n\t\t)')[0]
        assert '(size 2.15 2.15)' in pad and '(drill 1.15)' in pad
        assert f'(at {xy})' in pad and f'(net "{net}")' in pad
    tray=read(TRAY)
    assert not tray['release'] and not tray['hardware_verified']
    assert tray['inputs'][LOAD.name]==sha(LOAD) and tray['step_mm']==.125
    terminals={k:v['terminals']['J2']['peak_C']for k,v in tray['results'].items()}
    assert len(terminals)==4
    return dict(U2=d['U2']['value'],J2=dict(drill_mm=1.15,pad_mm=2.15,pitch_mm=4.6,
        centers_mm=[[159.,124.],[163.6,124.]],terminal_C=terminals,air_C=tray['air_C']),
        proposed=dict(J7=['BENCH_15V','R1_TOP'],R1=['R1_TOP','MID_RAW'],
        C10=['EQ_OUT','AC_P'],R18=['AC_P','LINP'],C11=['GND','AC_N'],R19=['AC_N','LINN']))


def market():
    data=read(D/'offers.json')
    assert not any(data[k]for k in ('quote','order','checkout','payment'))
    rows={v['model']:v for v in data['rows']}
    assert len(rows)==len(CANDIDATES)==len(data['rows'])
    for n,m in CANDIDATES.items():
        row=rows[m]
        assert row['record']['productModel']==m and row['page']==f'https://item.szlcsc.com/{n}.html'
        assert len(row['sha'])==64 and row['checked'].startswith('2026-12-26')
    v=rows['ERA-8AEB4990V']
    assert v['record']['productCode']=='C2075213' and v['record']['encapsulationModel']=='1206'
    assert v['record']['minBuyNumber']==v['record']['theRatio']==1
    assert v['Guangdong']==v['total']==103 and v['display_CNY']==1.78
    return dict(proposed='ERA-8AEB4990V',positions=['R18','R19'],listed_pair_CNY=v['display_CNY']*2,
                gap_mm=2.10,span_mm=4.60,pad_mm=[1.25,1.60],center_offset_mm=1.675)


def residual():
    a=read(OLD)['isolated_when_stopped']['residual']
    return a['left_for_U2_outputs_and_other_uA'],a['items']['R1_uA']
