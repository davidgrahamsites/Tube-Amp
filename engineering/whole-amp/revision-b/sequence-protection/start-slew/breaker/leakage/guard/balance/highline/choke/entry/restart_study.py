"""Build the passive cold and restart loads from CB-264 with the parallel B1 bank."""
from pathlib import Path
from itertools import product
import json
from hashlib import sha256
from unittest.mock import patch
from front_study import e, measure, tune, alter
from step_duty import readings
import check_ht_precharge as ht
import check_screen_start_clamp as clamp
import numpy as np

DEFAULT=Path.home()/'Library/Caches/RenegadeEngineering/current/model/us1m'
PROFILES=ht.AMP/'simulation/ht-warm-restart.json'

def cases():
    for v,phase,corner,load in product((132,242,108,198),(0,90),(-1,1),('cold','muted_idle','playing_load')):
        yield v,phase,corner,load

class Captured(Exception):
    pass

def build(case,model,lead=True,resistance=680.,first=1.5,last=3.,scale=1.,closure=.406):
    line,phase,c,load=case
    profiles=json.loads(PROFILES.read_bytes())['profiles_ohm']
    warm=load!='cold'
    start=3. if warm else 0.
    restart=dict(lost_s=2.,restore_s=start,load_ohm=profiles[load]) if warm else None
    selector=120 if line<150 else 220
    resistor=resistance*(1+c*.01)
    step=180*(1+c*.01)
    bank=1+c*.20
    def change(text):
        for old,new in [('C29 main mid','C29 main 0'),('C30 mid 0','C30 main 0')]:
            key=old+f' {220*bank}u'
            assert text.splitlines().count(key)==1
            text=text.replace(key,new+f' {56*bank}u')
        text=alter(text,'Rch',65.4925 if c<0 else 88.6075)
        text=alter(text,'Lch',6.8 if c<0 else 9.2)
        if scale!=1.:
            text=tune(text,scale)
        if lead:
            text=e.entry(text,when=round(start+closure,7),extra=680*(1+c*.01))
        return text
    job=(selector,phase,resistor,last+.006,'timed')
    with patch.object(ht,'sp') as spy:
        spy.load.side_effect=Captured()
        try:
            ht.simulate(job,bank_factor=bank,film_factor=1+c*.1,line_scale=line/selector,
                        restart=restart,stages=[(first+.006,step)],guard_model=model,
                        contact_ohm=.5,charge_probe=measure,supply_change=change)
        except Captured:
            net=spy.load.call_args.args[0]
        else:
            raise RuntimeError('Expected a single circuit')
    return net,start

def run(case,model,lead=True,resistance=680.,first=1.5,last=3.,scale=1.,step=40e-6,closure=.406):
    net,start=build(case,model,lead,resistance,first,last,scale,closure)
    sp=e.simulate.sp
    sp.load(net)
    sp.cmd('save v(htct) v(main) v(heater) v(charge) v(mid0) i(lch) v(screen) i(va) i(vb) i(vt)'+(' v(junction)' if lead else ''))
    end=start+last+.1
    sp.cmd(f'tran {step} {end} 0 {step} uic')
    ts=np.asarray(sp.vector('time'))
    assert abs(ts[-1]-end)<1e-8 and np.min(np.diff(ts))>0,sp.logs[-5:]
    ix=ts>=start
    t=ts[ix]-start
    def read(k):
        return np.asarray(sp.vector(k))[ix]
    hz=60 if case[0]<150 else 50
    main=read('v(main)')
    drop=read('v(charge)')-main
    coil=read('i(lch)')
    times=[.08,round(closure-.006,6),round(closure+.054,6),first,last]
    marks=[measure(t,read('v(htct)'),read('v(heater)'),drop,hz,s) for s in times]
    tgrid=np.arange(0.,last+.1,20e-6)
    n=round(1/(hz*20e-6))
    def wind(name):
        v=np.interp(tgrid,t,read(name))
        return float(max(np.sqrt(np.maximum(0.,ht.rolling(v*v,n)))))
    r=max(wind(name) for name in ('i(va)','i(vb)','i(vt)'))
    factor=1+case[2]*.01
    duty=readings(t,read('v(junction)')-main if lead else np.zeros_like(main),
                  drop,read('v(mid0)')-main,coil,hz,
                  (resistance*factor,680*factor,180*factor),(closure,first+.006,last+.006),
                  mode='working' if lead else 'open')
    return dict(case=list(case),n=len(t),marks=marks,duty=duty,peak_A=max(abs(coil)),
                max_cycle_A=r,before_A=max(abs(coil[t<times[1]])),step_s=step,
                main_V=main[0],screen_V=max(read('v(screen)')),
                sha256=sha256(net.encode()).hexdigest())

def key(i):
    return e.HERE/f'restart-{i:02d}.json'

if __name__=='__main__':
    import sys
    assert __debug__
    i=int(sys.argv[1])
    row=run(list(cases())[i],clamp.read_model(DEFAULT),step=float(sys.argv[2]))
    text=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if sys.argv[3:]==['--save']:
        key(i).write_text(text)
    assert text==key(i).read_text()
    print(i,row['case'],row['peak_A'],row['max_cycle_A'],[round(m['peak_V'],2)for m in row['marks']])
