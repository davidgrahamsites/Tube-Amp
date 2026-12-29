"""Remove only unused single-layer signal drill barrels. Retain the original front trace."""
from collections import defaultdict
from math import hypot


def prune(model):
    # These labeled vias start under the TSSOP body and can join a front trace without a via.
    ends={tuple(p)for p in model['ends'].values()}
    retain=[]
    pruned=[]
    for via in model['vias']:
        n,x,y,diam,hole=via
        if (x,y)in ends and n not in ('VP','VA','V3','GND'):
            layers=set()
            for net,layer,w,(u,v),(a,b)in model['tracks']:
                if n!=net:continue
                t=min(1.,max(0.,((x-u)*(a-u)+(y-v)*(b-v))/((a-u)**2+(b-v)**2)))
                gap=hypot(x-u-t*(a-u),y-v-t*(b-v))
                if gap<(diam+w)*.5-1.e-6:layers.add(layer)
            if layers=={0}:
                pruned.append([n,x,y])
                continue
        retain.append(via)
    model['vias']=retain
    model['unused_escapes']=pruned
    print('finish_g.py',len(pruned),'single-layer escape vias removed',flush=True)
