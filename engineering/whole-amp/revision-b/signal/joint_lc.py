"""Combine the selected LC range with each existing winding and its filter.

Keep the low-pass selection fixed for a given winding, then fit the 1 kHz trim
again at every trial point. Use the original bridge and held wet-load fixture.
"""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
import return_model as rm
import overload as ol
import tune
from output_lc import PARTS,NAMES

OUT=rm.m.OUT
LS=.01
CS=.005
NARROW=.005+.00003*60


def inputs():
    s=json.loads((OUT/'output-lc-selection.json').read_text())
    profile=[t for t in s['tables'] if t['L']==LS and t['C']==CS]
    assert len(profile)==1 and len(profile[0]['rows'])==16
    table={a['index']:a['input'] for a in profile[0]['rows']}
    for i,net in table.items():
        for k,nom,t in zip(NAMES,PARTS,[LS,LS,CS,CS]):
            assert abs(abs(net[k]/nom-1)-t)<1e-12
    tuned=json.loads((OUT/'tuning.json').read_text())
    raw=json.loads((OUT/'return.json').read_text())['rows']
    control=dict(source_index=6,scenario=raw[6]['key']['scenario'],selection=dict(parts=rm.VALUES),
        trials=[dict(result=raw[6]['result'])])
    return table,{q['source_index']:q for q in [control]+tuned['rows']},s


def waveform(folder,deck,case,n=1200):
    key=sha256((rm.fixture_hash(deck)+json.dumps(case,sort_keys=True)+str(n)+
        sha256(Path(ol.__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    out=folder/('joint-'+key+'.json')
    if not out.exists():
        r=ol.process(deck,dict(case,n=n))
        out.write_text(json.dumps(dict(result=r,key=key),allow_nan=False))
    record=json.loads(out.read_text())
    assert record['key']==key
    return record['result']


def run(folder,src):
    table,options,lc=inputs()
    seed=rm.original(folder)
    base=tune.transfer(rm.make(seed)[0])
    choice=options[src]
    scenario=choice['scenario']
    assert scenario['hz']==20000
    if 'high_pF' in scenario:
        seed=rm.trial.change(seed,'.end',"Cport port 0 %sp\n.end"%scenario['high_pF'])
    parts=choice['selection']['parts']
    variant=scenario.get('adjust',{})
    prior=choice['trials'][0]['result']['JR1']['fundamental_Vpk']
    active=tune.transfer(rm.make(seed,parts,20,variant)[0])
    result=[]
    if src==6:
        orig=next(x for x in lc['transients'] if x['setting']==0 and x['test']=='low')
        d,leg,y=rm.make(seed,orig['values'],orig['db'],table[0])
        assert abs(leg-orig['leg_ohm'])<1e-6
        for n in (2400,4800):
            row=waveform(folder,d,scenario,n)
            print('refine',n,row['signed_margin_V'],flush=True)
            result.append(dict(kind='reference',n=n,leg=leg,setting=0,gain=orig['db'],parts=orig['values'],
                    margin_at_1200=orig['result']['signed_margin_V'],response=row))
    bands=[]
    for i,knobs in table.items():
        values={**variant,**knobs}
        d,leg,y=rm.make(seed,parts,20,values)
        ac=tune.transfer(d)
        r=20*np.log10(ac/base)
        bands.append(dict(index=i,inputs=values,peak_prediction=float(prior*ac[-1]/active[-1]),
             max_difference_dB=float(max(abs(r))),hz_at_max=int(tune.FREQ[np.argmax(abs(r))]),fitted_Vrms=y,leg_ohm=leg))
    for edge,find,g in [(0,min,19),(1,max,21)]:
        sel=find(bands,key=lambda x:x['peak_prediction'])
        for err in (rm.C_TOL,NARROW):
            trial=rm.extremes(c=err,nominal=parts)['bounds'][20000][edge]
            caps=trial['parts']
            d,leg,y=rm.make(seed,caps,g,sel['inputs'])
            row=waveform(folder,d,scenario)
            print('joint',src,sel['index'],edge,err,leg,row['signed_margin_V'],flush=True)
            result.append(dict(kind='combined',setting=sel['index'],direction=['low','high'][edge],parts=caps,
                n=1200,gain=g,c_error=err,leg=leg,fitted=y,response=row))
    data=dict(hardware_verified=False,scope='Selected extremes only. Gain calibrated in each case. No physical selection of filters. C error applies to both small tuning capacitors. The secondary capacitance and leakage variations are separate alternatives. The winding is unchanged within each study.',
        source_index=src,scenario=scenario,cap_nominal=parts,L=LS,C=CS,active_C=[rm.C_TOL,NARROW],rows=bands,trials=result)
    (OUT/f'joint-lc-{src}.json').write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':
    for k in sys.argv[2:]:run(Path(sys.argv[1]),int(k))
