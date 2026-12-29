"""Retain the direct raw-voltage knee and the installed feed. Keep all failed rows visible."""
from installed_regulators import *
import installed_regulators as adapter


def build(root,spot,verify):
    supply=Supply(root/'board')
    assert demand()==read(E/'demands.json')
    tests={i:[48,59,40,41,39,38] for i in check.POINTS} if spot else {61:[35,38,39,40,41,48,51,59]}
    cases=[]
    for i,steps in tests.items():
        for m in steps:
            q=measure(supply,i,m,verify)
            cases.append(q)
    ordered=[q for q in cases if q['index']==61]
    for a,b in zip(sorted(ordered,key=lambda q:q['increment_mA']),sorted(ordered,key=lambda q:q['increment_mA'])[1:]):
        assert a['positive_reserve_V']>b['positive_reserve_V']
    assert all(q['valid_input']==(q['increment_mA']<=40)for q in ordered)
    assert all(q['U4_V']>13 and q['U5_V']>8 for q in cases)
    paths=[Path(__file__),Path(adapter.__file__),Path(r.J.feeds.__file__),Path(check.__file__),E/'demands.json']
    record=dict(inputs={**supply.inputs,**{str(k.relative_to(R.parent)):sha(k)for k in paths}},**HOLD,
        cases=cases,failed_input=sum(not q['valid_input']for q in cases),
        method='Compare fixed extra load on U6 at the selected endpoints. Keep the installed U4 results and the old feed flags. Treat the 16 V requirement as binding.')
    path=E/('pilot.json' if spot else 'boundary.json')
    if verify:assert read(path)==record
    else:path.write_text(json.dumps(record,indent=1,sort_keys=True,allow_nan=False)+'\n')
    print('boundary.py',len(cases),record['failed_input'],flush=True)


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1]),'--pilot'in sys.argv,'--check'in sys.argv)
