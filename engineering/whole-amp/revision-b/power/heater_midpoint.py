"""Stress both floating heater midpoint networks and the high-voltage elevation divider.

Use the same DC heater span as the converter study. Keep one resistor fault at a time.
"""
from pathlib import Path
from itertools import product
from hashlib import sha256
from math import isclose
import json

REV=Path(__file__).resolve().parents[1]
ROOT=REV.parents[2]
HIGH=ROOT/'engineering/component-selection/heater-divider-rating/results/resistor-only-reference.json'
LOADED=REV.parent/'tools/check_five_volt_heater_feed.py'
OUTPUT=REV.parent/'simulation/el34-heater-ballast.json'
PARTS='https://yageogroup.com/content/Resource%20Library/Datasheet/YAGEO-MFR_DATASHEET.pdf'
SPAN=12.6
LEAK=1e-5
TEMP=100
COLD=105000
BMAX=300
MID_ERROR=.02
BASE=100000


def parallel(r,s):
    return 1/(1/r+1/s)


def arm(strings,ohms):
    return 1/sum(1/(ohms*n) for n in strings)


def power_bound(a,b,r,t,v,leak):
    """Check worst survivor over continuous temperature and tolerance intervals.

    Other same-side strings at high resistance increase terminal voltage.
    Opposite arm at low resistance and leakage into the load maximize stress.
    Maximize r/(r+other)^2 at the stationary point or a permitted endpoint.
    """
    lo,hi=r*(1-t),r*(1+t)
    cases=[]
    for i,(leg,other) in enumerate(((a,b),(b,a))):
        opposite=arm(other,lo)
        for n in set(leg):
            leftover=list(leg)
            leftover.remove(n)
            rt=parallel(arm(leftover,hi),opposite) if leftover else opposite
            vt=rt*(v/opposite+leak)
            burden=rt+lo*(n-1)
            effective=min(max(burden,lo),hi)
            cases.append(dict(side=i,string=n,r=effective,
                W=vt**2*effective/(burden+effective)**2,
                V=vt*hi/(burden+hi)))
    return dict(worst=max(cases,key=lambda x:x['W']),highest_V=max(x['V'] for x in cases))


def arrangements(pairs):
    good=[2]*pairs
    return {'healthy':(good,good),'open':(good[1:],good),'short':([1]+good[1:],good)}


def limits(strings,ohms,t,v,leak):
    a,b=strings
    lo,hi=sorted([arm(a,ohms),arm(b,ohms)])
    frac=hi*(1+t)/(hi*(1+t)+lo*(1-t))
    high=max(lo,hi)*(1+t)
    check=power_bound(a,b,ohms,t,v,leak)
    return dict(arm_ohm=[lo,hi],ratio=frac,arm_max_ohm=high,source_max_ohm=parallel(lo,hi)*(1+t),
        min_current_A=v/((lo+hi)*(1+t)),max_current_A=v/((lo+hi)*(1-t)),
        heat_W=check['worst']['W'],stress=check)


