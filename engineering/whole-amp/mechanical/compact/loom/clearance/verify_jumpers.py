"""Verify the two socket jumpers and their interfaces with the rest of the loom."""
from jumpers import local,swept,cross
from shape_check import outward,returns
from surfaces import E,setup,valves,inputs
from routes import load,read,HERE
from sources import digest
from walls import objects
from filaments import check,loss,PATCH
from fanout import shape
from apart import analyze
from math import hypot,comb
import numpy as np
import sys,json


def match(v,r,axes):
    # The control points run from lower to higher tube number in the model.
    # Supply flow and electrical polarity are recorded separately.
    contact=[]
    for name,end in zip(PATCH[v],r['sides'],strict=True):
        a=axes[name]
        x,y,z=a['axis']
        dx,dy,h=end['point']
        assert a['group']==v and abs(h-z-a['socket_stack'])<1e-6
        assert max(abs(dx-x),abs(dy-y))<=6.200001
        assert hypot(dx-x,dy-y)<9.25
        contact.append(dict(socket=name,point=end['point'],radius_mm=hypot(dx-x,dy-y)))
    return contact


def verify():
    cfg,p,term,r=load()
    b=read(E/'bands.json')
    assert b['design']['routes.json']==digest(E/'routes.json')
    obs=list(objects(cfg,p,term))
    axes=valves(setup()[1],inputs())['parts']
    result={}
    curves=read(HERE/'jumpers.json')
    rows=[local(v,curves[v])for v in PATCH]
    lengths={u['key']:float(u['hi'].sum()) for u in r if u['key']in ('filament1','filament3')}
    pair=cross(rows,r,b['full'])
    close=[]
    for v,link,gaps in zip(PATCH,rows,pair,strict=True):
        k=link['key']
        placement=match(v,link,axes)
        assert link['bound']>=link['need']==12.5
        checks=outward(link)
        assert min(x for x,y in checks)>0 and min(y for x,y in checks)>4.
        near=swept(link,np.array(p['size']),obs)[0]
        assert near[0]>0 and gaps[0][0]>0
        mains=[d for d,_,group in gaps if group=='line']
        assert len(mains)==16 and min(mains)>=5.
        lengths[k]=float(link['hi'].sum())
        assert lengths[k]<75.
        for gap,right,_ in gaps:
            if gap<5.:close.append(dict(first=k,second=right,lower_mm=gap))
        result[k]=dict(points=placement,body=near,bend_mm=link['bound'],need_mm=link['need'],
                      checks=checks,nearest=gaps[0],upper_mm=lengths[k],lower_mm=link['lo'].sum(),
                      line_min_mm=min(mains),self_pairs=returns(link))
    legs=[dict(e,r=e['r']+.5)for _,_,both in shape(p,r)for e in both]
    assert len(legs)==14
    landing=analyze(legs+rows,5.5)[:14,14:]
    assert landing.shape==(14,2) and landing.min()>=5.
    original=b['paired']
    edges=sum(map(len,pair))
    assert edges==305 and original['tested']+edges+28==comb(154,2)
    assert original['mains']+32==16*(154-16)-7
    return dict(local=result,total_paths=154,extra_pairs=edges,
        extra_mains=32,landings=landing.size,under5=sorted(close,key=lambda u:u['lower_mm']),
        pair_comparisons=original['tested']+edges,with_fixed=comb(154,2),
        nets=check(),copper=loss(lengths),physical=False,terminals_fitted=False,
        inputs={f.name:digest(f)for f in (HERE/'jumpers.json',E/'bands.json',
                E/'socket-sectors.json',E/'landings.json')},release=False)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    d=verify()
    f=E/'heaters.json'
    s=json.dumps(d,indent=1,sort_keys=True,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:f.write_text(s)
    assert f.read_text()==s
    print(d['total_paths'],d['with_fixed'],d['extra_pairs'],len(d['under5']),
          d['copper']['drop_mV'],d['copper']['reach_V'])
