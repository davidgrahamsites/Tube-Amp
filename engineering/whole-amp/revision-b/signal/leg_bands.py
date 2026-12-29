"""Sweep the existing 18 cold calibrations. Verify passive LC substitutions against ngspice."""
from pathlib import Path
from dataclasses import dataclass
import sys
import json
import numpy as np
import leg_linear as a
from leg_linear import SP,snap,rm,read,sha,E,digest
from tune import FREQ
TABLE=E/'leg-linear.json'


def ac(deck,r):
    SP.load(deck)
    try:
        SP.cmd('op')
        SP.cmd('ac lin 200 100 20000')
        def v(k):return np.asarray(SP.vector('v('+k+')'))
        y=v('fx_return')
        u=v('srcp')-v('srcn')
        w=v('legp')-v('legn')
        assert np.max(abs(v('legp')+v('legn')))<2.e-7
        assert np.max(abs(v('srcp')+v('srcn')))<1.e-9
        assert len(u)==len(w)==len(y)==200 and np.isfinite(y).all()
        return abs(y),(u/w-1)/r
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')


def parts(row):
    sign=2*row['request']['edge']-1
    x=row['request']['allowance']
    return 10.*(1+sign*x['inductor']),680.*(1+sign*x['capacitor'])


def ratio(freq,measured,orig,R_new,L_new,C_new):
    # Look past the reference choke into the loaded filter, then put back the new LC.
    # The admittance uses differential voltage and the difference of both leg currents.
    s=2j*np.pi*freq
    before_L,before_C=orig
    y=1/(1/measured-s*before_L*1.e-6)
    z=y+s*(C_new-before_C)*1.e-9
    return abs((1+(a.BASE+s*before_L*1.e-6)*y)/(1+(R_new+s*L_new*1.e-6)*z))


def replace(deck,R,L,C):
    d=a.change(deck,R)
    for side in ('p','n'):
        d=rm.replace(d,'Lfilter'+side,L*1.e-6)
        d=rm.replace(d,'Cfilter'+side,C*1.e-9)
    return d


def band(folder,row,expected,test):
    cold,_,_=snap.deck(folder,row)
    assert row['key']==expected['key']
    gain,y=ac(cold,a.BASE)
    assert np.max(abs(gain[9]-expected['initial']['gain']))<1.e-5
    assert abs(y[9]-complex(*expected['initial']['Y_S']))<1.e-6
    assert ((y.real>0)&np.isfinite(y)).all()
    orig=parts(row)
    tests=[]
    if test:
        for r,l,c in ((.105,6.5,680.),(.155,8.2,470.)):
            d=replace(cold,r,l,c)
            direct,_=ac(d,r)
            result=gain*ratio(FREQ,y,orig,r,l,c)
            err=np.max(abs(result/direct-1))
            assert err<1.e-6,err
            tests.append(dict(R=r,L_uH=l,C_nF=c,error_relative=err,deck=rm.fixture_hash(d)))
    return dict(case=expected['case'],key=expected['key'],original=orig,
                gain=gain.tolist(),real_S=y.real.tolist(),imag_S=y.imag.tolist(),checks=tests)


def gather(folder,check=False):
    root=folder/'t05-ac-bands'
    root.mkdir(exist_ok=True)
    inputs={p.name:sha(p)for p in [TABLE,*map(Path,[__file__,a.__file__,snap.__file__,rm.__file__])]}
    def cache(name,item):
        key=digest([inputs,name])
        file=root/(key[:28]+'.json')
        if not file.exists():
            assert not check
            entry=item()
            tmp=file.with_suffix('.new')
            tmp.write_text(json.dumps(dict(key=key,data=entry),allow_nan=False)+'\n')
            tmp.replace(file)
        result=read(file)
        assert key==result['key']
        return result['data']
    def reference():
        deck=rm.make(rm.original(folder))[0]
        # The reference has the same filter as the historical normalized response calculation.
        gain,_=ac(deck,a.BASE)
        return dict(deck=rm.fixture_hash(deck),gain=gain.tolist())
    control=cache('reference',reference)
    rows=[]
    for j,(src,expected)in enumerate(zip(snap.jobs(folder,['screen']),read(TABLE)['rows'],strict=True)):
        test=(j in [0,7,12])
        item=cache([src['key'],test],lambda:band(folder,src,expected,test))
        rows.append(item)
        print('leg_bands.py',j+1,item['case'],item['gain'][-1],item['checks'],flush=True)
    assert len(rows)==18 and sum(len(x['checks'])for x in rows)==6
    out=dict(inputs=inputs,frequency_Hz=FREQ.tolist(),reference=control,rows=rows,hardware_verified=False,release=False,
        method='Fit only the loaded linear response from 100 Hz through 20 kHz. Normalize at 1 kHz. Check three paired LC and resistance changes with two direct simulations each. No nonlinear or switching claim.')
    file=E/'leg-bands.json'
    if check:assert out==read(file)
    else:file.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':gather(Path(sys.argv[1]),'--check'in sys.argv)
