"""Optioneering only. Use code blocks on a fixture. Never alter a purchased connector."""
from contacts import read
from allocation import E,sys,itertools,json
from functools import lru_cache
from math import hypot
from collections import Counter

@lru_cache(maxsize=None)
def flip(code,n,orientation):
    m=n//2
    return frozenset((m-1-i%m if orientation&1 else i%m)+m*((i//m)^(orientation>>1)) for i in code)
@lru_cache(maxsize=None)
def choose(n):
    expanded=[];words=[]
    for pins in itertools.combinations(range(n),n//2):
        x=frozenset(pins)
        views=[flip(x,n,o) for o in range(4)]
        if all(len(x-other)>=2 for other in views[1:]+expanded):
            words.append(x);expanded+=views
    return words

PITCH=1.90
PIN=.90
SOCKET=1.36
WALL=.85
EDGE=.40
DELTA=.10
SIZE=.05
def dimensions(n):
    return (round(PITCH*(n//2-1)+SOCKET+2*WALL,3),round(PITCH+SOCKET+2*WALL,3))
def screen(patterns):
    counts=Counter()
    scenarios=[]
    for mate,words in patterns.items():
        sites=sorted(words)
        n=len(words[sites[0]])*2
        for a,b,rotation in itertools.product(sites,sites,range(4)):
            male=flip(words[a],n,rotation)
            blocked=male-words[b]
            if a==b and rotation==0:
                assert not blocked
                counts['matched']+=1
                continue
            assert len(blocked)>=2
            counts['rejected']+=1
            for broken in male:
                assert (male-{broken})-words[b]
                counts['single_missing']+=1
            for extra in set(range(n))-words[b]:
                assert male-(words[b]|{extra})
                counts['single_extra']+=1
            scenarios.append([a,b,rotation,len(blocked)])
    counts['minimum_stops']=min(v[-1]for v in scenarios)
    return dict(counts=counts,cases=scenarios)
def distance(a,b):
    return hypot(max(a[0]-b[2],b[0]-a[2],0),max(a[1]-b[3],b[1]-a[3],0))
def try_boxes(pos,n,parts,limits,lines):
    x,y,p,q=parts[pos]['yard']
    w,h=dimensions(n);cx=(x+p)/2;cy=(y+q)/2
    locations={}
    for side in ('left','right','front','back'):
        orient=side in ('left','right')
        dx,dy=(h/2,w/2) if orient else (w/2,h/2)
        x0={'left':x-EDGE-dx,'right':p+EDGE+dx}.get(side,cx)
        y0={'front':y-EDGE-dy,'back':q+EDGE+dy}.get(side,cy)
        box=[round(t,4)for t in (x0-dx,y0-dy,x0+dx,y0+dy)]
        hazards=[]
        if box[0]<limits[0]+1 or box[1]<limits[1]+1 or box[2]>limits[2]-1 or box[3]>limits[3]-1:hazards.append('outer')
        for _,a,b in lines:
            rect=[min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])]
            if distance(box,rect)<1:hazards.append('cut');break
        for ref,v in parts.items():
            if ref==pos or v.get('back',v.get('rear',False)):continue
            if distance(box,v['yard'])<EDGE-1e-6:hazards.append(ref)
        locations[side]=dict(xy=box,conflicts=hazards)
    return locations
def assign(locations,plan,names):
    selected={};best={}
    def consider(i):
        nonlocal best
        if len(selected)+len(names)-i<=len(best):return
        if i==len(names):
            best=dict(selected);return
        site=names[i]
        for side,q in locations[site].items():
            if q['conflicts']:continue
            if any(plan[site]==plan[s]and distance(q['xy'],locations[s][t]['xy'])<EDGE for s,t in selected.items()):continue
            selected[site]=side;consider(i+1);del selected[site]
        consider(i+1)
    consider(0)
    return best
def trial():
    design=read('native')['boards']
    design['main']=read('direct_board')
    plan={ref:k for k,b in design.items()if k!='return'for ref in b['parts']}
    stages=read('harness')['risks']
    report={}
    for key in ('panel','goal'):
        patterns={};locations={};codes={}
        for mate,sites in stages[key]['groups'].items():
            n=next(m for m in (8,10,12)if len(choose(m))>=len(sites))
            patterns[mate]=dict(zip(sites,choose(n)))
            for ref,word in patterns[mate].items():
                board=design[plan[ref]]
                locations[ref]=try_boxes(ref,n,board['parts'],board['limits'],board['outline'])
                codes[ref]=dict(board=plan[ref],mate=mate,pins=sorted(word),n=n,mm=dimensions(n))
        names=sorted(codes,key=lambda nm:sum(not v['conflicts'] for v in locations[nm].values()))
        choice=assign(locations,plan,names)
        report[key]=dict(test=screen(patterns),positions=locations,design=codes,choice=choice,open=sorted(set(codes)-set(choice)))
        print(key,report[key]['test']['counts'],len(choice),'of',len(locations),report[key]['open'])
    gap=round((SOCKET-SIZE-PIN-SIZE)/2-DELTA,4)
    rib=round(PITCH-SOCKET-SIZE,4)
    assert gap>0 and rib>0
    return dict(trials=report,greedy={n:len(choose(n))for n in (8,10,12)},units='mm',pitch=PITCH,post=PIN,
                socket=SOCKET,edge_wall=WALL,edge_gap=EDGE,size_plus_minus=SIZE,offset_each_axis=DELTA,edge_margin=gap,
                rib_min=rib,limits='Two rows of square trial posts. Check centers at a positive stop. No tilt. No force or deflection model. The available rectangles exclude front courtyards and drawing segments. Neither collar nor support nor cable approach is proved.',
                ordered=False,approved=False,physical=False)
if __name__=='__main__':
    assert __debug__
    fn=E/'keying.json';content=json.dumps(trial(),ensure_ascii=False,indent=1)+'\n'
    if sys.argv[1:]==['--save']:fn.write_text(content)
    assert fn.read_text()==content
