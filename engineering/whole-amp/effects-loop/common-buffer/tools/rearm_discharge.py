"""CB-095. Measure time to the PA rearm threshold with the source disconnected."""
from itertools import product
from math import log
import json
import numpy as np

from low_line_rail import sp
from output_thermal_budget import RESULTS, read

BRANCHES = {'dedicated':360000, 'cutoff':324490, 'feedback':308490, 'pin_window':309690}


def discharge(cap, opened, incoming):
    # Ignore all semiconductor, dielectric and amplifier discharge currents.
    legs={name:r*1.05 for name,r in BRANCHES.items() if name!=opened}
    equivalent=1/sum(1/r for r in legs.values())
    final=incoming*equivalent
    calculated=equivalent*cap*log((350-final)/(60-final)) if final<60 else None
    deck='Four-film interrupted supply discharge\n'+'\n'.join(f'Rb{n} pa 0 {r}' for n,r in legs.items())
    sp.load(deck+f'\nCb pa 0 {cap} IC=350\nIback 0 pa {incoming}\n.end')
    sp.cmd('save v(pa)')
    sp.cmd('tran .05 200 0 .05 uic')
    time=np.array(sp.vector('time'))
    volts=np.array(sp.vector('v(pa)'))
    assert time[-1]>=200-1e-6
    crossed=np.flatnonzero(volts<=60)
    measured=None
    if len(crossed):
        i=crossed[0]
        measured=float(time[i-1]+(time[i]-time[i-1])*(60-volts[i-1])/(volts[i]-volts[i-1]))
    row=dict(opened=opened,backfeed_uA=incoming*1e6,Req_ohm=equivalent,asymptote_V=final,
             peak_backfeed_for_60_uA=60/equivalent*1e6,analytic_s=calculated,simulated_s=measured,
             after_30s_V=float(np.interp(30,time,volts)),after_200s_V=float(volts[-1]))
    sp.cmd('destroy all')
    return row


if __name__=='__main__':
    cap=read('precharge-stress')['cap_uF']*1e-6
    rows=[discharge(cap,opened,amps*1e-6) for opened,amps in product(
        [None]+list(BRANCHES), (0,10,100,500,700))]
    (RESULTS/'rearm-discharge.json').write_text(json.dumps(dict(cap_F=cap,rows=rows),indent=1)+'\n')
