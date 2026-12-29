"""Assign board identification and native linked references. Keep solder openings clear."""
from collections import defaultdict
from math import hypot,floor
from assemble import k,mm,stamp
from perimeter import shoulders


def bbox(item):
    q=item.GetBoundingBox()
    return (*k.ToMM(q.GetOrigin()),*k.ToMM(q.GetEnd()))


def expanded(box,d):
    x,y,a,b=box
    return x-d,y-d,a+d,b+d


def keys(box):
    x,y,a,b=box
    for i in range(floor(x/5),floor(a/5)+1):
        for j in range(floor(y/5),floor(b/5)+1):
            yield i,j


class Surface:
    def __init__(self,shape):
        self.cells=defaultdict(list)
        self.width,self.height=map(max,zip(*shape))
        for u,v in shoulders(shape):
            self.add((u-.65,v-.65,self.width,self.height))
    def add(self,box):
        for k in keys(box):self.cells[k].append(box)
    def free(self,box):
        x,y,u,v=box
        if min(x,y,self.width-u,self.height-v)<.58:return False
        for key in keys(box):
            for a,b,c,d in self.cells[key]:
                if x<c and u>a and y<d and v>b:return False
        return True


def prepare(text,face,h):
    text.SetLayer(k.F_SilkS if face=='F' else k.B_SilkS)
    text.SetMirrored(face=='B')
    text.SetTextSize(mm((h,h)))
    text.SetTextThickness(k.FromMM(.16 if h>=1 else .145))
    text.SetTextAngleDegrees(0)
    text.SetPosition(mm((0,0)))
    x,y,u,v=bbox(text)
    return max(abs(x),abs(u))+.12,max(abs(y),abs(v))+.12


def occupy(space,w,h,x,y):
    return (x-w,y-h,x+w,y+h)


def places(box,w,h,front,vertical_ok=True):
    a,b,c,d=box
    cx,cy=(a+c)/2,(b+d)/2
    candidates=[]
    for turn in range(2 if vertical_ok else 1):
        hx,hy=(h,w) if turn else (w,h)
        if not front:
            for dx in (0,-.7,.7,-1.45,1.45,-2.35,2.35,-3.3,3.3,-4.3,4.3):
                for dy in (0,-.7,.7,-1.45,1.45,-2.25,2.25,-3.35,3.35):
                    candidates.append((hypot(dx,dy)+.3*turn,cx+dx,cy+dy,turn,hx,hy))
        for gap in (.07,.46,1.02,1.72):
            for off in (0,.75,-.75,1.50,-1.50,2.25,-2.25):
                score=abs(off)*.60+gap+.32*turn+(0 if front else 2)
                for align in (-1,1):
                    x=cx+off
                    y=(b-hy-gap if align<0 else d+hy+gap)
                    candidates.append((score+hy*.28+(0 if align<0 else .12),x,y,turn,hx,hy))
                    x=(a-hx-gap if align<0 else c+hx+gap)
                    y=cy+off
                    candidates.append((score+hx*.28+.16,x,y,turn,hx,hy))
    return sorted(candidates)


def dense(box,w,h):
    a,b,c,d=box
    cx,cy=(a+c)/2,(b+d)/2
    for dx,dy in sorted(((i*.25,j*.25) for i in range(-20,21) for j in range(-20,21)
                         if i*i+j*j<=400),key=lambda q:hypot(*q)):
        yield 0,cx+dx,cy+dy,0,w,h
        yield 0,cx+dx,cy+dy,1,h,w


def label(text,box,side,space,height,tight=False):
    w,h=prepare(text,side,height)
    for _,x,y,angle,hx,hy in (dense(box,w,h) if tight else places(box,w,h,side=='F')):
        x,y=round(x,3),round(y,3)
        area=occupy(space,hx,hy,x,y)
        if not space.free(area):continue
        text.SetTextAngleDegrees(90*angle)
        text.SetPosition(mm((x,y)))
        space.add(area)
        return [side,x,y,90*angle,height]


