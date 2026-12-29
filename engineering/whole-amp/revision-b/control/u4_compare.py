"""Retest the U4 current law. Include the actual R242 drive for a second comparison."""
from pathlib import Path
import sys
import json
import re

import u4_start as src
import u4_fault as limits

SYMBOL=src.MODEL.parents[1]/'sym/PowerProducts/LT3086.asy'
REVIEW=limits.E/'u4-fault.json'
FIELDS='volts shorted slew temp limit feed_ohm input_uF output_uF'.split()


def live(mode):
    return (1,2) if mode=='both good' else (1,) if mode=='second' else (2,)


def repeat(folder,row,index,gate,step,cap=None):
    case=[row[k] for k in FIELDS]
    d,keys=src.make(case)
    assert src.sha256(d.encode()).hexdigest()==row['deck_sha256']
    if cap is not None:
        case[-1]=cap
        d,keys=src.make(case)
    # Change only the requested solver controls, gate route and explicitly listed capacitance.
    for old,new in [('.tran 0 55m 0 3u',f'.tran 0 55m 0 {step}u'),
              ('plotwinsize=0 method=gear','plotwinsize=0 method=gear reltol=1e-5 abstol=1e-11 vntol=1e-7')]:
        assert d.count(old)==1
        d=d.replace(old,new)
    probes={}
    if gate:
        item='out 0 0 inp 0 inp temp track pg'
        assert d.count(item)==1
        d=d.replace(item,'out 0 0 inp 0 enable temp track pg')
        d+='R242 head enable 11k\nBdetector enable 0 I=300n*limit(V(enable)/.1,0,1)\n'
        probes.update(v_gate='FIND V(enable) AT=54.9m',max_gate='MAX V(enable)',
                      draw_gate='MAX I(R242)',static_gate='FIND I(R242) AT=54.9m')
    for j in live(row['shorted']):
        error=('min(V(cmd1),V(sin))-V(mid)' if j==1 else 'min(V(cmd2),V(mid))-V(eout)')
        law=f"limit(({error})/.1,0,{row['limit']})"
        assert d.count(law)==1
        probes['residual'+str(j)]=f"MAX abs(I(V{j}mon)-{law})"
    d+=''.join(f'.meas tran {k} {v}\n' for k,v in probes.items())
    stamp=src.sha256(d.encode()).hexdigest()
    path=folder/('u4-compare-'+stamp+'.json')
    if path.exists():
        vals=json.loads(path.read_text())
    else:
        vals=src.measures(d,keys+list(probes),timeout=750)
        path.write_text(json.dumps(vals,allow_nan=False))
    assert abs(vals['end_time']-.055)<1.e-7
    high=max(vals['i'+str(j)]-row['limit'] for j in live(row['shorted']))
    res=max(vals['residual'+str(j)] for j in live(row['shorted']))
    out=dict(index=index,case=dict(zip(FIELDS,case)),original=row['deck_sha256'],new=stamp,
        actual_pullup=gate,step_us=step,observed=vals,max_live_overshoot_A=high,
        max_law_error_A=res,current_ceiling_ok=high<=1.e-5,
        voltage_ok=vals['peak_v']<=12.6 and vals['late_v']>=11.4)
    print(index,gate,step,case[-1],high,res,vals['late_v'],flush=True)
    return out


def run(folder):
    pins=SYMBOL.read_text(encoding='latin1')
    assert re.search(r'PINATTR PinName _SHDN\s+PINATTR SpiceOrder 12',pins)
    assert limits.sha(src.MODEL)==src.MODEL_HASHES['LT3086.sub']
    status=json.loads(REVIEW.read_text())
    assert status['hashes'][limits.RAMP.name]==limits.sha(limits.RAMP)
    x=json.loads(limits.RAMP.read_text())['rows']
    bad=[u['index'] for u in status['starts']['rejected']]
    trials=[]
    for i in bad:
        for step in (1.,.5):
            trials.append(repeat(folder,x[i],i,False,step))
    targets=bad[:]
    for mode in ('both good','first','second'):
        group=[i for i,e in enumerate(x) if e['shorted']==mode]
        for metric in ('t','w','j'):
            targets.append(max(group,key=lambda i:max(x[i][metric+str(j)] for j in live(mode))))
        for field,how in [('input_v',min),('peak_v',max),('i1',max)]:
            targets.append(how(group,key=lambda i:x[i][field]))
    for i in dict.fromkeys(targets):
        trials.append(repeat(folder,x[i],i,True,1.))
        if x[i]['output_uF']==150:
            trials.append(repeat(folder,x[i],i,True,1.,160))
    file=[Path(__file__),Path(src.__file__),Path(limits.__file__),SYMBOL,src.MODEL,limits.RAMP,REVIEW]
    doc=dict(hardware_verified=False,release=False,rows=trials,
       hashes={p.name:limits.sha(p) for p in file},
       scope='Selected shorted and healthy starts. Tight integration settings. The 11 kilohm path from U4_SAFE replaces the forced pin only on marked runs. Apply an assumed 300 nA open detector load. No actual undervoltage circuit or response to a falling supply. The 160 uF trials test a wider bank at selected points only.')
    (limits.E/'u4-compare.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    print('finished',len(trials),sum(q['voltage_ok'] and q['current_ceiling_ok'] for q in trials),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
