"""Repeat selected fixed-wiper extremes. Share only matching calibrated transient cache entries."""
from pathlib import Path
import json
import sys
import fixed_trim as ft

TESTS=[(6,'ordinary',0,0.),(6,'ordinary',1,.1),(6,'selected',0,0.),
       (6,'tight',0,.1),(6,'tight',1,.1),(33,'tight',1,.1)]


def run(folder):
    rows=[]
    for src,plan,edge,step in TESTS:
        data,base=ft.fixture(folder,src)
        choice=ft.endpoints(data['cap_nominal'],20000,ft.PLANS[plan][0])['extremes'][edge]
        tests=[]
        for n in [1200,2400]:
            r=ft.test(folder,data,base,20000,plan,edge,choice,step,n)
            print(src,plan,edge,step,n,r['result']['signed_margin_V'],flush=True)
            tests.append(r)
        first,last=tests
        assert first['start_hash']==last['start_hash'] and first['after_hash']==last['after_hash']
        a,b=(q['result']['signed_margin_V'] for q in tests)
        rows.append(dict(source_index=src,plan=plan,direction=last['direction'],step=step,
            at_1200_V=a,at_2400_V=b,change_V=b-a,same_outcome=(a>=0)==(b>=0),trial=last))
    doc=dict(hardware_verified=False,detail='Check convergence of selected fixed-trim cases.',trials=rows)
    (ft.joint.OUT/'fixed-fine.json').write_text(json.dumps(doc,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
