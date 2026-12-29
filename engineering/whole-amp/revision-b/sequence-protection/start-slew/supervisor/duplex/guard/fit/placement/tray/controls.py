"""Recheck the 25 header projections and rear panel coordinates against the 117 mm lid."""
from volume import *
from collections import defaultdict
from hashlib import sha256
PANEL=L/'panel-space/evidence/panel.json'
MATING=L/'panel-space/evidence/mating.json'
def scan():
    panel=read(PANEL)
    data=read(MATING)
    assert sha256(MATING.read_bytes()).hexdigest()==panel['mating']
    assert len(data['group']['docks'])==25
    def calc(x0,y0,op,test):
        obs=[]
        for ref,t in data['group']['docks'].items():
            a,b,c,d=t['shape']
            if t['kind']=='MF4':
                xs,ys=zip(*(p for name,v in test['lines'].items()if name.startswith(ref+'.')for p in v))
                a,b,c,d,z=min(a,min(xs)-.925),min(b,min(ys)-.925),max(c,max(xs)+.925),max(d,max(ys)+.925),test['cap_z']
            else:
                a,b,c,d,z=a-7,b-7,c+7,d+7,t['cap_z']+9
            obs.append((a,b,c,d,z))
        hit=0
        max_y=0
        for pot in REG['control_panel_study']['controls']:
            u,v=pot['xy_mm']
            if op=='front':
                x,y=x0+u,y0+53-v
                low,high=x-12,x+24.8
            else:
                x,y=x0+307-u,y0+v
                low,high=x-24.8,x+12
            max_y=max(max_y,y+12)
            for a,b,c,d,z in obs:
                if high>=a and low<=c and y+12>=b and y-12<=d:hit=max(hit,z)
        return round(max(max(q[4] for q in obs),hit+17.5)+4,6),max_y
    cases={(v['radius'],v['sign']):v for v in data['wire_trials'] if v['straight']==2}
    ref=defaultdict(list)
    for r,sign,x,y,op,wall,n,plug,pot,short,high in panel['rows']:
        pred=calc(x,y,op,cases[r,sign])[0]
        assert abs(pred-high)<1e-5,(pred,high,x,y,op,r,sign)
        if sign==1 and wall>=0:ref[x,y,op].append(high)
    assert len(ref)==354 and len(panel['rows'])==2124
    groups={h:sum(max(v)<=h and len(v)==3 for v in ref.values())for h in [85,112,116.8,117]}
    assert groups[117]==204
    layouts=[]
    for x,op in product((46.5,66.5,86.5),('front','rear')):
        old=max(ref[x,40,op])
        new=max(calc(x,93,op,cases[r,1])for r in (6,9,12))
        layouts.append(dict(x=x,operator=op,old_y40=old,extension_y93=new))
    return dict(sampled=len(ref),groups=groups,extra=layouts)
if __name__=='__main__':print(scan())
