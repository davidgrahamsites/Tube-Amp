"""Propagate uncorrelated resistor noise through the loaded J1 model."""
from pathlib import Path
import json,sys,hashlib,math
from unittest.mock import patch
import numpy as np
HERE=Path(__file__).resolve().parent
REV=HERE.parent
sys.path.insert(0,str(REV/'signal'))
import j1_source as j
CACHE=Path.home()/'Library/Caches/RenegadeEngineering/current/model'
IDLE=REV/'evidence/idle.json'
JACK=REV/'evidence/j1-source.json'
OUT=HERE/'evidence/noise.json'
K=1.380649e-23
NODES=('b_early','cl_p1','cl_in','cl_k1','input','input_stop','pickup','external_send','b_pre','tone_feed','cl_tone')
PARTS={'RSOURCE':20000,'R1':68000,'R2':1e6,'R3':1500,'R4':1e5,'R5':1e5,'R17':10000}
INDICES=(-40,-30,-20,-10,0)
def read(folder,line):
    obj,=[o for o in json.loads(IDLE.read_bytes())['cases'] if str(o['line_V'])==str(line)]
    obj['rails']={k:obj['history'][-1]['mean'][k] for k in ('b_main','b_pre','screen_limited','bias_grid')}
    return obj

def one(d,name,ppd,norton=False):
    card,=[row for row in d.splitlines() if row.startswith(name+' ')]
    ref,a,b,r=card.split()
    v=float(r[:-1])*1e3 if r.endswith('k') else float(r)
    assert v==PARTS[name]
    change=(card+f'\nItest {b} {a} DC 0 AC {1/v:.15g}' if norton else
            f'Vtest {a} testnode DC 0 AC 1\n{ref} testnode {b} {r}')
    assert d.count('Vsource PICKUP 0 DC 0 AC 1')==1
    src=d.replace('Vsource PICKUP 0 DC 0 AC 1','Vsource PICKUP 0 DC 0 AC 0').replace(card,change)
    j.sp.logs.clear()
    try:
        f,w,bias=j.direct.ac.run_ac(src,NODES,(),f'dec {ppd} 20 20000')
    finally:
        j.sp.cmd('remcirc')
    assert len(f)==3*ppd+1 and np.all(np.diff(f)>0)
    bias["0"]=0.
    drop=float(bias[a.lower()]-bias[b.lower()])
    assert 60<drop<105 if name=='R4' else math.isfinite(drop)
    out=dict(ohm=v,nodes=[a,b],dc_V=drop,dc_mW=1000*drop**2/v)
    for node in ('cl_p1','external_send'):
        h2=abs(w[node])**2
        def integral(x):
            return float(np.sum(.5*(x[1:]+x[:-1])*np.diff(f)))
        thermal=1e6*math.sqrt(4*K*298.15*v*integral(h2))
        excess=abs(drop)*math.sqrt(integral(h2/(math.log(10)*f)))
        assert math.isfinite(thermal+excess) and thermal>0
        out[node]=dict(thermal_25C_uV=thermal,excess_NI0_uV=excess)
    return out
def calculate(row):
    line=str(row['line'])
    with patch.object(j.sf.bank,'read',read):
        d=j.front_only(CACHE,line)
    assert j.p.fixture_hash(d)==row['deck'],line
    items={r:one(d,r,160) for r in PARTS}
    r=items['R4']
    check=one(d,'R4',320)
    parallel=one(d,'R4',160,True)
    def diff(a):
        return max(abs(a[n][k]/r[n][k]-1) for n in ('cl_p1','external_send') for k in r[n])
    assert diff(check)<.0002 and diff(parallel)<.0002
    cases={}
    for node in ('cl_p1','external_send'):
        base=math.sqrt(sum(obj[node]['thermal_25C_uV']**2 for obj in items.values()))
        ni0=r[node]['excess_NI0_uV']
        def addition(ni):
            noise=ni0*10**(ni/20)
            return dict(R4_excess_uV=noise,seven_thermal_plus_R4_excess_uV=math.hypot(base,noise),
                        added_dB=10*math.log10(1+(noise/base)**2))
        cases[node]=dict(thermal_sum_uV=base,thermal_sum_85C_uV=base*math.sqrt(358.15/298.15),
                         NI_equal_R4_thermal_dB=20*math.log10(r[node]['thermal_25C_uV']/ni0),
                         NI_add_1dB_dB=20*math.log10(base*math.sqrt(10**.1-1)/ni0),
                         assumed_NI_dB={str(i):addition(i) for i in INDICES})
    print(line,r['dc_V'],cases['external_send']['thermal_sum_uV'],cases['external_send']['NI_add_1dB_dB'],flush=True)
    return dict(line_V=line,deck=row['deck'],parts=items,results=cases,refinement_fraction=diff(check),norton_fraction=diff(parallel))
def main():
    assert __debug__
    rows=[calculate(row) for row in json.loads(JACK.read_bytes())['rows']]
    assert len(set(r['line_V'] for r in rows))==7
    data=dict(sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (IDLE,JACK,Path(__file__),Path(j.__file__))},
              scope='Clean J1 idle. 20 Hz to 20 kHz. Loaded 10k send. 20k source and 470p cable. Fixed AC rails. No device, pickup, hum or supply noise.',
              units='RMS microvolts. NI is dB relative to 1 microvolt per volt per decade. All NI assumptions apply only to R4.',
              points_per_decade=160,hardware_verified=False,part_NI_known=False,release=False,rows=rows)
    s=json.dumps(data,indent=2,allow_nan=False)+'\n'
    if '--check' in sys.argv:
        assert OUT.read_text()==s
    else: OUT.write_text(s)
if __name__=='__main__': main()
