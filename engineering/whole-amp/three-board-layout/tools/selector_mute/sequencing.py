"""Check unmute permission during cold start and effective delay of the reset output."""
from itertools import product
import json

import numpy as np
from control import TOOLS, pwl, solve
from motion import contacts, optical


def rise(level, delay=0.01):
    return pwl([(0.,0.),(delay,0.),(delay+.02,level)])


def cold(name,dirty):
    rails=dict(v5=rise(5),v12=rise(12),positive=rise(15),negative=rise(-15))
    reset=rise(5,.23)
    if name=='delayed-negative':
        rails['negative']=rise(-15,1.85)
    if name=='negative-absent':
        rails['negative']='0'
    if name=='reset-held':
        reset='0'
    # Impose the requested channel only after clear releases; simulate the LED string and both coils.
    chq=rise(float(dirty and name!='reset-held'),.26)
    t,w=solve(chq,2.2,step=1e-4,reset_gate=True,reset_signal=reset,**rails)
    led=w['vled#branch']
    curve=optical(t,led,'slow')
    _,edges=contacts(t,w['vk2#branch'],'slow')
    ok=next((at for at,v in curve if v==0),None)
    return dict(sequence=name,dirty=dirty,initial_shunted=curve[0][1]==1.,
                coil_contact_events=len(edges),all_contacts_shunted=all(np.interp(edges,*zip(*curve))>=.999),
                led_at_end_mA=float(1000*led[-1]),shunt_fully_open_s=ok,
                shunted_at_end=bool(np.interp(t[-1],*zip(*curve))>=.999))


def reset_delay(fall, lag):
    # Delayed reset assertion cannot source a voltage above the collapsing HC14 supply.
    t0=.025
    rail=pwl([(0,5),(t0,5),(t0+fall,0)])
    # Upper bound on amplitude with the reset driver left high, clipped to its own VCC.
    if lag is None or lag >= fall:
        reset=rail
    else:
        high=5*(1-lag/fall)
        reset=pwl([(0,5),(t0,5),(t0+lag,high),(t0+lag+1e-6,0)])
    t,w=solve('1',.085,reset_gate=True,reset_signal=reset,v5=rail)
    curve=optical(t,w['vled#branch'],'slow')
    _,edges=contacts(t,w['vk2#branch'],'fast')
    end=next((at for at,v in curve if v==1),None)
    return dict(rail_fall_ms=1000*fall,assertion_lag_ms=1000*lag if lag is not None else None,
                model='U1.8 follows falling VCC until forced low',
                full_shunt_ms_after_loss=1000*(end-t0) if end else None,
                first_contact_ms_after_loss=1000*(edges[0]-t0) if edges else None,
                minimum_shunt_at_contact=float(min(np.interp(edges,*zip(*curve)))) if edges else None)


def main():
    startup=[cold(kind,dirty) for kind,dirty in product(('together','delayed-negative','negative-absent','reset-held'),(False,True))]
    delayed=[reset_delay(fall,lag) for fall,lag in product((5e-6,.02),(.00001,.0001,.001,.005,None))]
    assert all(row['initial_shunted'] for row in startup)
    result=dict(checkpoint='CB-149',startup=startup,reset_delay=delayed,
                assumptions='20 ms ramps, modeled 50 ohm U1 reset output, externally imposed release, stiff supplies. Amplifier output during undervoltage is outside this control-only screen.')
    (TOOLS.parent/'review/selector-mute-sequencing.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
