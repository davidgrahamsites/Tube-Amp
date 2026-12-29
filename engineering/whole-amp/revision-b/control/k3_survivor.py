"""Replay every finite high-rail K3 circuit after one short in the series pair."""
from pathlib import Path
from hashlib import sha256
import json
import k3_forward as pair
from k3_series import E,TARGET


def test():
    src=E/'k3-high.json'
    original=json.loads(src.read_text())
    corners=E/'k3-series.json'
    stamp=json.loads(corners.read_text())
    assert sha256(src.read_bytes()).hexdigest()==stamp['sources']['revision-b/evidence/k3-high.json']
    items=[]
    for row in original['samples']:
        if row['held_due_to_fault']:
            assert row['scope']['path']=='TVS short'
            continue
        q=dict(row,scope=dict(row['scope'],stack='one short'))
        x=pair.replay(q,1.1,100)
        x['positive_only_s']=row['settled_trial_s']
        items.append(x)
    peak=max(items,key=lambda q:q['last_cross_bound_s'])
    extreme=stamp['bounds']['16.2']['longest']
    assert extreme['path']==peak['scope']['path'] and extreme['row']==peak['scope']['case']
    check=[]
    for item in items:
        s=item['scope']
        if s['path'] not in ('local resistor short','remote resistor short') or s['variant']!='slow':continue
        q=original['samples'][item['index']]
        case=dict(q,scope=dict(q['scope'],stack='one short'))
        for cap,step in ((100,.5e-6),(5000,.5e-6)):
            check.append(pair.replay(case,1.1,cap,step))
    refined=max(check,key=lambda q:q['last_cross_bound_s'])
    assert len(check)==12 and len(items)==60
    report=dict(release=False,hardware_verified=False,
        sources={p.name:sha256(p.read_bytes()).hexdigest() for p in (src,corners,Path(__file__),Path(pair.__file__))},
        comparison=extreme,max_s=peak['last_cross_bound_s'],refined_max_s=refined['last_cross_bound_s'],
        all=pair.summary(items+check),samples=items,refined=check,
        assumption='One of two suppressors remains short. Reuse the original one-device envelope on the survivor. Check both return paths, a second path fault or a broken chain separately. No credit for voltage division or a new relay measurement.')
    (E/'k3-survivor.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print('k3_survivor.py',report['max_s'],report['refined_max_s'],report['all'],flush=True)
    assert report['all']['end_s']<TARGET


if __name__=='__main__':test()
