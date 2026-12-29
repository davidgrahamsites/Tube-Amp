"""Check spread and imbalance in the two differential output legs before winding changes."""
import return_model as rm
import overload as ol
import tune
from itertools import product
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
import sys

NAMES=('Lfilterp','Lfiltern','Cfilterp','Cfiltern')
PARTS=(1.e-5,1.e-5,680.e-9,680.e-9)


def run(folder,bands=((.20,.10),(.10,.05),(.05,.025),(.02,.01)),selected=(.20,.05,.02),name_out='output-lc.json'):
    seed=rm.original(folder)
    nominal=rm.make(seed)[0]
    response=tune.transfer(nominal)
    untested=json.loads((rm.m.OUT/'return.json').read_text())
    assert rm.fixture_hash(nominal)==untested['rows'][6]['key']['deck_sha256']
    amplitude=untested['rows'][6]['result']['JR1']['fundamental_Vpk']
    window=rm.LIMITS['20000']
    tables=[]
    sample=[]
    for al,ac in bands:
        rows=[]
        for i,sign in enumerate(product((-1,1),repeat=4)):
            net={k:q*(1+e*sgn) for k,q,e,sgn in zip(NAMES,PARTS,(al,al,ac,ac),sign)}
            d,r,y=rm.make(seed,variant=net)
            ratio=tune.transfer(d)/response
            delta=20*np.log10(ratio)
            j=np.argmax(abs(delta))
            v=amplitude*ratio[-1]
            q=dict(input=net,sign=sign,index=i,fit_ohm=r,level_Vrms=y,
                 highest_at_Hz=int(tune.FREQ[j]),change_dB=float(delta[j]),relative_dB=list(map(float,delta[[0,9,49,99,149,199]])),
                 estimate_Vpk=float(v),inside=bool(window[0]<=v<=window[1]))
            rows.append(q)
        lo=min(rows,key=lambda q:q['estimate_Vpk'])
        hi=max(rows,key=lambda q:q['estimate_Vpk'])
        print('matrix',al,ac,sum(q['inside'] for q in rows),lo['estimate_Vpk'],hi['estimate_Vpk'],flush=True)
        tables.append(dict(L=al,C=ac,rows=rows))
        if al in selected:
            sample.extend([(al,ac,lo),(al,ac,hi)])
    tests=[]
    for al,ac,row in sample:
        for name,parts,gain in [('nominal',rm.VALUES,20),('low',rm.extremes()['bounds'][20000][0]['parts'],19),
                ('high',rm.extremes()['bounds'][20000][1]['parts'],21)]:
            d,r,y=rm.make(seed,parts,gain,row['input'])
            stamp=sha256((rm.fixture_hash(d)+sha256(Path(ol.__file__).read_bytes()).hexdigest()).encode()).hexdigest()
            file=folder/('output-lc-'+stamp+'.json')
            if file.is_file():result=json.loads(file.read_text())
            else:
                result=ol.process(d,{'hz':20000})
                file.write_text(json.dumps(result,allow_nan=False))
            print('wave',al,ac,row['index'],name,result['JR1']['fundamental_Vpk'],result['signed_margin_V'],flush=True)
            tests.append(dict(L=al,C=ac,setting=row['index'],test=name,values=parts,db=gain,leg_ohm=r,
                level_Vrms=y,estimate=row['estimate_Vpk'],result=result))
    data=dict(hardware_verified=False,scope='Two 10 uH and two 680 nF independent limits. The first test compares 200 AC points to the nominal winding after a 1 kHz fit. It estimates strong peak by ratio. Repeat the selected high and low 20 kHz responses with nonlinear transient analysis. No PWM, inductor loss variation, saturation, branch timing, core loss or simultaneous winding variation. These are design bands, not supplier tolerances.',
              control_sha=sha256((rm.m.OUT/'return.json').read_bytes()).hexdigest(),nominal_Vpk=amplitude,limits=window,
              tables=tables,transients=tests)
    (rm.m.OUT/name_out).write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':
    if sys.argv[2:]==['--selected']:
        run(Path(sys.argv[1]),((.015,.0075),(.01,.005)),(.01,),'output-lc-selection.json')
    else:
        assert len(sys.argv)==2
        run(Path(sys.argv[1]))
