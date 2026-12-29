"""Check coverage, orientation, offsets, lid limits and the panel reader data against the saved drawings."""
from panel import *
JSON=E/'sections.js'


def assess(record,doc):
    assert all(sha(n.W.parent/k)==v for k,v in record['source'].items())
    assert sha(OUT)==doc['mating'] and sha(D/'panel.py')==doc['code']
    assert not any(q[key]for q in (record,doc)for key in HOLD)
    group=record['group']
    neighbors=group['neighbors']
    assert len(neighbors)==4 and sum(len(q)for q in neighbors.values())==10
    assert min((v['margin'],ref,k)for ref,r in neighbors.items()for k,v in r.items())==(1.5,'JM907','U901')
    assert group['pair']==[1.5,'JM036','JM906']and group['wall']==[4.55,'J1018']
    assert len(record['wire_trials'])==12
    for test in record['wire_trials']:
        assert test['nearest'][0]==test['plane_gap']==.27132
        assert test['wall'][0]>0 or (test['radius'],test['sign'],test['straight'])==(12,-1,2.)
        assert len(test['lines'])==24
    rows=doc['rows']
    assert len(rows)==len(set(tuple(r[:5])for r in rows))==2124
    assert sum(r[5]<0 for r in rows)==354
    counts=[sum(r[5]>=0 and r[j]<=h for r in rows)for j,h in [(-2,85),(-2,112),(-1,112),(-1,117)]]
    assert counts==[0,1116,0,1116],counts
    limit={}
    for a,b,y in [(6,-1,22),(6,1,23),(9,-1,22),(9,1,25),(12,1,27)]:
        sub=[r for r in rows if r[:2]==[a,b]]
        assert len(sub)==354
        assert all((r[-2]<=112)==(r[-1]<=117)==(r[3]>=y)for r in sub)
        limit[f'{a}/{b}']=y
    assert max(r[-1]for r in rows if r[5]>=0)==129.415
    return limit


def view(record,doc):
    limits=assess(record,doc)
    study,cfg,shell=frame()
    tray=read(TRAY)['tray']
    offsets={side:frames(study,0,0,side)for side in FACES}
    for x in offsets['front']:
        assert offsets['front'][x]['x']+offsets['rear'][x]['x']==307
        assert offsets['front'][x]['y']+offsets['rear'][x]['y']==53
    screens=[]
    for test in record['wire_trials']:
        if test['straight']!=2:continue
        bounds=obstacles(record,test,cfg)
        screens.append(dict(sign=test['sign'],r=test['radius'],wall=test['wall'][0],lines=test['lines'],
              boxes={k:dict(top=q(h),rect=xy(b)) for k,(h,b)in bounds.items()}))
    assert len(screens)==6
    return dict(screens=screens,docks=record['group']['docks'],inside=tray['inside'],sinks=tray['blocks'],
        offsets=offsets,limits=limits,rows=doc['rows'],input=sha(STUDY),**HOLD)


if __name__=='__main__':
    assert __debug__
    result=view(read(OUT),read(STUDY))
    content='window.PANEL_DATA='+json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False)+';\n'
    if '--check'not in sys.argv:JSON.write_text(content)
    assert content==JSON.read_text()
    print('review.py',len(result['rows']),result['limits'],sha(JSON))
