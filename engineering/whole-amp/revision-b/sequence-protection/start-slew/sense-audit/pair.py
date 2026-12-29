"""Challenge two physically separate sense strings using the selected receiver model."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'independent'))
import guard_trial as g
import watch_cases

def jobs():
    for kind,p in watch_cases.cases():
        if kind=='voltage':
            for fault in ('healthy','open_A','open_B','short_low_A','high_ref_B','blind_both'):
                yield fault,p
            if p['law']==1:
                yield 'jam',dict(p,stuck_open=True)
                yield 'open_A',dict(p,ns=25)
        if kind=='start' and p['event']=='boot':
            yield 'start',p

def model(fault,p):
    d=g.build(p)
    assert 'Sover lat 0 detect reference OVSW' in d and not p.get('oc',False) or fault=='start'
    c=g.CORNERS[p.get('corner',31)]
    old=g.detector(p)
    assert d.count(old)==1
    lines=[]
    for suffix in ('','b'):
        hi=c['hi']/4
        lo=c['lo']
        ref=c['ref']+p.get('od',.020)
        open_top=fault=='blind_both' or fault==('open_B' if suffix else 'open_A')
        if fault=='short_low_A' and not suffix:lo=.001
        if fault=='high_ref_B' and suffix:ref=4.0
        names=['pre',*(f'top{i}{suffix}' for i in range(3)),'detect'+suffix]
        for i in range(4):
            value=1e14 if open_top and i==1 else hi
            lines.append(f'Rupper{i}{suffix} {names[i]} {names[i+1]} {value}')
        lines.extend([f'Rlo{suffix} detect{suffix} 0 {lo}',f'Ileakage{suffix} detect{suffix} 0 {c["leak"]}',
                  f'Cdetect{suffix} detect{suffix} 0 25p',f'Vref{suffix} reference{suffix} 0 {ref}'])
    lines.append('SoverB lat 0 detectb referenceb OVSW')
    return d.replace(old,'\n'.join(lines))

def simulate(fault,p):
    net=model(fault,p)
    sp=g.sp
    dt=p.get('ns',100)*1e-9
    end=p.get('ms',4.)*1e-3
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd('save v(pre) v(load) v(lat) v(detect) v(detectb) v(reference) v(referenceb) v(top0) v(top0b) v(control) i(vsw)')
        sp.cmd(f'tran {dt} {end} 0 {dt}')
        def get(name):
            a=np.array(sp.vector(name))
            assert np.isfinite(a).all()
            return a
        t=get('time')
        assert abs(t[-1]-end)<1e-10 and np.min(np.diff(t))>0 and np.max(np.diff(t))<=dt*1.0001
        def v(n):return get('v('+n+')')
        pre=v('pre')
        current=get('i(vsw)')
        high=g.CORNERS[p.get('corner',31)]['hi']/4
        flow=(v('load')-pre)/646-pre/111000-(2*pre-v('top0')-v('top0b'))/high
        error=abs(float(np.trapezoid(flow,t)-45e-6*(pre[-1]-pre[0])))
        assert error<1e-7,error
        def first(x):
            i=np.flatnonzero(x)
            return None if len(i)==0 else float(t[i[0]]*1e6)
        a=first(v('detect')>=v('reference'))
        b=first(v('detectb')>=v('referenceb'))
        trips=[i for i in (a,b) if i is not None]
        on=np.flatnonzero(abs(current)>=100e-6)
        off=None if not len(on) or on[-1]+1==len(t) else float(t[on[-1]+1]*1e6)
        delay=off-min(trips) if off is not None and trips else None
        peak=float(pre.max())
        final=float(v('lat')[-1])
        if fault=='start':
            assert not trips and final>.95 and v('control')[-1]>2
        elif fault in ('jam','blind_both'):
            assert peak>300 and off is None
            assert (fault=='jam')==bool(trips)
        else:
            assert peak<300 and 0<delay<150 and final<.1 and float(np.max(v('lat')[t>off*1e-6]))<.1
            assert (a is None)==(fault in ('open_A','short_low_A'))
            assert (b is None)==(fault in ('open_B','high_ref_B'))
        return dict(test=fault,case=p,deck=hashlib.sha256(net.encode()).hexdigest(),peak_V=peak,
            points=len(t),end_s=float(t[-1]),step_s=float(np.max(np.diff(t))),a_us=a,b_us=b,
            channel_off_us=off,delay_us=delay,last_latch_V=final,charge_error_C=error)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    rows=[]
    for f,p in jobs():
        result=simulate(f,p)
        rows.append(result)
        print(len(rows),f,result['peak_V'],result['delay_us'],flush=True)
    out=HERE/'evidence/pair.json'
    doc=dict(rows=rows,hardware_verified=False,release=False)
    if sys.argv[-1]=='--save':out.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    assert doc==json.loads(out.read_text())
