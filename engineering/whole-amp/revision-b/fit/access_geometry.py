"""Read current mounting references and drawing bounds. Never load a board in an editor."""
from collections import Counter
from hashlib import sha256
from math import cos,sin,radians,hypot,isclose
from pathlib import Path
import sexpdata
import json

W=Path(__file__).resolve().parents[2]
SOURCE=W/'three-board-layout'/'boards'


def children(x,*tags):
    return [t for t in x if isinstance(t,list) and t and str(t[0]) in tags]


def first(x,tag):
    return next(iter(children(x,tag)),[])[1:]


def point(at,p):
    # Native coordinates increase downward. Local graphic positions are pre-flipped on B.Cu.
    x,y,*angle=at
    q=radians(angle[0] if angle else 0)
    u,v=p[:2]
    return x+u*cos(q)+v*sin(q),y-u*sin(q)+v*cos(q)


def bounds(pts):
    x,y=zip(*pts)
    return [min(x),min(y),max(x),max(y)]


def xy(g,typ):
    xy0=first(g,'start')
    end=first(g,'end')
    if typ=='fp_line':
        yield xy0
        yield end
    elif typ=='fp_rect':
        yield from (xy0,end,(xy0[0],end[1]),(end[0],xy0[1]))
    elif typ=='fp_circle':
        u,v=first(g,'center')[:2]
        r=hypot(end[0]-u,end[1]-v)
        yield from ((u-r,v-r),(u+r,v+r),(u-r,v+r),(u+r,v-r))
    elif typ=='fp_poly':
        for p in children(first(g,'pts'),'xy'):yield p[1:]
    elif typ=='fp_arc':
        # Use the whole parent circle. Keep this conservative bound explicit in the result.
        a,b=xy0[:2]
        c,d=first(g,'mid')[:2]
        e,f=end[:2]
        det=2*(a*(d-f)+c*(f-b)+e*(b-d))
        assert abs(det)>1e-12
        u=((a*a+b*b)*(d-f)+(c*c+d*d)*(f-b)+(e*e+f*f)*(b-d))/det
        v=((a*a+b*b)*(e-c)+(c*c+d*d)*(a-e)+(e*e+f*f)*(c-a))/det
        r=hypot(u-a,v-b)
        yield from ((u-r,v-r),(u+r,v+r),(u-r,v+r),(u+r,v-r))
    else:raise ValueError(typ)


def pad_box(at,pad):
    location=first(pad,'at')
    x,y=point(at,location)
    a=location[2] if len(location)>2 else 0
    u,v=first(pad,'size')[:2]
    # Rectangle over rounded, oval and circular pads. Pad angles are absolute.
    return bounds([point((x,y,a),(s*u/2,t*v/2)) for s in (-1,1) for t in (-1,1)])


def read(name):
    path=SOURCE/f'Renegade_{name}.kicad_pcb'
    raw=path.read_bytes()
    digest=sha256(raw).hexdigest()
    tree=sexpdata.loads(raw.decode('utf-8'))
    holes={}
    parts={}
    arcs=[]
    types=Counter()
    for f in children(tree,'footprint'):
        ref=next(g[2] for g in children(f,'property') if g[1]=='Reference')
        pos=first(f,'at')
        side=first(f,'layer')[0].split('.')[0]
        assert side in ('F','B') and ref not in holes and ref not in parts
        pads=children(f,'pad')
        if f[1].startswith('MountingHole:'):
            assert ref.startswith('H') and len(pads)==1
            p=pads[0]
            assert str(p[2])=='np_thru_hole' and str(p[3])=='circle'
            assert isclose(first(p,'drill')[0],3.2)
            holes[ref]=point(pos,first(p,'at'))
            continue
        groups={}
        for g in f[1:]:
            if not isinstance(g,list) or not str(g[0]).startswith('fp_'):continue
            layer=first(g,'layer')
            if not layer or layer[0] not in ('F.Fab','B.Fab','F.CrtYd','B.CrtYd'):continue
            if str(g[0]) in ('fp_text','fp_text_box'):continue
            if str(g[0])=='fp_arc':arcs.append(ref)
            types[str(g[0])]+=1
            pts=groups.setdefault(layer[0],[])
            pts.extend(point(pos,p) for p in xy(g,str(g[0])))
        drawings={k:bounds(v) for k,v in groups.items()}
        lands=[]
        for p in pads:
            faces=[s for s in ('F','B') if s+'.Cu' in first(p,'layers') or '*.Cu' in first(p,'layers')]
            if not faces:continue
            lands.append(dict(n=str(p[1]),sides=faces,box=pad_box(pos,p),shape=str(p[3]),center=point(pos,first(p,'at'))))
        parts[ref]=dict(name=f[1],side=side,drawing=drawings,lands=lands)
    assert len(holes)=={'Main':4,'PowerControl':6,'Reverb':4}[name]
    assert sha256(path.read_bytes()).hexdigest()==digest
    no_shape=[k for k,v in parts.items() if not v['drawing']]
    return dict(sha256=digest,holes=holes,parts=parts,unknown=no_shape,
                arc_bounds=sorted(set(arcs)),graphics=types)


def run():
    assert all(isclose(x,y,abs_tol=1e-10) for x,y in zip(point((2,3,90),(1,4)),(6,2)))
    assert bounds([(4,3),(2,8)])==[2,3,4,8]
    result={k:read(k) for k in ('Main','PowerControl','Reverb')}
    for k,v in result.items():
        print(k,len(v['parts']),v['holes'],len(v['unknown']),v['arc_bounds'],flush=True)
    return result


if __name__=='__main__':run()
