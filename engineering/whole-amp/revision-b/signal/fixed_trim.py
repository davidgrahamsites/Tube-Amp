"""Fit the return gain once. Carry the same wiper and winding through the drift test."""
from pathlib import Path
from itertools import product
import json
import sys
import numpy as np
import return_model as rm
import joint_lc as joint

DTC=60
THIN=DTC*25e-6
TRACK=DTC*100e-6
CERAMIC=DTC*30e-6
FILM=.02
BRIDGE_STEP=.10
# The output pair is held at the selected effective limit throughout a run.
# The second, tighter trial also limits both timing capacitors at calibration.
PLANS={'ordinary':(.010,.010,.005),'selected':(.005,.010,.005),'tight':(.0025,.005,.0025)}


def endpoints(nom,hz,c):
    # Clockwise order of columns follows rm.PARTS. Last two columns are fixed stray C.
    m=np.array(nom)
    signs=np.array(list(product((-1,1),repeat=11)))
    initial=m*(1+signs[:,:9]*np.array([.001]*4+[.05,c,c,.2,.05]))
    initial[:,5:7]+=(1+signs[:,9:])*1.5e-12
    drift=np.array(list(product((-1,1),repeat=8)))
    delta=np.insert(drift,7,0,axis=1)*np.array([THIN]*4+[FILM,CERAMIC,CERAMIC,0,FILM])*m
    base=rm.proxy(1000,initial.T)
    extremes=[None,None]
    for i in range(0,len(initial),128):
        after=initial[i:i+128,None,:]+delta[None,:,:]
        ratio=rm.proxy(hz,after.transpose(2,0,1))/base[i:i+128,None]
        for edge,op in enumerate((np.argmin,np.argmax)):
            r,d=np.unravel_index(op(ratio),ratio.shape)
            q=float(ratio[r,d])
            if extremes[edge] is None or (1-2*edge)*(q-extremes[edge]['proxy'])<0:
                extremes[edge]=dict(proxy=q,before=initial[i+r].tolist(),after=after[r,d].tolist(),
                    initial_signs=signs[i+r].tolist(),drift_signs=drift[d].tolist())
    return dict(extremes=extremes,count=len(initial)*len(delta))


def fixture(folder,src):
    data=json.loads((joint.OUT/f'joint-lc-{src}.json').read_text())
    assert data['source_index']==src
    scenario=data['scenario']
    base=rm.original(folder)
    if 'high_pF' in scenario:
        base=rm.trial.change(base,'.end',"Cport port 0 %sp\n.end"%scenario['high_pF'])
    return data,base


def test(folder,data,base,hz,plan,edge,corner,step,n=1200):
    sign=2*edge-1
    lc={k:x*(1+t*sign) for k,x,t in zip(joint.NAMES,joint.PARTS,PLANS[plan][1:2]*2+PLANS[plan][2:]*2,strict=True)}
    inputs={**data['scenario'].get('adjust',{}),**lc}
    case=dict(data['scenario'],hz=hz,group='same wiper')
    # The same part retains its initial error, stray capacitance and effective output L and C.
    start,leg,vrms=rm.make(base,corner['before'],20,inputs)
    trim=leg-rm.FIXED
    assert 110.6<trim<5000*(1-.106)-110.6 and abs(vrms-rm.TARGET)<5e-5
    at=base
    for name,value in {**dict(zip(rm.PARTS,corner['after'],strict=True)),**inputs}.items():
        at=rm.replace(at,name,value)
    rf=rm.RF*(1+THIN*sign)
    rg=rm.FIXED*(1-THIN*sign)+trim*(1-TRACK*sign)
    db=20+sign*step
    at=rm.replace(rm.trial.set_gain(at,rg,db),'RLOW2',rf)
    assert 'RLOW1 invlow 0 '+f'{rg:.14g}' in at and 'RLOW2 low invlow '+f'{rf:.14g}' in at
    warm=rm.trial.low_level_gain(at)*.1/np.sqrt(2)
    target=rm.LIMITS[str(hz)][edge]
    result=joint.waveform(folder,at,case,n)
    peak=result['JR1']['fundamental_Vpk']
    assert abs(sign*(target-peak)-result['signed_margin_V'])<1e-7
    headroom=sign*20*np.log10(target/peak)
    return dict(plan=plan,hz=hz,direction=('low','high')[edge],corner=corner,inputs=inputs,leg_ohm=leg,trim_ohm=trim,
        fitted_Vrms=vrms,after_Vrms=warm,RF_ohm=rf,RG_ohm=rg,bridge_db=db,extra_db_linear_only=headroom,
        start_hash=rm.fixture_hash(start),after_hash=rm.fixture_hash(at),result=result)


def run(folder,src):
    data,base=fixture(folder,src)
    rows=[]
    nproxy=0
    for hz in ([20000,20,1000] if src==6 else [20000]):
        for plan in (PLANS if hz==20000 else ('selected',)):
            selection=endpoints(data['cap_nominal'],hz,PLANS[plan][0])
            nproxy+=selection['count']
            for edge,e in enumerate(selection['extremes']):
                for step in (0.,BRIDGE_STEP):
                    row=test(folder,data,base,hz,plan,edge,e,step)
                    rows.append(row)
                    print(src,hz,plan,edge,step,row['result']['signed_margin_V'],row['extra_db_linear_only'],flush=True)
    out=dict(source_index=src,scope='Fixed trim. Endpoint screen selects drift tests. Each trial starts with its own calibrated fixture.',
        field_verified=False,plans=PLANS,columns=rm.PARTS,screened=nproxy,dT_C=DTC,film=FILM,output_held=True,rows=rows)
    (joint.OUT/f'fixed-trim-{src}.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    for src in sys.argv[2:]:
        run(Path(sys.argv[1]),int(src))
