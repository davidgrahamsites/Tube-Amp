"""Continuous interior tests for a rectangular LRS-75 in six axis orders, mm."""
from itertools import permutations,product
from pathlib import Path
from math import hypot
import json,sys
from collections import deque

HERE=Path(__file__).resolve().parent
REV=HERE.parents[6]
sys.path.insert(0,str(REV/'fit'))
from envelopes import block, boxes, expand, speaker_gap
RECEIPT=REV/'evidence/cabinet.json'
CAB=json.loads(RECEIPT.read_text())['speakers']
FIXED={k:v for k,v in CAB['Cajun109']['tuned']['solid'].items() if k!='control24'}
HOT=('T1','AUX','OT','Mable','tray')
CASE=tuple(x+1 for x in json.loads((HERE.parent/'evidence/fit.json').read_text())['drawings']['LRS-75-24']['nominal'])

def region(s,limit,heat,size,extra=0):
    # Each queue item encloses all possible locations of the lower corner.
    # If even the farthest gap to any one obstacle fails, discard that region.
    depths=[467,limit,380]
    lo=(5.,)*3
    hi=tuple(d-l-5. for d,l in zip(depths,size))
    obs=[(expand(v,extra),heat if k in HOT else 5) for k,v in FIXED.items()]
    a=5+s[-1]
    todo=deque([(lo,hi)])
    if lo[1]<=a<=hi[1]:
        # Capture the exact 119+5 mm rear tangent before splitting any intervals.
        trial=(360.,a,16.)
        if all(x<=u<=y for x,u,y in zip(lo,trial,hi)):
            d=block(trial,size)
            if speaker_gap(d,s)>=5 and all(boxes(d,v)>=h for v,h in obs):
                return 'witness',0,trial
        if a==hi[1]:
            return 'unresolved',0,1
    split=dead=live=0
    while todo:
        a,b=todo.popleft()
        def bound(v):
            return hypot(*(max(0,b[i]-v[i+3],v[i]-a[i]-size[i])for i in range(3)))
        x,z,r,front,back=s
        radial=hypot(max(0,b[0]-x,x-a[0]-size[0]),max(0,b[2]-z,z-a[2]-size[2]))-r
        ax=max(0,b[1]-back,front-a[1]-size[1])
        if hypot(ax,max(0,radial))<5-1e-8 or any(bound(v)<h-1e-8 for v,h in obs):
            dead+=1
            continue
        center=tuple((x+y)*.5 for x,y in zip(a,b))
        d=block(center,size)
        if speaker_gap(d,s)>=5 and all(boxes(d,v)>=h for v,h in obs):
            return 'witness',dead,center
        widths=[x-y for x,y in zip(b,a)]
        i=widths.index(max(widths))
        if widths[i]<.25 or split>12000:
            live+=1
            continue
        split+=1
        todo.append((a,b[:i]+(center[i],)+b[i+1:]))
        todo.append((a[:i]+(center[i],)+a[i+1:],b))
    assert dead+live==split+1
    return ('unresolved' if live else 'excluded'),dead,live

def survey():
    results=[]
    for name,d,h in product(CAB,[155,160],[100,150]):
        rows=[(sz,*region(CAB[name]['speaker'],d,h,sz))for sz in permutations(CASE)]
        results.append([name,d,h,rows])
    return results
if __name__=='__main__':
    for name,d,h,rows in survey():
        print(name,d,h,[(a,b,c,q)for a,b,c,q in rows if b!='excluded'],sum(r[2] for r in rows))

