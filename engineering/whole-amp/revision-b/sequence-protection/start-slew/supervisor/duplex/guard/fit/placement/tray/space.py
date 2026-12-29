"""Exclude empty rectangular volumes with an interval upper bound on the best separation."""
from volume import *
from itertools import permutations
from collections import deque

def space(p,s,depth,dim,gap):
    H=p['tray'][5]
    todo=deque([((gap,)*3,tuple(v-w-gap for v,w in zip((467,depth,H),dim)))])
    dead=unknown=0
    while todo:
        a,b=todo.popleft()
        def bound(v):
            return hypot(*(max(0,b[i]-v[i+3],v[i]-a[i]-dim[i])for i in range(3)))
        x,z,r,front,back=s
        radial=hypot(max(0,b[0]-x,x-a[0]-dim[0]),max(0,b[2]-z,z-a[2]-dim[2]))-r
        ax=max(0,b[1]-back,front-a[1]-dim[1])
        if hypot(ax,max(0,radial))<gap-1e-8 or any(bound(v)<gap-1e-8 for v in p.values()):
            dead+=1
            continue
        center=tuple((x+y)/2 for x,y in zip(a,b))
        q=block(center,dim)
        if speaker_gap(q,s)>=gap and all(boxes(q,v)>=gap for v in p.values()):
            return dict(size=dim,state='space',lower=center)
        i=max(range(3),key=lambda j:b[j]-a[j])
        if b[i]-a[i]<.05 or len(todo)>10000:
            unknown+=1
            continue
        todo.append((a,b[:i]+(center[i],)+b[i+1:]))
        todo.append((a[:i]+(center[i],)+a[i+1:],b))
    return dict(size=dim,state='open' if unknown else 'excluded',regions=dead,open=unknown)

def tests():
    cases={
        'frozen_short_155':(ORIGINAL,CAB['Cajun96']['speaker'],155),
        'frozen_deep_160':(ORIGINAL,CAB['Cajun109']['speaker'],160),
        'tall_center_158':(primary(),CAB['Cajun109']['speaker'],158),
        'stepped_deep_155':(stepped(),(263.7,181,128.4,6,115.2),155),
        'stepped_short_155':(stepped(),(263.7,181,128.4,6,102.5),155),
        'comparison_8':(rearrange(),(264,150.5,103.5,3,83),155)}
    return {k:[space(*c,dim,5)for dim in permutations((130,100,40))]for k,c in cases.items()}

def threshold():
    # Expand the candidate and neighbors. Retain the nominal speaker center here.
    # Failure even without the ±3 mm shift also rules out the robust case.
    s=(263.7,181,128.4,6,115.2)
    cases={'early':(ORIGINAL,CAB['Cajun109']['speaker']),
           'center':(primary(),CAB['Cajun109']['speaker']),
           'flat':(option(),s),'stepped':(stepped(),s)}
    results={}
    for k,(p,sp) in cases.items():
        solids={name:expand(b,1)for name,b in p.items()}
        results[k]=[space(solids,sp,167.199,dim,5)for dim in permutations((132,102,42))]
    return results
if __name__=='__main__':
    for k,v in threshold().items():
        print(k,[r for r in v if r['state']!='excluded'])

