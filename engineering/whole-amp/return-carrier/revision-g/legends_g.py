"""Label both sides of the review board. Keep the output floating and identify each contact pair."""
from pathlib import Path
import json
from math import hypot
from board_model_g import Layout,READ,box,W,H
from place import OX,OY
from legends import k,mm,stamp,bbox,expanded,keys,prepare,places,occupy,Surface

class Face(Surface):
    def __init__(self):
        from collections import defaultdict
        self.width,self.height=W,H
        self.cells=defaultdict(list)
        for x in (5,W-5):
            for y in (5,H-5):self.add((x-4.35,y-4.35,x+4.35,y+4.35))


def relative(t):
    a,b,c,d=bbox(t)
    return a-OX,b-OY,c-OX,d-OY


def obstacles(board,lp,pos):
    sides={'F':Face(),'B':Face()}
    for f in board.GetFootprints():
        r=f.GetReference()
        side='B'if f.IsFlipped()else'F'
        if r[0]!='H':sides[side].add(box(pos[r],lp.shapes[r]))
        for g in f.GraphicalItems():
            if g.GetLayer()in(k.F_SilkS,k.B_SilkS):
                sides['F'if g.GetLayer()==k.F_SilkS else'B'].add(expanded(relative(g),.11))
        for pad in f.Pads():
            for tag,mask in [('F',k.F_Mask),('B',k.B_Mask)]:
                if pad.IsOnLayer(mask) or pad.GetDrillSize().x:sides[tag].add(expanded(relative(pad),.19))
    return sides


def locate(text,surface,side,x,y,h,spin=0,cap=.12):
    a,b=prepare(text,side,h)
    text.SetTextAngleDegrees(spin)
    text.SetPosition(mm((x+OX,y+OY)))
    bounds=expanded(relative(text),cap)
    if not surface.free(bounds):return None
    surface.add(bounds)
    text.SetVisible(True)
    return [side,round(x,3),round(y,3),spin,h]


# Each column is a pad. J3 is a floating pair. Do not put a ground mark beside either pole.
CONTACTS=[
    ('J1','IN',5,23.25),('J1','GND',5,33.13),
    ('J2','+15',69,62.26),('J2','GND',73.6,62.26),
    ('J3','LO+',101.5,28.6),('J3','LO-',101.5,38.65),
    ('J4','SEND',14,1.54),('J4','EN',18.5,1.54),
    ('J6','SEND',26,1.54),('J6','MATCH',30.5,1.54),
    ('J5','PLAY',42.5,1.54),('J5','SEND',38,1.54),
    ('J7','VP',44.5,62.48),('J7','R1',40,62.48)]
CAPTIONS=[('RENEGADE',89.35,3.65,1.42),('T05-G  /  FX',89.35,6.55,1.04),
          ('HOLD',96.75,12.4,1.22),('NO POWER',96.75,14.87,1.02),
          ('FLOATING',101.5,41.02,.91),('NO GND',101.5,42.85,.88)]


def print_marks(board,folder):
    lp=Layout(folder)
    pos=READ(folder/'both.json')['positions']
    refs={fp.GetReference():fp for fp in board.GetFootprints()}
    spaces=obstacles(board,lp,pos)
    strings=[]
    for side,sp in spaces.items():
        for num,(word,x,y,h) in enumerate(CAPTIONS+[(s,x,y,.82)for r,s,x,y in CONTACTS]):
            t=k.PCB_TEXT(board)
            t.SetText(word)
            t.SetUuid(stamp('T05-G/label/'+side+'/'+str(num)))
            placed=None
            for dx,dy in ((0,0),(0,.22),(0,-.22),(.35,0),(-.35,0),(.65,0),(-.65,0),(0,.48),(0,-.48)):
                placed=locate(t,sp,side,x+dx,y+dy,h)
                if placed:break
            if not placed and word=='GND' and x==5:
                placed=locate(t,sp,side,2.18,30.5,h,90,.1)
            strings.append([word,side,placed])
            if placed:board.Add(t)
    labels={}
    def order(r):
        return (0 if r.startswith(('J','TP'))else 1 if r[0]in 'ULKDQ' else 2 if r[0]=='C'else 3,r)
    for r in sorted(refs,key=order):
        fp=refs[r]
        side='B'if fp.IsFlipped()else'F'
        t=fp.Reference()
        sp=spaces[side]
        height=.86 if r[0]in 'JULK' else .8
        bounds=box(pos[r],lp.shapes[r])
        a,b,c,d=bounds
        center=((a+c)/2,(b+d)/2)
        w,h=prepare(t,side,height)
        hit=None
        for _,x,y,rot,hx,hy in places(bounds,w,h,True):
            if r[0]in'RC' and hypot(x-center[0],y-center[1])>max((c-a)/2,(d-b)/2)+1.6:continue
            if not sp.free(occupy(sp,hx,hy,x,y)):continue
            hit=locate(t,sp,side,x,y,height,90*rot)
            if hit:break
        if not hit:
            # Keep the field positions for the component finder. Leave crowded references off the silk.
            t.SetLayer(k.B_Fab if side=='B'else k.F_Fab)
            t.SetMirrored(side=='B')
            t.SetTextSize(mm((.74,.74)))
            t.SetTextThickness(k.FromMM(.12))
            t.SetTextAngleDegrees(90 if d-b>c-a else 0)
            t.SetPosition(mm((OX+center[0],OY+center[1])))
            t.SetVisible(False)
        labels[r]=hit
    (folder/'legends.json').write_text(json.dumps(dict(refs=labels,marks=strings),indent=1)+'\n')
    print('legends_g.py',sum(bool(v)for v in labels.values()),'linked designators',len(strings),
        'caption targets',[(t,f)for t,f,v in strings if not v],'omitted',
        [r for r,v in labels.items()if not v and r[0]in 'JTUK'],'assembly only',flush=True)