def inscription(b,name,space,side,height,key,pt=None):
    text=k.PCB_TEXT(b)
    text.SetText(name)
    text.SetUuid(stamp('legend/'+key))
    w,h=prepare(text,side,height)
    if pt is None:
        options=((ix*.5,iy*.5) for iy in range(3,int(space.height*2))
                 for ix in range(3,int(space.width*2)))
    else:
        cx,cy=pt
        xy=[(x*.45,y*.45) for x in range(-10,11) for y in range(-10,11)
                  if 2<=.45*hypot(x,y)<=4.4 and (x*y==0 or abs(x)==abs(y))]
        options=((cx+x,cy+y) for x,y in sorted(xy,key=lambda z:hypot(*z)))
    for x,y in options:
        area=occupy(space,w,h,x,y)
        if space.free(area):
            text.SetPosition(mm((x,y)))
            space.add(area)
            b.Add(text)
            return [side,x,y,height]
    return None


def apply(board,tag,shape):
    spaces={s:Surface(shape) for s in ('F','B')}
    frames={};parts={};pins={}
    for fp in board.GetFootprints():
        ref=fp.GetReference()
        parts[ref]=fp
        fp.BuildCourtyardCaches()
        court=fp.GetCourtyard(k.F_CrtYd)
        if court.OutlineCount():
            z=court.BBox()
            box=(*k.ToMM(z.GetOrigin()),*k.ToMM(z.GetEnd()))
        else:
            box=bbox(fp)
        frames[ref]=box
        spaces['F'].add(box)
        if ref.startswith('H'):
            x,y=k.ToMM(fp.GetPosition())
            for sp in spaces.values():sp.add((x-4.25,y-4.25,x+4.25,y+4.25))
        for g in fp.GraphicalItems():
            if g.GetLayer() in (k.F_SilkS,k.B_SilkS):
                spaces['F' if g.GetLayer()==k.F_SilkS else 'B'].add(expanded(bbox(g),.11))
        for p in fp.Pads():
            if ref.startswith('J') and p.GetNumber()=='1':
                pins.setdefault(ref,k.ToMM(p.GetPosition()))
            for side,mask in [('F',k.F_Mask),('B',k.B_Mask)]:
                if p.IsOnLayer(mask) or p.GetDrillSize().x:
                    spaces[side].add(expanded(bbox(p),.26))
    for t in board.GetTracks():
        if isinstance(t,k.PCB_VIA):
            for sp in spaces.values():sp.add(expanded(bbox(t),.16))
    ids=[]
    name={'power':'POWER + CONTROL','main':'MAIN','reverb':'REVERB'}[tag]
    for msg,key in [('RENEGADE   /   '+name+'   /   B1','tag'),('HV   /   REVIEW ONLY','status')]:
        for side in ['F','B']:
            v=inscription(board,msg,spaces[side],side,1.12,tag+'/'+key)
            if v:
                ids.append([msg,v])
                break
        else:raise RuntimeError(('No board ID space',tag,key))
    marks={}
    for ref,xy in sorted(pins.items()):
        marks[ref]=inscription(board,'1',spaces['B'],'B',.94,tag+'/'+ref,xy)
    def rank(r):
        return (0 if r.startswith('J') else 1 if r.startswith(('D','U','Q','K')) else 2, -len(r),r)
    labels={}
    for r in sorted(parts,key=rank):
        text=parts[r].Reference()
        text.SetVisible(True)
        for side in ('F','B'):
            v=label(text,frames[r],side,spaces[side],.94 if r[0] in 'JUK' else .88)
            if v:break
        if not v:
            v=label(text,frames[r],'B',spaces['B'],.82,True)
        if not v:
            text.SetVisible(False)
            text.SetLayer(k.F_Fab)
            text.SetMirrored(False)
            text.SetPosition(parts[r].GetPosition())
        labels[r]=v
    nfront=sum(bool(v) and v[0]=='F' for v in labels.values())
    print(tag,'references',nfront,'front',sum(bool(v) for v in labels.values())-nfront,'back',
        [r for r,v in labels.items() if not v],'omitted',flush=True)
    return dict(ids=ids,refs=labels,pin_one=marks)
