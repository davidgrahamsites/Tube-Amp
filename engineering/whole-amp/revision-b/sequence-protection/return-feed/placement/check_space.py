"""Check all four corners and each edge against stationary and added objects."""
from math import hypot, dist, isclose
from itertools import product
from carrier_map import E,board,spaces,midpoint,get
import json,sys


def clearance(a,b):
    return hypot(max(0.,a[0]-b[2],b[0]-a[2]),max(0.,a[1]-b[3],b[1]-a[3]))


def review(rows):
    parts,obstacles=board()
    spec=spaces(parts)
    assert set(rows)==set(spec)
    x,y,u,v=parts['J2']['rect']
    breakout=[x-.9,y-.9,u+.9,v+.9]
    assert all(r['face']=='B'or clearance(r['rect'],breakout)>=.249999 for r in rows.values())
    minimum=[1000,None,None]
    count=0
    detail={}
    for k,v in sorted(rows.items()):
        side,b=v['face'],v['rect']
        x,y,u,w=b
        assert side in ('F','B') and u>x and w>y
        assert all(isclose(i,j,abs_tol=1e-6) for i,j in zip(sorted((u-x,w-y)),sorted(spec[k]['size'])))
        for a,t in product((x,u),(y,w)):
            assert min(a-90,198-a,t-65,129-t)>=1.5-1e-7
            edge=min(a-90,198-a)+min(t-65,129-t)
            assert edge>=2+1.5*2**.5
        nearest,id=min((clearance(b,c),n)for n,c in obstacles[side])
        assert nearest>=.249999,(k,id,nearest)
        count+=len(obstacles[side])
        minimum=min(minimum,[nearest,k,id])
        obstacles[side].append((k,b))
        p=parts[spec[k]['anchor']]
        detail[k]=dict(reference=spec[k]['anchor'],distance=round(dist(midpoint(p['rect']),midpoint(b)),4),
                       side=side,owner=spec[k]['owner'],job=spec[k]['job'])
    def gap(a,b):
        assert rows[a]['face']==rows[b]['face']
        return round(clearance(rows[a]['rect'],rows[b]['rect']),4)
    local={'U29_C151':gap('U29','C151'),'U30_C160':gap('U30','C160'),
           'shunt_U30':gap('R282','U30'),'Q12_R284':gap('Q12','R284')}
    assert max(local.values())<=.55
    assert max(d['distance'] for k,d in detail.items() if d['job']=='ramp')<=9
    return dict(old=len(parts),added=len(rows),T05=sum(v['owner']=='T05'for v in spec.values()),
        T06=sum(v['owner']=='T06'for v in spec.values()),checks=count,nearest=minimum,
        front=sum(v['face']=='F'for v in rows.values()),back=sum(v['face']=='B'for v in rows.values()),
        pairs=local,detail=detail,controller_routed=False,tracks_checked=False,release=False)


def validate():
    rows=get(E/'placement.json')
    result=review(rows)
    for key,ref in [('C152','C153'),('R222','R223')]:
        altered=dict(rows)
        altered[key]=altered[ref]
        try:review(altered)
        except AssertionError:continue
        raise AssertionError('Accepted overlap')
    return result


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    report=validate()
    out=json.dumps(report,sort_keys=True,indent=1,allow_nan=False)+'\n'
    file=E/'placement-check.json'
    if sys.argv[1:]==['--save']:file.write_text(out)
    assert file.read_text()==out
    print({k:v for k,v in report.items()if k!='detail'})
