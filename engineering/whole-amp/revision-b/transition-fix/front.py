"""Exercise the small-signal input circuit only. No PWM power stage or transformer rerun."""
from pathlib import Path
import sys
import hashlib
import json
import numpy as np

D=Path(__file__).resolve().parent
R=D.parent
W=R.parent
PROJECT=W.parents[1]
MODEL=Path.home()/'Library/Caches/RenegadeEngineering/current/model'
sys.path.insert(1,str(W/'tools'))
import spice_runtime as sp
OPA=PROJECT/'engineering/solid-state-reverb/simulation/models/OPAx134.LIB'
DEST=D/'front.json'


def source(side):
    if side not in ('half','light','high'):raise ValueError(side)
    name='heavier-1' if side=='half' else 'lighter-2'
    return MODEL/'t05-e/half-all/board-pulses'/f'half-all-{name}.cir'


def deck(side,supply,peak,mode='run',hz=20000.,series=22.5,capacitor=470.,rpark=4.7e6):
    source_text=source(side).read_text()
    net=source_text[source_text.index('.include "'+str(OPA)):source_text.index('.nodeset v(eqref)')]
    net='\n'.join(row for row in net.splitlines() if not row.startswith(('RBLEED ','VMON ')))
    assert '.include "'+str(MODEL/'tlv') in net
    assert 'Xmid bias5 eqmid' in net and 'Rmidlimit eqref bias5 10000' in net and net.count('Ceqchip ')==net.count('Reqchip ')==1
    def val(n):return float(next(x for x in net.splitlines() if x.startswith(n+' ')).split()[-1])
    rc,ri=val('Ceqchip'),val('Reqchip')
    old=next(k for k in net.splitlines() if k.startswith('Bpedal '))
    net=net.replace(old,f'Vtest pedal 0 DC 0 AC 1 SIN(0 {peak} {hz})')
    net=net.replace('Veqsense eqv pos15 0',f'Veqsense eqv 0 {supply}')
    net=net.replace('Ceqchip eq2_out signal ','Ceqchip eq2_out parkp ').replace('Reqchip signal 0 ','Reqchip linp bias3 ')
    net+=f'\nVref3 bias3 0 3\nC11eq 0 parkn {rc}\nRchipn linn bias3 {ri}\n'
    if mode=='E':
        net+='RshortP parkp linp 1m\nRshortN parkn linn 1m\n'
    elif mode=='run':
        net=net.replace('Requpper eqv eqref 22k','Rcontact eqv cmd7 1\nCcontact eqv cmd7 150p\nRequpper cmd7 eqref 22k')
        net+='RparkUP eqv vpk 86.4k\nRparkDN vpk 0 21.6k\n'
        for x in 'pn':
            net+=f'Rhold{x} park{x} vpk {rpark}\nRleak{x} lin{x} vpk {rpark}\n'
            net+=f'Rswitch{x} park{x} lin{x} {series}\nCsw{x} park{x} lin{x} 2.5p\nCpin{x} lin{x} 0 {capacitor}p\n'
    else:raise ValueError(mode)
    ref=supply/2
    net+='.nodeset '+ ' '.join(f'v({v})={ref}' for v in 'bias5 eqmid acin pad sumlp pluslp eq2_out'.split())
    net+=' v(parkp)=3 v(parkn)=3 v(linp)=3 v(linn)=3 v(eqref)='+str(ref)+'\n'
    net+='.nodeset v(tip)=0 v(input6)=0 v(invlow)=0 v(low)=0\n'
    net+='.nodeset v(xfilter.clamp)=7.5 v(xmid.clamp)=7.5 v(xlow.n4200302)=0\n'
    d=net.splitlines()
    d.insert(0,'T05-E return front end, offline sensitivity only')
    d.append('.end')
    return '\n'.join(d)


