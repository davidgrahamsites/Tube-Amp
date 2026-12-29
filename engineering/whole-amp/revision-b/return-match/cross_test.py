"""Hold a physical LC set across the paired high and low response cases. Low-level fit once per specimen."""
from pathlib import Path
import sys
import json
import numpy as np
import pair_test as top
from pair_test import direct,trial,v,sha,read,E
import spread
import grid

# Select the test values by leg, independent of the response edge.
PARTS={'swapped':(5.902,7.15,714.,648.72),'product2':(6.37,6.63,693.6,666.4),
       'product5':(6.175,6.825,714.,646.),'catalog':(5.2,7.8,748.,612.),
       'aligned':(5.902,7.15,648.72,714.),
       'meanLow':(6.1503,6.7977,713.92928,643.35072),'meanHigh':(6.512948,6.539052,681.36,681.36)}
OUT=E/'pair-cross.json'
CODE=sha(Path(__file__))


def predictions(ref,values):
    base=np.array([values])
    val,margin,common,gain=spread.estimate(ref,base,True)
    return dict(Vpk=val.item(),margin_V=margin.item(),common_to_diff=common.item(),change_at_1k=gain.item()-1)


def jobs():
    rows,_=grid.anchors()
    assert PARTS['swapped']==PARTS['aligned'][:2]+PARTS['aligned'][:1:-1]
    for key in ('product2','product5'):
        lp,ln,cp,cn=PARTS[key]
        assert abs(lp*cp-ln*cn)<1.e-9 and lp+ln==13. and cp+cn==1360.
    for label,members in [(k,rows[:2])for k in PARTS]+[('product2',rows[2:])]:
        for ref in members:
            original=ref['request']
            # Same decks at the other response edge are already covered by mean_test.py.
            if label=='aligned'and original['side']==1 or label=='catalog'and original['side']==0:continue
            values=PARTS[label]
            q=dict(original,L_uH=values[0],C_nF=values[2],legs=list(values),family='opposed',
                 specimen=label,anchor=ref['case'],script=CODE,parent=sha(trial.FULL),adapter=sha(Path(top.__file__)))
            yield q,predictions(ref,values)


def run(folder,verify,rebuild):
    meter=v.Session(folder)
    cases=[]
    for q,estimate in jobs():
        with top.apply(q):
            record=meter.get(q,verify)
            if rebuild:assert v.build(folder,q)[-1]==record['fit']
        load=trial.check(record)
        assert record['case']==q['anchor'] and tuple(q['legs'])==PARTS[q['specimen']]
        cases.append(dict(record=record,load=load,linear=estimate))
        print('cross_test.py',len(cases),q['specimen'],q['anchor'],load['voltage_Vpk'],
              load['margin_V'],estimate['margin_V'],flush=True)
    assert len(cases)==28 and CODE==sha(Path(__file__))
    assert len({z['record']['fit']['transient']for z in cases})==len(cases)
    return dict(source=sha(trial.FULL),generator=meter.inputs,hardware_verified=False,release=False,
               dependencies={p.name:sha(p)for p in [direct.OUT,Path(__file__),
                 *(Path(x.__file__)for x in (top,grid,spread))]},rows=cases,
               method='Swap the capacitors without changing the L pair. Check each 20 kHz response edge with exactly the same four L and C values. Include the 2 percent product choice across all 18 load and drift corners. Use the separate calibration and drift settings of each recorded corner. No switching current, saturation or self heating feedback.')


if __name__=='__main__':
    if '--list'in sys.argv:
        for q,x in jobs():print(q['specimen'],q['anchor'],x['margin_V'])
    else:
        verify='--check'in sys.argv
        data=run(Path(sys.argv[1]),verify,'--decks'in sys.argv)
        if verify:assert data==read(OUT)
        else:OUT.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
