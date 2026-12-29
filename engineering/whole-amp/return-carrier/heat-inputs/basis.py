"""Read the native pin map and prior checked T05 calculations. No simulations."""
from hashlib import sha256
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
W=HERE.parents[1]
B=W/'revision-b'
FILES=dict(pin=HERE.parent/'evidence/pin-map.json',control=B/'bridge-support/screen.json',
     caps=B/'filter-cap-parts/screen.json',choke=B/'return-parts/lower.json',
     chip=B/'return-parts/parts.json',audio=B/'evidence/choke-fitted.json',
     ripple=B/'return-ripple/evidence/ripple.json',mode=W/'simulation/return-mode-current.json',
     spec=HERE/'conditions.json')
BASIS=[W/'tools/check_mable_filter_trial.py',B/'signal/bridge_draw.py',B/'signal/leg_trial.py',
       B/'signal/leg_plan.py',B/'filter-cap-parts/cap_math.py',B/'bridge-support/bounds.py']


def read(p):return json.loads(p.read_bytes())


def fingerprints(paths):
    return {str(p.relative_to(W)):sha256(p.read_bytes()).hexdigest()for p in paths}


def check_pin(rows):
    refs={prefix+str(n)for prefix,m in [('R',14),('C',26),('L',2),('U',2),('H',4),
             ('J',5),('TP',6)]for n in range(1,m+1)}
    assert len(rows)==59 and set(rows)==refs
    must={'U1':'EQ_OUT EQ_OUT LP_IN GND MID_RAW EQMID EQMID BENCH_15V',
          'U2':'MODE_BD SDZ FAULTZ GND GND GVDD GVDD GAIN20 GND LINP LINN MUTE GND GND GND - BENCH_15V BENCH_15V BENCH_15V BSNL OUTNL GND OUTPL BSPL GND BSNR OUTNR GND OUTPR BSPR BENCH_15V BENCH_15V GND',
          'L1':'OUTPL LO_P','L2':'OUTNL LO_N','C17':'LO_P GND','C18':'LO_N GND',
          'J1':'FX_LV_GAIN_OUT GND','J2':'BENCH_15V GND','J3':'LO_P LO_N',
          'J4':'BENCH_15V SD_CMD','J5':'MUTE_CMD GND','C1':'FX_LV_GAIN_OUT ACIN',
          'C2':'MID_RAW GND','C10':'EQ_OUT LINP','C11':'GND LINN','C12':'GVDD GND'}
    for i,link in enumerate(['BENCH_15V MID_RAW','MID_RAW GND','ACIN DIV','DIV EQMID',
        'DIV SUM_LP','SUM_LP LP_IN','GAIN20 GND','BENCH_15V MODE_BD','BENCH_15V FAULTZ',
        'SD_CMD GND','SD_CMD SDZ','SDZ GND','BENCH_15V MUTE_CMD','MUTE_CMD MUTE'],1):must['R'+str(i)]=link
    for i in [3,*range(19,27)]:must['C'+str(i)]='BENCH_15V GND'
    for i in range(4,10):must['C'+str(i)]='SUM_LP EQ_OUT'if i<7 else 'LP_IN EQMID'
    for i,k in enumerate(('PL','NL','PR','NR'),13):must['C'+str(i)]='BS'+k+' OUT'+k
    assert set(must)=={ref for ref in rows if not ref.startswith(('TP','H'))}
    for k,links in must.items():
        pins={str(i):(''if n=='-'else n)for i,n in enumerate(links.split(),1)}
        assert pins==rows[k]['pins'],k
    assert sum(r['pad_only']for r in rows.values())==15
    assert all(v['pad_only']==k.startswith(('J','TP','H'))for k,v in rows.items())
    ohm={k:float(v['value'].removesuffix('k'))*1.e3 for k,v in rows.items()if k.startswith('R')}
    assert [ohm['R'+str(i)]for i in range(1,15)]==[22000,22000,43200,5110,5490,10000,5600,
                100000,100000,100000,100000,33000,100000,100000]
    return ohm


def load():
    d={k:read(p)for k,p in FILES.items()}
    rows=d['pin']
    d['ohm']=check_pin(rows)
    d['choke']=next(v for v in d['choke']['chokes']if v['part']=='744325650')
    spec=d['spec']
    assert spec['U1']['part']==rows['U1']['value'] and spec['U2']['part']==rows['U2']['value']
    for ref,part in [('C17',spec['output_caps']),('C18',spec['output_caps']),('C2',spec['wet_caps']['C2']),
                     ('C21',spec['wet_caps']['C21_C24']),('C24',spec['wet_caps']['C21_C24']),
                     ('L1',d['choke']),('L2',d['choke'])]:assert rows[ref]['fields']['Trial part']==part['part']
    assert d['caps']['parts']['C967615']['part']==rows['C17']['fields']['Trial part']
    assert d['chip']['amplifier']['part']==rows['U2']['value']
    assert d['control']['TI']['pairs']=={'20':21,'24':23,'26':27,'30':29}
    assert d['control']['control']['assumptions']['high_sink_uA']==spec['controls']['active_stress_sink_uA']
    for key in ['spec','caps','control','mode','audio','ripple']:assert not d[key]['hardware_verified']
    assert len(d['audio']['cases'])==54 and d['caps']['stress']['spectra']==162
    assert d['mode']['tables']['BD']['estimated_at_15V_mA']=={'right_on_mA':31.5,'right_off_mA':19}
    assert d['ripple']['assumptions']['rail_V']==d['mode']['rail_V']==spec['rail_V']==15.
    assert d['chip']['model']['switch_trials_mohm']==[90,110,135]
    assert len(d['ripple']['matched'])==12
    assert 'Requpper eqv eqref 22k'in BASIS[0].read_text() and 'Veqsense eqv pos15 0'in BASIS[1].read_text()
    assert "q['hz'],1.35" in BASIS[2].read_text()
    return d
