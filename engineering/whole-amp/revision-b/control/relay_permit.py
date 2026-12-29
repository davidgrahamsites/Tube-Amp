"""Screen relay command gate selection, logic levels and loss of permission."""
from pathlib import Path
from itertools import product
from math import log,exp,isclose
import json

ROOT=Path(__file__).resolve().parents[1]
# TI SCES416O Table 7-1. Order C, B, A. The center input is grounded for AND.
TRUTH=(0,0,1,1,0,1,0,1)
R=22000.0
ERR=.02
LEAK=(5+5+10)*1e-6
HI=5.25
FALL=1.41
RISE=3.33
LIMIT_US=50
CABLE_PF=1000
HIGH_DRIVE=4.0
LOW_DRIVE=.4


def path(legs,cap_pf,current=LEAK):
    r=R*(1+ERR)/legs
    final=current*r
    assert 0<=final<FALL
    t=r*cap_pf*1e-6*log((HI-final)/(FALL-final))
    assert isclose(final+(HI-final)*exp(-t/(r*cap_pf*1e-6)),FALL)
    return dict(healthy_legs=legs,r_ohm=r,Ctotal_pF=cap_pf,leak_uA=current*1e6,final_V=final,
        time_to_falling_limit_us=t,time_left_us=LIMIT_US-t,miss_by_RC_alone=t>=LIMIT_US)


def maps():
    p={x['ref']:x for x in json.loads((ROOT/'evidence/power-packages.json').read_text())['parts']}
    for r in ['R325','R326']:
        assert p[r]['pins']=={'1':'COIL_PERMIT','2':'GND'} and p[r]['value']=='22k'
    for r,s in [('U301','CH'),('U302','REV')]:
        assert p[r]['mpn']=='SN74LVC1G97DBVR'
        assert p[r]['pins']=={'1':'GND','2':'GND','3':s+'_Q','4':s+'_ALLOW','5':'+5V','6':'COIL_PERMIT'}
    results=[]
    for c,x,y in product([0,1],repeat=3):
        channel,wet=(TRUTH[4*c+a] for a in [x,y])
        assert (channel,wet)==(x & c,y & c)
        results.append([c,x,y,channel,wet])
    return results


def run():
    raw_time_ns=R*8e-3*log(.7/.3)
    old=raw_time_ns/(.4*4.75)
    assert old>5 and old>10
    samples=[path(n,cp,lk) for n,cp,lk in product((1,2),(8,100,470,1000,1500,2200),(0,LEAK))]
    assert all(not case['miss_by_RC_alone'] for case in samples if case['Ctotal_pF']<=CABLE_PF)
    assert path(1,1500)['miss_by_RC_alone']
    assert 100000*(1+ERR)*LEAK>FALL and LOW_DRIVE<FALL and HIGH_DRIVE>RISE
    result=dict(hardware_verified=False,revision='Relays, not a protective disconnect',
        sources=['https://www.ti.com/lit/ds/symlink/sn74lvc1g97.pdf','https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf',
                 'https://assets.nexperia.com/documents/data-sheet/74LVC1G08.pdf'],
        rejected=dict(ti_08_rate_limit_ns_per_V=5,nexperia_08_rate_limit_ns_per_V=10,
            demo_slew_ns_per_V=old,demo_drop_ns=raw_time_ns,demo_C_pF=8,alternative_single_100k_final_V=100000*(1+ERR)*LEAK),
        logic_columns=['C','CH_Q','REV_Q','CH_ALLOW','REV_ALLOW'],logic=maps(),
        targets=dict(local_V=[4.75,5.25],at_receiver_low_max_V=LOW_DRIVE,at_receiver_high_min_V=HIGH_DRIVE,
           high_drive_mA=1e3*(HI*2/(R*(1-ERR))+LEAK),single_22k_peak_mW=1e3*HI**2/(R*(1-ERR)),
           max_total_pF=CABLE_PF,open_wire_to_both_gate_outputs_us=LIMIT_US),
        screening=dict(fall_min_V=FALL,rise_max_V=RISE,total_leak_uA=LEAK*1e6,each_r_ohm=R,spread=ERR,
           one_leg_max_pF_for_RC_only=CABLE_PF*LIMIT_US/path(1,CABLE_PF)['time_to_falling_limit_us']),
        working=[path(2,CABLE_PF),path(1,CABLE_PF)],samples=samples,
        exclusions='Check actual thresholds throughout the rail range, leakage, dynamic and brownout currents, wiring and gate delay. The open circuit assumes intact local common and at least one grounded pull-down. A high short, missing common, stuck gate, transistor short or welded contact can defeat the inhibit.')
    (ROOT/'evidence/relay-permit.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(result['targets'],result['working'])


if __name__=='__main__':run()
