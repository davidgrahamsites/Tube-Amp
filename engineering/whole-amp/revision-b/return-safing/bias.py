"""Bound the normal bias, residual charge on C1 and overlap before the first release."""
from itertools import product
from cutoff import switches
from charge import parked

D=(.99,1.01)


def normal(top_leak_uA=27.,pin_nA=10.,follow_mV=2.):
    # Total extra midpoint current includes C2, the switch, the circuit board and the U1B input.
    # For lack of a guaranteed sign allow all this current in either direction.
    b=[]
    for v,r1,r2,k,i in product((14.25,15.75),D,D,(0.,.7),(-1.,1.)):
        a=22e3*r1+k
        z=1/(1/a+1/(22e3*r2))
        b.append((v/a+i*top_leak_uA*1e-6)*z)
    mid=[min(b),max(b)]
    p=pin_nA*1e-9
    add=p*10100+follow_mV*.001
    eq=[mid[0]-add,mid[1]+add]
    # Bound path loading and local input bias drops independently at the worst resistance.
    via_c1=eq[1]/(4.465e6+(.99*(43200+5100)))+p
    offset=via_c1*5151+p*(5151+5544.9+10100)+follow_mV*.001
    out=[eq[0]-offset,eq[1]+offset]
    return dict(total_midpoint_uA=top_leak_uA,pin_nA=pin_nA,follower_mV=follow_mV,
                MID_RAW_V=mid,EQMID_V=eq,from_C1_uA=via_c1*1e6,EQ_OUT_V=out,
                initial_8V1=mid[1]<=8.1,reserve_to_Emax_with_1V_audio_V=9.3-1-out[1],
                min_VA_minus_high_plus_tone_V=9.5418-out[1]-1,
                K2_initial_uA=eq[1]/(.99*(43200+5100))*1e6,
                K2_initial_DIV_step_V=eq[1]*5151/(5151+42768))


def front(source_peak):
    # Bound ACIN after K2 opens. J1 changes up to twice its assigned amplitude.
    # The capacitor state can start at ACIN - J1 or relax toward leakage * R - J1.
    # Require ACIN itself to start within ±9.3 V, R3 side to stay within ±9.3 V.
    r=4.935e6
    acin=max(9.3,r*1.01e-6)+2*source_peak
    return dict(source_peak_V=source_peak,tau_s=r*2.354e-6,ACIN_abs_V=acin,
                K2_abs_V=acin+9.3,under_48=acin+9.3<48.)


def overlap():
    # U2 stays connected during the first edge. Add that edge separately from switch charge.
    shift=switches()['first_300us_drop_V']
    q=parked()
    edge=q['edge_V']
    lo=2.5-1-.05-shift
    hi=3.5+1+.05+shift
    return dict(first_drop_V=shift,connected_pin_V=[lo,hi],after_edge_V=[lo-edge,hi+edge],
                remaining_to_4V7_V=4.7-hi,remaining_to_4V9_V=4.9-hi-edge,
                mean_if_forced_uA=shift/.0003*1.65e-6*1e6)


def result():
    return dict(accepted=normal(10.),stress=[normal(15.),normal(27.),normal(50.)],
                overlap=overlap(),front=[front(i) for i in (10.,15.75)])
