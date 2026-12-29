"""Independent ngspice replay of CB-183. Keep bus shorts separate from monitor surrogates."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import re
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
AUX=ROOT.parent/'aux-supply'
sys.path[:0]=[str(AUX/'tools'),str(ROOT.parent/'tools')]
import check_u5_discharge as old
import spice_runtime as sp

HISTORY=json.loads((AUX/'results/u5-discharge.json').read_text())
TIME=.0100005


def card(folder):
    binary=(folder/'b340').read_bytes()
    assert sha256(binary).hexdigest()==HISTORY['B340LA_model_sha256']==old.MODEL_SHA
    return '.MODEL DI_B340LA '+binary.decode().split('.MODEL DI_B340LA ',1)[1].strip()


def baseline(model,n,fault,bus,load):
    # Capture the old native source through its measurement boundary. Re-evaluate all values.
    original=[]
    class Captured(Exception):
        pass
    def receive(deck,*args):
        original.append(deck)
        raise Captured
    with patch.object(old,'solve_deck',receive):
        try:
            old.simulate(model,(n,fault,bus,load))
        except Captured:
            pass
    assert len(original)==1
    d=original[0].split('.options plotwinsize')[0]
    # Translate LTspice's behavioral limit function into explicit clipping for ngspice.
    values=[('20*(5-V(out))','1.5'),('(V(inp)-V(out)-0.5)/1.5','1'),('V(inp)/3','1'),('V(out)/2.5','1')]
    for expr,maximum in values:
        before=f'limit({expr},0,{maximum})'
        assert d.count(before)==1
        d=d.replace(before,f'min(max({expr},0),{maximum})')
    return d


def finite(deck,rise_ns,center=TIME):
    if not rise_ns:return deck
    sec=rise_ns*1e-9
    d=deck.replace('10m 0 10.001m 1',f'{center-sec/2:.15g} 0 {center+sec/2:.15g} 1')
    def switch(m):
        name,a,b=m.groups()
        return f'B{name} {a} {b} I=v({a},{b})*(1p+(100-1p)*v(trip)^2*(3-2*v(trip)))'
    return re.sub(r'(?m)^S(\w+) (\S+) (\S+) trip 0 SHORT$',switch,d)


def solve(d,names,stop=.030,step=2.e-6,compact=False,shunt=1e-12):
    deck=d+f'.options method=gear maxord=2 cshunt={shunt} bypass=0 reltol=1e-4 abstol=1e-11 vntol=1e-7 itl4=500\n.temp 27\n.end\n'
    if compact:
        deck=re.sub(r'PWL\(0 0 5m (\S+)\)',r'\1',deck)
        deck=deck.replace('10m 0 10.001m 1','100u 0 100.1u 1')
    vector=['v('+n+')' if '(' not in n else n for n in names]
    sp.load(deck)
    try:
        sp.cmd('save '+' '.join(vector))
        sp.cmd(f'tran {step} {stop} 0 {step}')
        t=np.asarray(sp.vector('time'))
        assert t[-1]>=stop-1.e-11 and np.all(np.diff(t)>0),sp.logs[-5:]
        w={n:np.asarray(sp.vector(k.lower())) for n,k in zip(names,vector)}
        assert all(np.isfinite(x).all() for x in w.values())
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    return t,w,sha256((deck+str(step)+str(stop)).encode()).hexdigest()


def replay(model,row):
    n,f,b,l=[row[k] for k in ('series_devices','fault','bus_V','load_A')]
    d=baseline(model,n,f,b,l)
    failures=[]
    for slew in [0.,1.,10.,100.]:
        try:
            t,v,h=solve(finite(d,slew),['out','inp','@dinternal[id]'])
            break
        except AssertionError as problem:
            if 'timestep too small' not in str(problem).lower():raise
            failures.append(slew)
    else:
        raise RuntimeError((n,f,b,l,failures))
    use=t>=.010
    rev=v['out']-v['inp']
    current=v['@dinternal[id]']
    new=dict(pre=float(np.interp(.0099,t,v['out'])),final=float(np.interp(.029,t,v['out'])),
       peak=float(max(v['out'][use])),reverse_V=float(max(rev[use])),
       junction_A=float(max(current[use])),junction_J=float(np.trapezoid(np.maximum(rev[use]*current[use],0.),t[use])))
    diff={k:abs(val-row[k]) for k,val in new.items()}
    assert 4.98<new['pre']<5.01
    return dict(n=n,slew_ns=slew,incomplete_ns=failures,fault=f,bus=b,load=l,new=new,prior={k:row[k] for k in new},delta=diff,
           ngspice=h,prior_hash=row['deck_sha256'],sample_count=len(t))


def main(folder):
    model=card(folder)
    comparisons=[]
    for row in HISTORY['cases']:
        r=replay(model,row)
        comparisons.append(r)
        print(r['fault'],r['bus'],r['load'],r['new']['peak'],r['delta']['peak'],flush=True)
    data=dict(hardware_verified=False,device_sha256=old.MODEL_SHA,
      method='Use the original source-only regulator on the prior 10 and 9.1 ohm feed. Translate behavioral clipping and solver syntax. Allow 1 pF at every node for the integration, so this is a cross-check. Where an ideal switch stops the solver, replace only that contact with the stated smooth conductance at the same nominal center. Compare directly with LTspice.',
      max_delta={k:max(r['delta'][k] for r in comparisons) for k in comparisons[0]['delta']},rows=comparisons)
    print(data['max_delta'])
    (ROOT/'evidence/u5-original.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
