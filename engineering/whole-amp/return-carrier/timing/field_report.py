"""Assemble the field evidence and fit the two banks without changing a board file."""
from pathlib import Path
import json,sys
import numpy as np
import matrix as m
import stress
import adjust as ad
import field_source as contract

HERE=m.HERE
E=HERE/'evidence'
OUT=E/'fields.json'
# The 54-circuit adapter checks this against the original 18 rows at 20 kHz.
TARGETS=[(1000,.7,784.),(1000,.5,792.5),(1000,.6,788.5),
         (500,.7,763.),(500,.5,769.),(500,.6,766.),
         (0,.7,743.25),(0,.5,747.5),(0,.6,745.5)]


def collect(work):
    assert contract.PORTS==m.PORTS and contract.NODES==m.NODES and contract.PINS==m.c.PINS
    assert m.scope()==contract.scope()
    geom=m.c.extract()
    data={}
    for key,(h,offset,medium,wide) in m.CASES.items():
        r=ad.read(work,key)
        _,stamp=m.c.grid(geom,h,offset,wide)
        assert stamp==r['grid'] and m.asdict(medium)==r['medium']
        data[key]=r
    for key in stress.TRIAL:
        data[key]=stress.verify(work,key)
    for rec in data.values():
        ad.terms(rec)
        assert rec['max_reciprocity_pF']<1e-7
        for row in rec['rows'].values():
            assert row['relative_residual']<5e-10 and row['charge_error_pF']<1.e-7
            assert abs(row['self_pF']-row['energy_check_pF'])<1.e-7
    return data


def build(work):
    data=collect(work)
    cases={k:ad.terms(v) for k,v in data.items()}
    for k in ['bare','masked','center']:
        cases[k]=ad.load(work,k)
    for k in stress.SENSE:
        cases[k]=ad.blend(cases[k+'-first'],cases[k+'-second'])
    sources={**m.scope(),**{p.name:m.native.sha(p) for p in
             (Path(__file__),HERE/'field_source.py',HERE/'stress.py',HERE/'adjust.py',HERE/'test_charge.py')}}
    targets=[]
    for pf,ohm,cg in TARGETS:
        a=ad.nominal(cg)
        off=ad.fit(cg,cases['center'])
        predictions={}
        for k,b in cases.items():
            local=ad.fit(cg,b)
            assert abs(ad.compare(a,b,local)['20000']['gain_ppm'])<1e-5
            predictions[k]=dict(local_adjust_pF=local,raw=ad.compare(a,b),
                                common=ad.compare(a,b,off))
        targets.append(dict(shunt_pF=pf,low_ohm=ohm,goal_pF=[1200.,cg],
                            common_adjust_pF=off,banks_pF=[1200.+off[0],cg+off[1]],
                            if_pairs_nominal_pF=[20.+off[0],cg-736.+off[1]],comparisons=predictions))
    assert len(targets)==9 and len(data)==25 and len(cases)==30
    areas=data['fine']['grid']['port_area_mm2']
    return dict(board='T05-C',sources=sources,scenes=data,ports=contract.PINS,area_mm2=areas,
           branches_pF={k:[[a,b,v] for (a,b),v in terms.items()]for k,terms in cases.items()},
           fit=targets,actual_stack_confirmed=False,hardware_verified=False,operation_authorized=False,release=False)


if __name__=='__main__':
    assert __debug__
    doc=build(Path(sys.argv[1]))
    if '--check' not in sys.argv:
        OUT.write_text(json.dumps(doc,allow_nan=False,separators=(',',':'))+'\n')
    assert json.loads(OUT.read_bytes())==doc
    print('field_report.py verified',len(doc['scenes']),len(doc['fit']),doc['fit'][0]['banks_pF'])
