"""Split straight through-runs at a via without moving any copper."""
from math import hypot


def junctions(lines,holes):
    result=[]
    for name,l,x,y,u,v,w in lines:
        snap=[]
        for net,a,b,_,_ in holes:
            if name!=net or (a,b) in ((x,y),(u,v)):continue
            if abs((a-x)*(v-y)-(b-y)*(u-x))>1.e-6:continue
            if (a-x)*(a-u)+(b-y)*(b-v)>=0:continue
            snap.append((hypot(a-x,b-y),a,b))
        for _,a,b in sorted(snap):
            result.append([name,l,x,y,a,b,w])
            x,y=a,b
        result.append([name,l,x,y,u,v,w])
    return result
