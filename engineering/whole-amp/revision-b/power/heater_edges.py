"""Recheck the proposed warm heater path over the seven line cases.

An envelope of specified calculation points. This does not define a continuous
safe region. Each source is a fixed average load from the earlier models.
"""
from itertools import product
import json
from pathlib import Path
import sys
from heater_feed import simulate,LOADS,PROFILES,REV


def run(temp):
    lines=[(120,.9),(120,1),(120,1.1),(220,.9),(220,1),(220,235.4/220),(220,1.1)]
    original=LOADS[:]
    LOADS[:]=[(n,line,over) for (n,line),over in product(lines,[False,True])]
    try:
        rows=[]
        for ac,dc,load in product((30,40),(25,75),(1,1.05)):
            group=[simulate(i,b,47000,(ac,dc),load)
                    for i,b in product(range(len(LOADS)),range(len(PROFILES)))]
            rows.extend(group)
            print(ac,dc,load,sum(q['within'] for q in group),min(q['trough_V'] for q in group),
                  max(q['winding_A'] for q in group),max(q['ripple_A'] for q in group),flush=True)
            (temp/'heater-full.json').write_text(json.dumps(rows))
        picked=[]
        for load in [1,1.05]:
            g=[q for q in rows if q['multiplier']==load]
            for k,choose in [('trough_V',min),('peak_V',max),('winding_A',max),('ripple_A',max),('leg_high_V',max)]:
                q=choose(g,key=lambda q:q[k])
                if q not in picked:picked.append(q)
        refined=[]
        for q in picked:
            r=simulate(q['load'],q['profile'],47000,(q['ac_mohm'],q['dc_mohm']),q['multiplier'],dt=5e-6)
            refined.append(dict(base=q,refined=r))
        out=dict(hardware_verified=False,loads=LOADS[:],profiles=PROFILES,
                 scope='Seven mains voltages. Two transformer loads, four temperature and tolerance profiles, two complete AC losses and two DC losses. Repeat at 5 percent extra input power. High turns are paired with nominal and high line, low turns with low line. These stress examples are not a production tolerance guarantee.',
                 cases=rows,refined=refined)
        assert len(rows)==448
        (REV/'evidence/heater-edges.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
        print('complete',len(rows),len(refined))
    finally:
        LOADS[:]=original


if __name__=='__main__':run(Path(sys.argv[1]))
