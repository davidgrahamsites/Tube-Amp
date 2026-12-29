"""Bound parallel capacitor current sharing for an imposed bank current.
Test nonidentical RLC paths, resistance faults and independent bleed alternatives.
"""
from hashlib import sha256
from itertools import product
from math import pi,sqrt,isclose
from pathlib import Path
import json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
SPEC=ROOT.parents[1]/'component-selection'/'current-build'/'full-rail-capacitor-samples.json'
C_MIN=44.8e-6
CAPS=(44.8e-6,56e-6,67.2e-6)
LINES=(108,120,132,198,220,235.4,242)


def gain(rmin,lmax,cmin=C_MIN):
    # For opposite signs the smaller reactance is at most sqrt(Lmax/Cmin).
    # If sharing exceeds unity, reducing either resistance to rmin increases the bound.
    s=sqrt(lmax/cmin)/(2*rmin)
    trace=1.25+s*s
    k=sqrt(.5*(trace+sqrt(trace*trace-1)))
    direct=np.linalg.svd(np.array([[.5,0.],[s,1.]]),compute_uv=False)[0]
    assert isclose(direct,k,rel_tol=1e-12)
    return k


def transfer(f,legs):
    w=2*pi*f
    za,zb=(r+1j*(w*l-1/(w*c)) for r,l,c in legs)
    i=zb/(za+zb)
    assert np.max(np.abs(i+za/(za+zb)-1))<1.e-10
    return abs(i)


def peak(legs):
    # Scale by (omega/100000)^2 so the quadratic coefficients have comparable size.
    def poly(r,l,inv):
        a=l*1.e5
        b=inv*1.e-5
        return a*a,r*r-2*a*b,b*b
    (r,l,c),(u,v,w)=legs
    a,b,d=poly(u,v,1/w)
    e,g,h=poly(r+u,l+v,1/c+1/w)
    roots=np.roots([a*g-e*b,2*(a*h-e*d),b*h-g*d])
    hz=[50.]+[float(np.sqrt(z.real)*1.e5/(2*pi)) for z in roots if abs(z.imag)<1.e-10 and z.real>0.]
    asym=v/(l+v) if l+v else u/(r+u)
    candidates=[(asym,None)]+[(float(transfer(f,legs)),f) for f in hz if f>=50.]
    value,f=max(candidates,key=lambda z:z[0])
    return value,f


def paths(rmin,lmax):
    worst=None
    limit=gain(rmin,lmax)
    arms=list(product((rmin,.5,7.5),(0.,lmax/2,lmax),CAPS))
    freq=np.geomspace(50,1.e7,321)
    for pair in product(arms,repeat=2):
        ratio,f=peak(pair)
        test=float(np.max(transfer(freq,pair)))
        assert test<ratio+1.e-9 and ratio<limit+1.e-9,(pair,ratio,limit,test)
        if worst is None or ratio>worst['gain']:
            worst=dict(gain=ratio,at_Hz=f,arms_ohm_H_F=pair)
    return dict(rmin_ohm=rmin,lmax_H=lmax,limit=limit,endpoint_cases=len(arms)**2,example=worst)


def bleed(bank,lanes,series,state):
    functioning=series-1 if state=='short' else series
    active=lanes-1 if state=='open' else lanes
    # High value nearest an individual part voltage limit. Test both resistance limits for heating.
    rlo,rhi=209000.,231000.
    if active==0:return dict(setting_V=bank,state=state,drain_open=True,open_gap_V=bank)
    powers=[bank**2*r/(r+(functioning-1)*rlo)**2 for r in (rlo,rhi)]
    if functioning>1:
        match=(functioning-1)*rlo
        if rlo<=match<=rhi:powers.append(bank**2/(4*match))
    volts=bank*rhi/(rhi+(functioning-1)*rlo)
    equivalent=220000./((active-1)/series+1/functioning)
    return dict(setting_V=bank,state=state,drain_open=False,open_gap_V=bank if state=='open' else 0.,
                effective_nominal_ohm=equivalent,working_V=volts,power_W=max(powers),
                normal_working_voltage=volts<=500,meets_two_W_at_70C=max(powers)<=2.,
                meets_derated_at_100C=max(powers)<=2.*55/85)


def lines(files):
    output=[]
    for p in files:
        d=json.loads(p.read_text())
        assert d['hardware_verified'] is False and d['checks']['meets_25W']
        rows=d['runs'][-2:]
        assert [r['steps_per_cycle'] for r in rows]==[128,256]
        assert abs(rows[0]['input_mVpk']-rows[1]['input_mVpk'])<1e-9
        current=[]
        for row in rows:
            block=row['last_four_100ms'][-1]['bank_and_pass']
            current.append(2*block['equal_56uF_each_A']['AC_rms'])
        output.append(dict(file=p.name,sha256=sha256(p.read_bytes()).hexdigest(),
                   total_AC_rms_A=current,change_A=current[-1]-current[0]))
    return output


def run():
    spec=json.loads(SPEC.read_text())
    can=next(r for r in spec['candidates'] if r['mpn']=='600MXH56MEFCSN22X35')
    limit=can['rated_ripple_A_rms_at_105C_100_and_120Hz']*min(spec['rubycon_frequency_multipliers'].values())
    assert isclose(limit,.52)
    raw=[E/f'playing-{n}.json' for n in LINES]
    sources=lines([p for p in raw if p.exists()]+sorted(E.glob('combined-*.json')))
    assert len(sources)>=1
    worst=max(max(r['total_AC_rms_A']) for r in sources)
    rows=[]
    for r,l in ((.05,100e-9),(.05,250e-9),(.05,500e-9),(.05,1e-6),(.01,1e-6),(.01,100e-9)):
        q=paths(r,l)
        q.update(allowable_bank_ripple_A=limit/q['limit'],bound_A=q['limit']*worst,
                 under_limit=q['limit']*worst<=limit,example_A=q['example']['gain']*worst)
        rows.append(q)
    assert rows[0]['under_limit'] and rows[4]['example_A']>limit
    weld=json.loads((E/'weld.json').read_text())
    peak=max(r['bank_max_raw_V'] for r in weld['rows'])
    stresses=[dict(strings=n,parts_in_series=j,**bleed(v,n,j,mode)) for n,j in ((1,2),(2,4))
               for v,mode in product((480.,peak,600.),('intact','open','short'))]
    return dict(hardware_verified=False,release=False,source=sha256(SPEC.read_bytes()).hexdigest(),
        method='Hold total bank ripple fixed. Sinusoidal components at or above 50 Hz. No mutual inductance, temperature dependence or circulation from other sources. Compare a uniform bound and exact examples with 321 numerical frequencies. Resistance endpoints are study inputs.',
        sources=sources,missing_base=[p.name for p in raw if not p.exists()],minimum_ripple_limit_A=limit,
        max_total_A=worst,esr_at_120Hz_ohm=[.25/(2*pi*120*c) for c in CAPS],
        stored_480V_J=[.5*2*c*480**2 for c in CAPS],one_can_60pct_A=.60*worst,
        legs=rows,bleeds=stresses)


if __name__=='__main__':
    d=run()
    (E/'parallel-ripple.json').write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
    print(len(d['sources']),d['missing_base'],d['max_total_A'],[(r['bound_A'],r['example_A']) for r in d['legs']])
