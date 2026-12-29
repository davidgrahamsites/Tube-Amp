"""Attach low-voltage surface lands to local supply planes without via-in-pad."""
from math import hypot
from shapely import Point,LineString,box
from centers import placed,distance


def objects(parts,layout):
    for ref,part in parts.items():
        for num,net,level,x,y,w,h,r,drill,_ in placed(part,layout['centers'][ref]):
            if w==h==2*r:
                shape=Point(x,y)
            else:
                shape=box(x-w/2+r-1e-7,y-h/2+r-1e-7,x+w/2-r+1e-7,y+h/2-r+1e-7)
            yield (net,shape,r,distance('process',level),ref+'.'+num,x,y,w,h,drill)


def candidate(x,y,land,pin,straight,extra):
    candidates=[]
    for w in ([1.1,.95,.8] if pin=='L201.2' else [.60,.52,.40,.3]):
        if pin.startswith('U3.') and w>.30:continue
        for u,v in [(1,0),(-1,0),(0,-1),(0,1),(1,-1),(-1,1),(1,1),(-1,-1)]:
            if extra and u==straight[0] and v==straight[1]:continue
            for n in range(1 if land else 0,33):
                t=n*.125
                a=round(x+t*u,5);b=round(y+t*v,5)
                length=hypot(a-x,b-y)
                if length>0 and length<.70:continue
                score=length+.25*int(u*v!=0)+1.5*(1.-w)
                if pin=='L201.2' and u<0:score+=3.
                candidates.append((score,a,b,w,u,v))
    return sorted(candidates)


def feed(parts,layout,plan,starts):
    from shapely import distance as geometric_distance
    import numpy as np
    pads=list(objects(parts,layout))
    fixed=plan['fixed']
    prior=plan.get('fixed_vias',[])
    holes=[]
    used=set()
    jets=[]
    for net,g,r,min_gap,key,x,y,w,h,drill in pads:
        if net not in plan['pours'] or drill:continue
        at=starts.get(key)
        if at:
            x,y=at[1]
        if (net,x,y)in used:continue
        used.add((net,x,y))
        jets.append((key,net,x,y,bool(at)))
    # Keep both device launches and the inductor feed clear before fitting passives.
    def rank(row):
        p=row[0]
        return (0 if p.startswith('U') else 1 if p=='L201.2' else 2,p)
    sites={key:(net,x,y) for key,net,x,y,_ in jets}
    paired={'U301.5':'C354.1','U302.5':'C355.1','C223.1':'U211.6'}
    for key,net,x,y,launch in sorted(jets,key=rank):
        if key in paired:
            other,a,b=sites[paired[key]]
            assert other==net and abs(b-y)<=.22 and abs(a-x)<2.5
            # End within the capacitor land and keep the short bypass connection straight.
            fixed.append([net,0,x,y,a,y,.48])
            continue
        last=None
        for rep in range(2 if key=='L201.2' else 1):
            obstacles=[]
            for other,g,r,gap,p,u,v,w,h,drill in pads:
                if abs(x-u)>16+w or abs(y-v)>16+h:continue
                obstacles.append((other,g,r,gap,True))
            for other,lay,u,v,a,b,w in fixed:
                # A through-hole can hit a fixed trace on any layer.
                obstacles.append((other,LineString([(u,v),(a,b)]),w*.5,.25,False if lay==0 else None))
            for other,u,v,d,drill in prior+holes:
                obstacles.append((other,Point(u,v),d/2,.25,True))
            geom=np.array([z[1] for z in obstacles],dtype=object)
            limits=np.array([r+(.48+(.21 if other==net else gap+.07) if pad or other!=net else -100.)
                              for other,g,r,gap,pad in obstacles])
            avoid=np.array([r+(gap+.042 if other!=net and pad is not None else -100.) for other,g,r,gap,pad in obstacles])
            for _,a,b,w,u,v in candidate(x,y,not launch,key,last,rep):
                _,left,top,right,bottom=plan['pours'][net]
                if not (left+1<a<right-1 and top+1<b<bottom-1):continue
                if np.any(geometric_distance(geom,Point(a,b))<limits):continue
                if (a,b)!=(x,y):
                    if np.any(geometric_distance(geom,LineString([(x,y),(a,b)]))<avoid+w/2):continue
                    fixed.append([net,0,x,y,a,b,w])
                holes.append([net,a,b,*plan['via']])
                last=(u,v)
                break
            else:raise ValueError(('No plane entry',key,x,y,rep))
    return holes
