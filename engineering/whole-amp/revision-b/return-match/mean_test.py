"""Check the hypothesis that measuring the mean of each pair can improve the 20 kHz margin."""
from pathlib import Path
import sys
import json
import pair_test as top
from pair_test import direct,trial,v,sha,read,E
import spread
import balance
import pair_ac

OUT=E/'pair-mean.json'
TESTS=((1,10),(2,25),(2,50),(0,100))
CODE=sha(Path(__file__))


def jobs():
    ac=read(direct.OUT)
    assert not ac['release']and not ac['hardware_verified']
    assert ac['sources'][trial.FULL.name]==sha(trial.FULL)
    rows=ac['cases']
    records=balance.compare(rows)
    for avg,rad in TESTS:
        r,=[t for t in records if t['calibration']and(t['average'],t['individual'])==(avg,rad)]
        for name in ('maximum','minimum'):
            target=r[name]
            key=target['case']
            ref,=[x for x in rows if x['case']==key]
            lp,ln,cp,cn=target['legs']
            assert (lp!=ln or cp!=cn)and ref['request']['hz']==20000
            q=dict(ref['request'],L_uH=lp,C_nF=cp,legs=[lp,ln,cp,cn],family='opposed',
                   average=avg,multiple=rad,anchor=key,script=CODE,parent=sha(trial.FULL),
                   equations=sha(Path(pair_ac.__file__)))
            yield q,target


def run(folder,verify,rebuild):
    meter=v.Session(folder)
    cases=[]
    for q,estimate in jobs():
        with top.apply(q):
            record=meter.get(q,verify)
            if rebuild:assert v.build(folder,q)[-1]==record['fit']
        load=trial.check(record)
        assert record['case']==q['anchor']
        cases.append(dict(record=record,load=load,linear=estimate))
        print('mean_test.py',len(cases),q['average'],q['multiple'],q['anchor'],
              load['voltage_Vpk'],load['margin_V'],flush=True)
    assert len(cases)==len(TESTS)*2 and CODE==sha(Path(__file__))
    assert len({z['record']['fit']['transient']for z in cases})==len(cases)
    return dict(source=sha(trial.FULL),generator=meter.inputs,hardware_verified=False,release=False,
               dependencies={p.name:sha(p)for p in [direct.OUT,Path(__file__),
                 *(Path(x.__file__)for x in (top,spread,pair_ac,balance))]},rows=cases,
               method='Select the low and high values from the small-signal grid with limits on the measured means. Use the same gain procedure as the 13 full-level trials. Preserve the shunt, transformer, bridge and subsequent resistance drift. These trials only check the chosen endpoints.')


if __name__=='__main__':
    if '--list'in sys.argv:
        for q,point in jobs():print(q['average'],q['multiple'],q['anchor'],q['legs'],point['margin_V'])
    else:
        verify='--check'in sys.argv
        d=run(Path(sys.argv[1]),verify,'--decks'in sys.argv)
        if verify:assert d==read(OUT)
        else:OUT.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
