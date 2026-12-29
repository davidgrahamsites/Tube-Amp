"""Recheck the two missed raw positive voltage cases without changing their voltage floor."""
from pathlib import Path
import json
import sys
from unittest.mock import patch
from hashlib import sha256
import auxiliary as a
from collections import Counter

SRC=a.REV/'evidence/supply-10mA.json'
DATA=json.loads(SRC.read_text())['rows']
SOLVE=a.bridge.test_case


def run_case(prior,folder,esr=.18,charge=1.,delivery=1.,cscale=1.,method=None,leak=1.,inc=.010):
    interventions=[]
    def alter(args,**kw):
        job,config=args
        old,mode,*more=job
        name,r,s,z,i=config
        assert name=='KEMET'
        touch=z==.18
        new=(name,r*charge,tuple(x*delivery for x in s) if isinstance(s,(list,tuple)) else s*delivery,
             esr if touch else z,i*(leak if touch else 1))
        case=dict(old,reservoir_uF=old['reservoir_uF']*cscale)
        interventions.append(dict(before=config,after=new,derating=case['reservoir_uF']/case['nominal_uF'],
             curve=more[1],raw=case['charger_input_A_each'],demand=more[0]))
        return SOLVE(((case,mode,*more),new),**kw)
    index,empty,v,how=[prior[k] for k in ('case','empty','line_V','method')]
    record=dict(esr=esr,charge=charge,delivery=delivery,cscale=cscale,method=method or how,leak=leak,increment=inc)
    signature=sha256((json.dumps([prior,record])+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    path=folder/f'bank-{signature[:20]}.json'
    if path.exists() and (q:=json.loads(path.read_text()))['key']==signature:return q
    native=a.REF[index]['mains_V']
    print('trial',index,empty,v,record,flush=True)
    with patch.object(a.bridge,'test_case',alter):
        new=a.solve(index,empty,None if v==native else v,inc,method or how)
    assert len(interventions)>=1
    out=dict(key=signature,record=record,base=prior['digest'],load=interventions[-1],row=new)
    path.write_text(json.dumps(out,allow_nan=False))
    print('supply',new['line_V'],new['pos_V'],new['neg_magnitude_V'],new['rms_A'],new['KCL_A'],flush=True)
    return out


def explore(folder):
    bad=[r for r in DATA if not r['checks']['positive_voltage']]
    assert len(bad)==2 and len({r['digest'] for r in bad})==1
    row=bad[0]
    tests=[{},dict(esr=.12),dict(esr=.09),dict(esr=.06),dict(esr=.03),dict(esr=.24),
           dict(delivery=.5),dict(charge=.5),dict(charge=.5,delivery=.5),dict(cscale=1.15),
           dict(inc=.0098),dict(inc=.009),dict(inc=.008),dict(esr=.12,charge=.5,delivery=.5)]
    rows=[]
    for setting in tests:
        z=run_case(row,folder,**setting)
        if not setting:
            assert z['row']['digest']==row['digest'] and abs(z['row']['pos_V'][0]-row['pos_V'][0])<1.e-8
        rows.append(z)
    (a.REV/'evidence/bank-options.json').write_text(json.dumps(dict(hardware_verified=False,
         method='Repeat the failed 198 V, 50 Hz positive rail case 30. Case 34 has the same circuit hash. Preserve the 16 V limit. Apply one change at a time unless specified. The ESR value replaces the cold value only. A capacitance multiplier leaves leakage unchanged. No credit for assumed performance of an untested part.',
         rows=rows),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':explore(Path(sys.argv[1]))
