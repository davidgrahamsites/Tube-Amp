"""Measure direction at SEND for the eight Main slots that precede the loop.

RV9 is after SEND and is checked with the power feedback model. Use linear
electrical fraction for each track, never the angle of an audio taper.
"""
from pathlib import Path
import sys
import json
import numpy as np
from drive_feed import f,b,rewrite


def channel_setting(ref,turn):
    # The MID control uses the top-to-wiper segment to increase resistance.
    # The board sees the fixed slot order. Only the external end assignment changes.
    if ref=='RV7':return 1-turn
    return turn


def run(folder):
    d=f.base(folder)
    cap=b.BUDGETS['mixed']
    leads=''.join(f.network(c,c/2,[f'RV{n}']) for n,c in enumerate(cap,1))
    values=[]
    for i in range(1,9):
        name='RV'+str(i)
        ch='clean' if i<=3 else 'dirty'
        for turn in [0,.25,.5,.75,1]:
            pot={name:channel_setting(name,turn)}
            deck=rewrite(f.wired(d,ch,.5,.5,.5,individual=pot),47,470,10)+leads
            active=[s for s in deck.splitlines() if s.startswith(name) and s.split()[0] in {name+'A',name+'B'}]
            assert len(active)==2,active
            y,_,code,hz=f.run(deck,extra=True)
            gain=20*np.log10(abs(y['external_send']))
            assert np.isfinite(gain).all()
            levels={str(k):float(np.interp(np.log(k),np.log(hz),gain)) for k in (82,100,400,700,1000,3000,5000,8000)}
            values.append(dict(ref=name,clockwise_electrical_fraction=turn,model_setting=pot[name],
                               segments=active,send_dB=levels,deck_sha256=code))
        worst=values[-5]['send_dB']
        best=values[-1]['send_dB']
        print(i,[round(best[k]-worst[k],3) for k in best],flush=True)
    (f.OUT/'panel-turns.json').write_text(json.dumps(dict(hardware_verified=False,
            scope='40 small-signal trials to SEND. Wiper from counterclockwise to clockwise. Other controls at electrical half. Linear electrical steps only. The display samples interpolate the 120 step per decade sweep on log frequency.',
            lead_pF=cap,rows=values),allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
