"""Translate KiCad package coordinates into component-side board coordinates in mm."""
from pathlib import Path
from math import hypot
import json
from collections import defaultdict
HERE=Path(__file__).resolve().parent
W,H=108,64
READ=lambda f:json.loads(f.read_bytes())
def xy(pos,a,b):
    x,y,t=pos[:3]
    if len(pos)>3 and pos[3]=='B':b=-b
    dx,dy=((a,b),(b,-a),(-a,-b),(-b,a))[(int(t)//90)%4]
    return round(x+dx,6),round(y+dy,6)


def box(pos,shape):
    x,y,u,v=shape['court']or shape['box']
    a,b=xy(pos,x,y)
    c,d=xy(pos,u,v)
    return min(a,c),min(b,d),max(a,c),max(b,d)


def pads(pos,shape):
    for name,x,y,w,h,r,a,b in shape['pads']:
        if pos[2]%180:w,h,a,b=h,w,b,a
        yield name,*xy(pos,x,y),w,h,r,a,b


class Layout:
    def __init__(self,folder):
        raw=READ(folder/'fit.json')
        self.shapes={r:raw['library'][q]for r,q in raw['refs'].items()}
        self.rows=raw['rows']
        self.ref=raw['mapping']
        self.label={v:k for k,v in self.ref.items()}
        self.net=defaultdict(list)
        for r,info in self.rows.items():
            for n,signal in info['pins'].items():
                if signal:self.net[signal].append((r,n))
        self.sigs={r:{n for n in q['pins'].values()if n}for r,q in self.rows.items()}
        self.top=READ(HERE/'anchors.json')
        assert len(self.rows)==288 and len(self.top)==129
        self.folder=folder
    def local(self,r):return self.label.get(r,r)
    def pad(self,r,pos,n):
        return next((x,y)for k,x,y,*_ in pads(pos,self.shapes[r])if str(n)==str(k))
    def faces(self,r,pos):
        q=self.shapes[r]
        crop=box(pos,q)
        a,b,c,d=crop
        if r[0]=='H':
            return [(i,(a-.7,b-.7,c+.7,d+.7)) for i in ('F','B')]
        if r[0]=='J':
            return [(i,(a-.32,b-.32,c+.32,d+.32))for i in ('F','B')]
        if any(p[6]for p in q['pads']):return [('F',crop),('B',crop)]
        return [(pos[3]if len(pos)==4 else 'F',crop)]
