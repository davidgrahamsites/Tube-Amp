"""Isolate sensitivity to the ideal line switch during a forbidden reclose."""
import json
import numpy as np
from board import E, check
from trial import stress
from solve import solve
from metrics import measure
from supply import m


def edge():
    d,hz=stress(132,True)
    d=m.replace_card(d,'Sprimary','Sprimary testline feed_ac live 0 primary_switch',
       'Vedge fraction 0 PWL(0 1 9.41 1 9.42 0 9.60006 0 9.60016 1)',
       'Bvoltage testline 0 V=V(line)*V(fraction)')
    return d,hz


if __name__=='__main__':
    check()
    row,t,y=solve(132,.0001,edge(),stop=9.7)
    measure(row,t,y)
    row.update(hv_turns_factor=1.02,reset_trial=True,edge_s=1e-4)
    print(row['return_cycle'],flush=True)
    (E/'edge.json').write_text(json.dumps(row,indent=2,allow_nan=False)+'\n')
