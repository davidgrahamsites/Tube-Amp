"""Screen discrete feedback-capacitor selections at three starting resistances. No bench settings."""
from pathlib import Path
from dataclasses import replace
import sys
import fitted_thermal as f

# pF. These are effective targets. Keep the reference capacitor constant per winding model.
TRIAL={
    0: ('matched', (820.,), {r:(1000.,430.,6.8) for r in f.tt.LOW}),
    500: ('matched', (820.,18.), {.5:(1500.,82.),.6:(1500.,59.),.7:(1500.,35.)}),
    1000: ('selected_lc', (820.,43.), {.5:(1600.,82.),.6:(1600.,51.),.7:(1600.,18.)})
}
f.TRIALS['selected_lc']=replace(f.ASSEMBLED,inductor=.002,capacitor=.001)


def cases(groups,poles):
    for pf in poles:
        kind,ref,values=TRIAL[pf]
        for low in (.7,.5,.6):
            for hz,n in groups:
                for edge,high,rise in [(0,166.9,60.),(1,164.1,0.)]:
                    yield f.request(kind,pf,values[low],ref,high,low,edge,hz,rise,n)


CHECK={'screen':[(20000,1200)],'fine':[(20000,2400)],'audio':[(20,1200),(1000,1200)]}


def run(root,mode,poles):
    job=f.Session(root)
    for q in cases(CHECK[mode],poles):
        job.run(q)


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2],list(map(int,sys.argv[3:])) or [1000,500,0])
