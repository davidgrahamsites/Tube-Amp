"""Discharge toward the bus with R205B separate from U5 pin bypass. Include abrupt restoration."""
from itertools import product
from pathlib import Path
import json,sys
import reverse as rev


def run(folder):
    model=rev.r.nd.card(folder)
    rows=[]
    for p,schottky,restore,rise,load in product((0.,.30,.36),(False,True),(None,2,25,150),(1.,100.,1000.),(.010,.159)):
        q=rev.trial(model,'discharge',rise,2.,load,series_R=.30,ind=300.,bus_R=p,schottky=schottky,restore=restore)
        rows.append(q)
    sums=[]
    for p,s in product((0.,.30,.36),(False,True)):
        chosen=[q for q in rows if q['bus_R']==p and q['schottky']==s]
        row=dict(R=p,schottky=s,**{k:max(q[k] for q in chosen) for k in ('coil_A','junction_uJ','bus_A','bus_return_A','external_A','bus_pulse_uJ','logic_V','far_V','pin_V')})
        sums.append(row)
        print(row,flush=True)
    d=dict(hardware_verified=False,method='Presume immediate reconnection. This ignores the upstream isolation delay, which can lower stress. The bus diodes sit across that isolation. Compare both series diode strings to +12 V, keeping separate output-to-input diodes. All cases have 56.4 uF at each logic tap and total R of 0.30 ohm in series with the 300 nH filter.',summary=sums,cases=rows)
    (rev.r.OUTPUT/'bus-diode.json').write_text(json.dumps(d,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