def solve(net,command,signals):
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd('optran 1 0 0 0 0 0')
        sp.cmd('option itl1=100 itl4=300 method=gear')
        sp.cmd('save '+' '.join('v('+v+')' for v in signals)+' i(veqsense)')
        sp.cmd(command)
        issues=[s for s in sp.logs if any(x in s.lower() for x in ['aborted','unknown node','gmin stepping','error:','failed','singular','source stepping'])]
        assert not issues,issues[-3:]
        data={v:np.array(sp.vector('v('+v+')'))for v in signals}
        data['A']=-np.array(sp.vector('veqsense#branch'))
        data['x']=np.array(sp.vector('frequency' if command.startswith('ac') else 'time')).real
        assert all(np.isfinite(a).all() and a.shape==data['x'].shape for a in data.values())
        return data
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def tran(net,hz,steps=240,cycles=6):
    end=cycles/hz
    step=1/(steps*hz)
    q=solve(net,f'tran {step:.12g} {end:.12g} 0 {step:.12g}',
        ('linp','linn','eq2_out','eqmid','bias5','low','pluslp','pedal'))
    assert abs(q['x'][-1]-end)<1.e-9
    mask=q['x']>=end-1/hz
    x=np.linspace(end-1/hz,end,1025)
    y=np.interp(x,q['x'],q['linp']-q['linn'])
    def amp(z):
        return float(2*hz*abs(np.trapezoid(z*np.exp(2j*np.pi*hz*x),x)))
    fundamental=amp(y)
    return dict(points=int(mask.sum()),minimum_V=float(q['eq2_out'][mask].min()),
        maximum_V=float(q['eq2_out'][mask].max()),bias_V=float(q['bias5'][mask].mean()),
        LINP_min_V=float(q['linp'][mask].min()),LINP_max_V=float(q['linp'][mask].max()),
        largest_input_V=float(abs(q['low'][mask]).max()),amplitude_V=float(np.ptp(y)/2),
        fundamental_V=fundamental,
        start_V={k:float(q[k][0])for k in ('bias5','eq2_out','eqmid','low','linp','linn')},
        current_mA=float(1000*hz*np.trapezoid(np.interp(x,q['x'],q['A']),x)))


def ac(net):
    g=solve(net,'ac dec 100 20 20000',('linp','linn','eq2_out','eqmid','low'))
    assert 5<abs(g['low'][0])<7
    f=g['x']
    y=g['linp']-g['linn']
    def at(h):
        return np.interp(np.log(h),np.log(f),y)
    return np.asarray([at(h)for h in (20,1000,20000)]),float(abs(y).max())


def compare(side,supply,peak):
    a=deck(side,supply,peak,'E')
    b=deck(side,supply,peak,'run')
    av,maximum=ac(a)
    bv,newmax=ac(b)
    ratio=abs(bv/av)
    def r(n):return float(next(k for k in b.splitlines()if k.startswith(n+' ')).split()[-1])
    r1,r2=r('RLOW1'),r('RLOW2')
    revised=r2/((1+r2/r1)/ratio[1]-1)
    tuned=b.replace(f'RLOW1 invlow 0 {r1}',f'RLOW1 invlow 0 {revised:.12g}')
    assert tuned!=b
    cv,_=ac(tuned)
    return dict(E_gain=abs(av).tolist(),run_gain=abs(bv).tolist(),run_error_pct=(100*(ratio-1)).tolist(),
        trim_before_ohm=r1,trim_after_ohm=revised,trim_error_pct=(100*(abs(cv/av)-1)).tolist(),
        phase_shift_deg=np.angle(bv/av,deg=True).tolist(),max_linear_V=[maximum*peak,newmax*peak],
        pilot=side=='high',supply_V=supply,pedal_V=peak)


def signed():
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    paths=[OPA,MODEL/'tlv',Path(__file__),Path(sp.__file__)]+[source(s)for s in ('half','high')]
    return {p.name:sha(p)for p in paths}


def run():
    data=dict(scope='Input path only. Fixed 3 V bias after start.',release=False,
        operation_authorized=False,hardware_verified=False,sha=signed(),ac_Hz=[20,1000,20000],ac={},wave={})
    for side,v,p in [('half',15.,1.35),('light',15.,1.35),('high',15.75,1.4175)]:
        data['ac'][side]=compare(side,v,p)
        print('front.py',side,data['ac'][side]['trim_error_pct'],flush=True)
        for f in [1000,20000]:
            for state in ('E','run'):
                a=deck(side,v,p,state,f)
                row=tran(a,f)
                assert abs(row['start_V']['eqmid']-v*.5)<.002 and abs(row['start_V']['eq2_out']-v*.5)<.004
                data['wave'][f'{side}_{f}_{state}']=row
                print('front.py',side,state,f,row['fundamental_V'],flush=True)
    return data


if __name__=='__main__':
    if sys.argv[1:]!=['--solve']:raise SystemExit('Explicit --solve required for the saved ngspice trial')
    DEST.write_text(json.dumps(run(),indent=1,allow_nan=False)+'\n')
