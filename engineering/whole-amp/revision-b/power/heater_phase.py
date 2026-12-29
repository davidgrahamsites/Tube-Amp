"""Stress the proposed minimum heater precharge time at both line frequencies."""
import json
import sys
from itertools import product
from pathlib import Path
from heater_inrush import REV, surge


def sample(line,pre,ac,ang,wait=.7,step=1e-5):
    rated=120 if line<150 else 220
    return surge(rated,line/rated,ang,47000,ac,75,pre,wait,'normal',step)


def run(folder):
    rows=[]
    for line,pre,ac in product((108,132,198,242),(.646,.68,.714),(30,36,40)):
        group=[sample(line,pre,ac,a) for a in range(0,180,30)]
        rows.extend(group)
        print(line,pre,ac,max(r['peak_A'] for r in group),max(r['peak_at_command_A'] for r in group),
              max(r['pre_J'] for r in group),min(r['before_bypass_min_V'] for r in group),flush=True)
        (folder/'heater-phase.json').write_text(json.dumps(rows))
    # A timer does not close at a fixed AC phase. Sweep a full additional 60 Hz or 50 Hz cycle.
    gaps=[]
    for line,pre,ac in product((132,242),(.646,.714),(30,40)):
        freq=60 if line<150 else 50
        clock_trials=[sample(line,pre,ac,90,.7+(i/24)/freq) for i in range(1,25)]
        gaps.extend(clock_trials)
        print('phase',line,pre,ac,max(r['peak_at_command_A'] for r in clock_trials),flush=True)
    selected=[]
    for key,f in (('peak_A',max),('peak_at_command_A',max),('pre_J',max),
                  ('pre_peak_W',max),('i2t_100ms',max),('before_bypass_min_V',min)):
        r=f(rows+gaps,key=lambda r:r[key])
        if r not in selected:selected.append(r)
    close=[]
    for r in selected:
        x=sample(round(r['mains_V']),r['pre_ohm'],r['ac_before_switch_mohm'],r['phase_deg'],r['delay_s'],2e-6)
        close.append({'base':r,'refined':x})
    result=dict(hardware_verified=False,
        scope='Service-start screening. 0.70 s is the first allowed closure, not a recommended timer setting. Use +20% capacitance, high turns and reduced DCR. Include a 3 mΩ switch in addition to the named AC path. Force the warm load 25 ms after command. No contact bounce, core saturation, cold filaments or turnoff. No proof of repeat duty.',
        grid=rows,closing=gaps,refined=close)
    print(len(rows),len(gaps),len(close),flush=True)
    (REV/'evidence/heater-phase.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
