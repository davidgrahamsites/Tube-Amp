"""Compare the original three wires and one pedal-end adapter using the same sensor errors."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import sys
import json
import numpy as np

REV=Path(__file__).resolve().parents[1]
EX=REV.parent/'expression-control'
sys.path.insert(0,str(EX/'tools'))
import check_pedal_port as ref
TAG=8200
KILL=.927
TOE=.94
HEEL=.06
LSB=1023


def plug(pot,x,fault,volts,rs,sense,cable,end,switch,pull,tag):
    # Sequence of nodes: ring sense, ring contact, tip contact, high end, low end, wiper.
    n=len(pot)
    g=np.broadcast_to(np.eye(6),(n,6,6)).copy()*1e-10
    def link(a,b,r):
        y=1/np.maximum(.0005,r)
        g[:,a,a]+=y
        if b is not None:
            g[:,b,b]+=y
            g[:,a,b]-=y
            g[:,b,a]-=y
    link(0,None,rs)
    link(0,1,switch)
    link(2,None,pull)
    if fault!='unplugged':
        if fault!='open_ring': link(1,3,cable)
        if fault!='open_sleeve': link(4,None,cable)
        if fault!='open_tip': link(2,5,cable+tag)
    link(3,5,(1-x)*pot+end)
    link(5,4,x*pot+end)
    for name,a,b in [('short_tip_ring',2,1),('short_tip_sleeve',2,None),('short_ring_sleeve',1,None),
                     ('short_inside_pedal',3,5)]:
        if name==fault: link(a,b,.05)
    z=np.linalg.inv(g)
    src=volts*(.5+.0005*sense)+.002*sense
    a=z[:,0,0]*src/rs
    b=z[:,2,0]*src/rs
    ea=1.05e-6*(z[:,0,0]+z[:,0,2])+1.01e-3
    eb=1.05e-6*(z[:,2,2]+z[:,0,2])+4.7515e-3
    return a,b,ea,eb,1000*(src-a)/rs


def decode(ring,tip,tag):
    # ADC codes refer to the converter supply. The 47 k load current uses raw tip voltage.
    r=np.asarray(ring,dtype=float)/LSB
    t=np.asarray(tip,dtype=float)/LSB
    q=t/np.maximum(r,1/LSB)
    valid=(r>=.42)&(r<=.475)
    if tag:
        valid &= q<KILL
    v=t*(1+tag/47000)
    upper=np.maximum(0,r-v)/np.maximum(1e-10,(.5-r)/1000)
    lower=v/np.maximum(1e-10,(.5-r)/1000-t/47000)
    frac=lower/np.maximum(1e-10,upper+lower)
    ratio=v/np.maximum(r,1/LSB)
    l,h=(HEEL,TOE) if tag else ref.LIMITS
    wet=np.where(valid,np.where(ratio<=l,0,np.where(ratio>=h,512,np.clip(np.rint(512*(frac-l)/(h-l)),0,512))),0)
    return wet,valid


def sample(tag):
    states=list(product((8000,10000,12000),(4.75,5.25),(990,1010),(-1,1),(.1,5),(0,100),
                         (.1,4.5),(46530,47470),(.99,1.01) if tag else (1,)))
    p,v,r,s,c,e,w,b,k=np.array(states).T
    result=[]
    for fault in (*ref.FAULTS,'short_inside_pedal'):
        for x in np.arange(21)/20:
            a,t,da,dt,current=plug(p,x,fault,v,r,s,c,e,w,b,k*tag)
            radc=np.array([np.rint(LSB*(a+sign*da)/v)+6*sign for sign in (-1,1)]).clip(0,1023)
            tadc=np.array([np.rint(LSB*(t+sign*dt)/v)+6*sign for sign in (-1,1)]).clip(0,1023)
            ring,tip=np.broadcast_arrays(radc[:,None,:],tadc[None,:,:])
            wet,valid=decode(ring,tip,tag)
            ratio=(tip/np.maximum(ring,1))[(ring>=.42*1023)&(ring<=.475*1023)]
            result.append(dict(fault=fault,position=float(x),cases=wet.size,valid=int(valid.sum()),
                wet_min=int(wet.min()),wet_max=int(wet.max()),wet_count=int((wet>0).sum()),
                ratio_if_ring_valid=[float(ratio.min()),float(ratio.max())] if len(ratio) else None,
                largest_feed_mA=float(current.max())))
    def hits(f):
        return [r for r in result if r['fault']==f]
    healthy=hits('healthy')
    upto=max(x['ratio_if_ring_valid'][1] for x in healthy)
    short=min(r['ratio_if_ring_valid'][0] for r in hits('short_tip_ring') if r['ratio_if_ring_valid'])
    return dict(tag_ohm=tag,total=sum(row['cases'] for row in result),per_position=healthy[0]['cases'],
       heel_max_count=healthy[0]['wet_max'],toe_min_count=healthy[-1]['wet_min'],
       max_healthy_ratio=upto,min_cable_short_ratio_if_ring_valid=short,
       rejected_healthy=sum(r['cases']-r['valid'] for r in healthy),
       worst_error_fraction=max(abs(r[z]/512-np.clip((r['position']-(HEEL if tag else .05))/(.88 if tag else .9),0,1)) for r in healthy for z in ('wet_min','wet_max')),
       faults={f:dict(cases=sum(r['cases'] for r in hits(f)),wet=sum(r['wet_count'] for r in hits(f)),
         highest=max(r['wet_max'] for r in hits(f))) for f in (*ref.FAULTS[1:],'short_inside_pedal')},rows=result)


def checks():
    old=json.loads((EX/'results/pedal-port-validation.json').read_text())
    for a in old['nominal']:
        data=[np.array([n]) for n in (a['pot_ohm'],5,1000,0,.1,0,2,47000,0)]
        r,t,*_=plug(data[0],a['electrical_position'],a['fault'],*data[1:])
        assert max(abs(r[0]-a['ring_V']),abs(t[0]-a['tip_V']))<1e-8
        w,flag=decode(round(r[0]*1023/5),round(t[0]*1023/5),0)
        assert w==a['wet_duty']*512 and flag==a['valid_ring']
    regular=sample(0)
    adapter=sample(TAG)
    for f,h in adapter['faults'].items():
        if f!='short_inside_pedal':
            assert h['wet']==0,(f,h)
    assert adapter['max_healthy_ratio']<KILL<adapter['min_cable_short_ratio_if_ring_valid']
    assert regular['faults']['short_tip_ring']['wet'] and adapter['faults']['short_inside_pedal']['wet']
    assert adapter['rejected_healthy']==adapter['heel_max_count']==0 and adapter['toe_min_count']==512, (adapter['rejected_healthy'],adapter['heel_max_count'],adapter['toe_min_count'])
    for row in (regular,adapter):
        print(row['tag_ohm'],row['total'],row['max_healthy_ratio'],row['min_cable_short_ratio_if_ring_valid'],row['worst_error_fraction'],row['faults']['short_tip_ring'],flush=True)
    record=dict(cross_check=len(old['nominal']),hardware_verified=False,normal=regular,optional_pedal_end=adapter,
          pedal_limits=[HEEL,TOE],tip_ring_trip=KILL,source_sha256=sha256(Path(ref.__file__).read_bytes()).hexdigest(),
          limits='Sampled independent component bounds and signed ADC error limits. The optional 8.2 k resistor sits between the wiper and the cable at the pedal. Select the matching profile deliberately. No automatic detection. An internal wiper short remains ambiguous. No credit for arbitrary fault resistance, taper, cable transients, leakage outside the bounds or firmware.')
    (REV/'evidence/pedal.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    checks()
