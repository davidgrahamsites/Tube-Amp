"""Collect the signed operating currents and their independent copper comparison probes."""
from display_set import *
from collections import Counter
import numpy as np
from installed_paths import transfer


def row(q,kind):
    a,loss,via=q['A'],q['W'],q['hole_W']
    if a is None:
        assert loss is None and via is None
    else:
        assert np.isfinite([a,loss,via]).all()
        assert loss>=-1.e-12 and -1.e-11<=via<=loss+1.e-11
    return dict(A=a,W80=loss,hole_W80=via,mode=q['mode'],flow=q['path'],model=kind)


def evaluate(work,project):
    ids=project.identities()
    docs={}
    checks={}
    origins={}
    with project.circuit(work,2.,'target')as (p,rows):
        for tag in TAGS:
            signal,event,src=engine.ref.heat.inputs(work,tag)
            assert event is None and len(src)==1
            origins[tag]=sha(src[0])
            weights,mapped=p.t.apply(signal)
            losses=p.t.matrix@weights
            assert min(losses)>-1.e-10
            totals={k:float(sum(q['W'] or 0. for q in v.values()))for k,v in mapped.items()}
            assert abs(sum(totals.values())-losses.sum())<1.e-10
            present=engine.path_for(work,'target',2.,tag,'nominal',project)[0]
            if tag==engine.prior.HOT:
                matched=read(present)
                assert matched['boards']==ids
                assert abs(matched['result']['watts']['copper_80']-sum(totals.values()))<1.e-9
            counts=Counter()
            for group in p.t.groups:
                board,key=group.tag,group.key
                r=group.path
                v=mapped[board][key]
                q=docs.setdefault(board,{}).setdefault(key,dict(probe=r,cases={}))
                assert q['probe']==r and tag not in q['cases']
                style='port' if group.part else 'path'
                item=q['cases'][tag]=row(v,style)
                counts[(board,item['A']is None)]+=1
                assert v['probe_mohm']==r['mohm']
                if v['A']is not None and not group.part:
                    assert abs(v['W']-r['mohm']*.001*v['A']**2)<1.e-10
                if group.part:
                    assert set(v['path']['sinks_A'])==set(group.part['sinks'])
            checks[tag]=dict(circuit=engine.ref.heat.full(signal),copper_W80=totals,
                available={k:counts[k,False]for k in NAMES},missing={k:counts[k,True]for k in NAMES})
    assert len(TAGS)==24 and sum(len(d)for d in docs.values())==266
    assert {k:len(set(r['probe']['net']for r in d.values()))for k,d in docs.items()}==dict(main=88,power=117,reverb=57)
    assert all(len(v['cases'])==24 for d in docs.values()for v in d.values())
    return dict(boards=ids,source=project.stamp(),reader=sha(Path(__file__)),adapter=sha(HERE/'display_set.py'),
        inputs=origins,records=docs,totals=checks,order=list(TAGS),**HOLD)


if __name__=='__main__':
    assert __debug__
    project,files,geo=select(sys.argv[2])
    result=evaluate(Path(sys.argv[1])/'board',project)
    out=E/(project.STORE+'-loads.json')
    save(out,result,'--check'in sys.argv)
    item=result['totals']['102-drive-64']
    print('load_export.py',project.STORE,item['available'],item['missing'],item['copper_W80'],flush=True)