def numerical(span,r):
    # Separate direct check over all 8-body corners and 16 possible individual failures.
    rows={}
    for failure in ['healthy','short','open']:
        samples=[]
        for k in ([-1] if failure=='healthy' else range(8)):
            for bits in product((-1,1),repeat=8 if k==-1 else 7):
                v=[r*(1+MID_ERROR*x) for x in bits]
                if k!=-1:v.insert(k,float('inf') if failure=='open' else 0)
                p=[sum(v[i:i+2]) for i in range(0,8,2)]
                l,u=parallel(*p[:2]),parallel(*p[2:])
                m=span*l/(l+u)
                currents=[(m if i<2 else span-m)/q for i,q in enumerate(p)]
                peak=max(x*currents[i//2]**2 for i,x in enumerate(v) if x!=float('inf'))
                samples.append((peak,max(m,span-m)/span))
        rows[failure]=dict(count=len(samples),W=max(q[0] for q in samples),ratio=max(q[1] for q in samples))
    return rows


def low(r,span,nom):
    # The output network uses RMS heating. Its peak insulation remains a separate waveform check.
    rows={}
    comparisons=numerical(span,r)
    for state,paths in arrangements(2).items():
        s=limits(paths,r,MID_ERROR,span,LEAK)
        q=comparisons[state]
        assert isclose(q['ratio'],s['ratio']) and q['W']<=s['heat_W']+1e-13
        s.update(corners=q,hot_limit_check=s['heat_W']<=thermal(.5,TEMP))
        assert s['hot_limit_check']
        rows[state]=s
    return dict(each_ohm=r,high_span_V=span,nominal_span_V=nom,
        nominal_A=nom/(2*r),nominal_W=nom**2/(2*r),cases=rows)


def thermal(rated,ambient):
    assert 70<=ambient<=155
    return rated*(155-ambient)/85


def high(pre,ref):
    old=ref['candidates']['preferred_six_string_100k']['cases'][0]
    assert old['resistor_total_tolerance']==.05
    out=[]
    for high_name,a in arrangements(6).items():
        s=limits(a,BASE,.05,BMAX,LEAK)
        baseline=next(x for x in old['states'] if x['state']=={'healthy':'normal','short':'one_short','open':'one_open'}[high_name])
        assert isclose(s['heat_W'],baseline['single_resistor_stress']['max_W_case']['W'])
        assert isclose(s['ratio'],baseline['worst_fraction_of_rail'])
        for low_name,z in pre['cases'].items():
            if high_name!='healthy' and low_name!='healthy':continue
            # Either end of the heater can be the far end. Do not assume an AC benefit.
            mid=z['arm_max_ohm']
            r=s['source_max_ohm']+mid
            endpoint=pre['high_span_V']*z['ratio']
            hk=s['ratio']*BMAX+LEAK*r+endpoint
            cold=COLD+mid+s['arm_max_ohm']
            assert cold<150000 and hk<180 and s['heat_W']<thermal(.5,TEMP)
            out.append(dict(elevation=high_name,midpoint=low_name,bounds=s,
                  endpoint_V=endpoint,source_ohm=r,hk_V=hk,margin_V=180-hk,return_ohm=cold,
                  displacement_uA=(180-hk)/r*1e6))
    return out


def run():
    ref=json.loads(HIGH.read_text())
    assert '4*.15+12.6/400' in LOADED.read_text()
    assert ref['electrical_limits']['ECC83S_hk_max_V']==180
    pre=low(200,13.86,SPAN)
    out=low(100,8.,6.3)
    assert isclose(pre['nominal_A'],.0315) and isclose(out['nominal_A'],.0315)
    check=high(pre,ref)
    hot=max(v['bounds']['heat_W'] for v in check)
    old=SPAN/200
    new=pre['nominal_A']
    results=dict(hardware_verified=False,sources={str(f.relative_to(ROOT)):sha256(f.read_bytes()).hexdigest() for f in [HIGH,LOADED,OUTPUT]},
        rule='Two equal strings per midpoint arm. Two equal resistors per string. No intentional capacitor. Six strings of two per high arm. Count one failed resistor total. Bound extremes separately.',
        preamp=pre,output=out,insulation=check,
        old=dict(midpoint_A=old,heat_each_W=SPAN**2/400,short_other_W=SPAN**2/100,
            initial_heater_W=SPAN*(.600+old),model_heater_W=SPAN*(.600+new),overload_W=SPAN*(old-new)),
        part_screen=dict(source=PARTS,each_W_at_70C=.5,each_W_at_100C=thermal(.5,100),
            each_W_at_125C=thermal(.5,125),peak_elevation_W=hot,max_local_C_at_rating=155-85*hot/.5,
            local_design_C=TEMP,midpoint_error=MID_ERROR,elevation_error=.05),
        limits='Trial span only. An 8 V RMS heat calculation does not bound peaks. Do not combine faults. Reject shared-wire opens, common shorts and temperature or leakage excursions pending separate checks. Check stored charge, tube voltage, wiring loss, heater startup and converter performance on actual hardware.')
    target=REV/'evidence/heater-midpoint.json'
    target.write_text(json.dumps(results,indent=1,allow_nan=False)+'\n')
    print(results['old'],results['part_screen'])
    print('HK',[(x['elevation'],x['midpoint'],x['hk_V'],x['return_ohm'],x['displacement_uA']) for x in check])
    for q in (pre,out):print('low',q['each_ohm'],[(k,z['heat_W'],z['max_current_A']) for k,z in q['cases'].items()])


if __name__=='__main__':run()
