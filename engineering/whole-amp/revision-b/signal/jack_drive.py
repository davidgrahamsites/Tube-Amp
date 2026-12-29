"""Bound a proposed slow TPA3128D2 MUTE drive and a separate charge contact.

The timing here applies to controlled transfers only. No authority to replace
the independent shunts or stretch the separate fast fault timing.
"""
from itertools import product
from hashlib import sha256
from pathlib import Path
import json
from math import log,exp

E=Path(__file__).resolve().parents[1]/'evidence'
R=(3267.,3333.)
C=(198.e-9,242.e-9)
CURRENT=(-50.e-6,50.e-6)
DRIVE=(3.035,3.465)
LOW=(0.,.100)
LED=(4.75,5.25)
LED_R=(613.8,626.2)


def interval(rc,start,final,threshold):
    f=(threshold-final)/(start-final)
    assert 0<f<1
    t=-rc*log(f)
    assert abs(final+(start-final)*exp(-t/rc)-threshold)<1.e-12
    return t


def driver():
    cases=[]
    for r,c,ih,il,hi,lo in product(R,C,CURRENT,CURRENT,DRIVE,LOW):
        a=lo-r*il
        b=hi-r*ih
        assert -.3<a<.8 and 2.<b<4.
        cases.append(dict(R=r,C=c,I_high_A=ih,I_low_A=il,high_drive_V=hi,low_drive_V=lo,
            low_V=a,high_V=b,assert_s=interval(r*c,a,b,2.),clear_s=interval(r*c,b,a,.8),
            slope_V_per_ms=(b-a)/(r*c)*.001))
    # Use an envelope too. Different endpoints can control different factors.
    rmax=R[-1]
    total=rmax*max(CURRENT)
    a=LOW[0]-total
    b=LOW[1]+total
    x=DRIVE[0]-total
    y=DRIVE[1]+total
    tau=rmax*C[-1]
    slew=(y-a)*.001/(R[0]*C[0])
    rise=interval(tau,a,x,2.)
    fall=interval(tau,y,b,.8)
    assert all(v['assert_s']<=rise+1.e-15 and v['clear_s']<=fall+1.e-15 and
               v['slope_V_per_ms']<=slew+1.e-12 for v in cases)
    assert max(rise,fall)<.002 and slew<10.
    return dict(low_V=[a,b],high_V=[x,y],max_tau_s=tau,envelope_rise_s=rise,
        envelope_fall_s=fall,envelope_slew_V_per_ms=slew,
        maximum_drive_A=max(DRIVE[1]-a,y-LOW[0])/R[0],
        old_edge_V_per_ms=3.3/(.05e-3),trial_edge_V_per_ms=3.3/.6,cases=cases)


def contact():
    pn=LED_R[1]
    # 1.5 V is the maker maximum at the tabulated condition. The proposed sink
    # must keep its own drop below 100 mV. No diode-drop credit in the upper case.
    i_low=(LED[0]-1.50-.10)/pn
    i_high=LED[1]/LED_R[0]
    assert .005<i_low<i_high<.030
    off=.1e-3
    return dict(minimum_A=i_low,upper_A=i_high,max_resistor_W=LED[1]**2/LED_R[0],
        maximum_total_forward_drop_V=LED[0]-pn*.005,
        upper_allowed_off_A=off,charge_ohm=[330*.99,330*1.01+1.25],
        assumed_total_pF=20,connection_remaining_pF=20-18)


def main():
    timing=driver()
    optical=contact()
    total=timing['maximum_drive_A']+optical['upper_A']
    assert .009<total<.010
    data=dict(hardware_verified=False,release=False,driver=timing,contact=optical,
        direct_current_bound_A=total,remaining_from_10mA_A=.01-total,
        scope='±50 uA throughout the transition and the driver output endpoints are stresses. No proven logic buffer, sink, fail-safe state or extra supply credit. Timing covers only the RC pin. Hold the fast clock and two receivers independently.',
        hash=sha256(Path(__file__).read_bytes()).hexdigest())
    (E/'jack-drive.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    for k in ('envelope_rise_s','envelope_fall_s','envelope_slew_V_per_ms','maximum_drive_A'):
        print(k,timing[k])
    print('additional',total)


if __name__=='__main__':
    main()
