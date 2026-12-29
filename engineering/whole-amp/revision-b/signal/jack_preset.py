"""Compare the passive return with a temporary path from ACIN to EQMID.
Keep the two receivers conducting until after the low-level path opens.
"""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
import jack_release as event

rm=event.rm
GRID=[(10,0,0,1,2), (10,330,0,1,2), (-10,330,0,1,2), (0,330,0,1,2),
      (10,1000,0,1,2), (10,100,0,1,2),
      (10,330,100,1,2), (10,330,-100,1,2), (10,330,0,5,2), (-10,330,0,5,2),
      (0,330,0,5,2), (10,330,0,1,.5), (10,0,0,1,.5)]
SENSE=('low','eqmid','acin','pad','eq2_out','signal','ex','fn','port','fx_return','pi_g1','speaker')


def contact(base,r,q,opened):
    if r==0:
        assert not q
        return base
    assert base.count('Ccouple low acin 2.2e-06\n')==1
    assert base.count('Rtop acin pad 43200\n')==1
    # Model the entire path resistance. Include open leakage, off capacitance and a trial injected charge.
    # Keep the midpoint circuit and its original source impedance in circuit.
    tc=opened*1000
    c=f"""Vholdset setctl 0 PWL(0 1 {tc}u 1 {tc+1}u 0)
Bset acin eqmid I=V(acin,eqmid)*(1e-10+V(setctl)^2*(3-2*V(setctl))/{r})
Cset acin eqmid 20p
Iset eqmid acin PWL(0 0 {tc}u 0 {tc+.5}u {2*q:g}u {tc+1}u 0)
"""
    return base.replace('Ccouple low acin 2.2e-06\n','Ccouple low acin 2.2e-06\n'+c)


def record(deck,step,r,opened,released,ramp):
    sp=rm.m.sp
    end=released+ramp+5.
    sp.load(deck)
    try:
        sp.cmd('option itl4=500 method=gear maxord=2')
        sp.cmd('save '+' '.join('v('+n+')' for n in SENSE))
        sp.cmd(f'tran {step}u {end}m 0 {step}u')
        t=np.array(sp.vector('time'))*1.e3
        assert t[-1]>=end-1e-6 and np.all(np.diff(t)>0) and max(np.diff(t))<step*.00101,sp.logs[-3:]
        v={n:np.array(sp.vector('v('+n+')')) for n in SENSE}
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    v.update(coupling=v['low']-v['acin'],offset=v['acin']-v['eqmid'],
             winding=v['ex']-v['fn'],chip=v['eq2_out']-v['signal'])
    assert all(np.all(np.isfinite(x)) for x in v.values())
    start={k:float(np.interp(.09,t,vv)) for k,vv in v.items()}
    assert 7.4<start['eqmid']<7.6
    diff={k:vv-start[k] for k,vv in v.items()}
    def state(when):
        return {k:float(np.interp(when,t,vv)) for k,vv in diff.items()}
    def span(a,b):
        grid=np.r_[a,t[(t>a)&(t<b)],b]
        values={k:np.interp(grid,t,vv) for k,vv in diff.items()}
        x=values['speaker']
        j=abs(x).argmax()
        return dict(peak_V={k:float(max(abs(vv))) for k,vv in values.items()},
            signed_V=float(x[j]),time_ms=float(grid[j]),speaker_J=float(np.trapezoid(x*x/8.,grid*1.e-3)))
    current=0.
    if r:
        weight=np.clip(1-(t-opened)*1000,0,1)
        current=float(max(abs(v['offset']*(1.e-10+weight**2*(3.-2.*weight)/r))))
    return dict(samples=len(t),initial=start,peak_path_A=current,at_open=state(opened),
                at_release=state(released),held=span(.1,opened),gap=span(opened,released),
                release=span(released,end),last=span(end-1,end))


def run_one(folder,base,params,inputs):
    offset,r,q,ramp,step=params[:5]
    opened,released=(10,30) if len(params)==5 else params[5:7]
    deck=event.change(base,offset,released*1000,ramp*1000,True)
    deck=contact(deck,r,q,opened)
    key=dict(dc_mV=offset,resistance_ohm=r,charge_pC=q,release_ms=released,ramp_ms=ramp,
             path_opens_ms=opened,step_us=step,deck_hash=rm.fixture_hash(deck))
    cache=folder/('preset-'+sha256(json.dumps([inputs,key]).encode()).hexdigest()[:19]+'.json')
    if cache.exists():
        row=json.loads(cache.read_text())
        assert row['key']==key
        return row
    print('start',params,flush=True)
    row=dict(key=key,data=record(deck,step,r,opened,released,ramp))
    cache.write_text(json.dumps(row,allow_nan=False))
    print('peak',params,row['data']['release']['peak_V']['speaker'],row['data']['at_release']['signal'],
          row['data']['peak_path_A'],flush=True)
    return row


def setup(folder):
    base,leg,vrms=rm.make(rm.original(folder))
    sources={p.name:sha256(p.read_bytes()).hexdigest() for p in
        (Path(__file__),Path(event.__file__),Path(event.jack.__file__),Path(rm.__file__))}
    return base,leg,vrms,sources


def run(folder,indices):
    base,leg,vrms,sources=setup(folder)
    rows=[run_one(folder,base,GRID[i],sources) for i in (indices or range(len(GRID)))]
    if not indices:
        result=dict(hardware_verified=False,release=False,sources=sources,leg_ohm=leg,vrms=vrms,
            scope='J4 insertion. Both receivers held before connection. Shunt ACIN to the original EQMID node while the coupling capacitor charges. Open after 10 ms and compare both receiver releases after 30 ms. Changes from 90 us. No hardware or acoustic limit. A zero path value omits the branch.',
            rows=rows)
        (event.E/'jack-preset.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),[int(k) for k in sys.argv[2:]])
