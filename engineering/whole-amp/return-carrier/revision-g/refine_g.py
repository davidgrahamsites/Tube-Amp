"""Reconnect constrained branches by moving only the adjacent signal tracks."""
from copy import deepcopy
from detail_g import route_key,prune
from routes_g import *

def reset_trial(old,fan,keys):
    seed=deepcopy(old)
    assert old['tracks'][:len(fan['tracks'])]==fan['tracks']
    seed['tracks']=fan['tracks']+[s for s in old['tracks'][len(fan['tracks']):]if s[0]not in keys]
    seed['vias']=[q for q in old['vias']if q[0]not in keys]+[q for q in fan['vias']if q[0]in keys]
    return seed


def replace(lp,old,fan,issue,clear,step):
    work=reset_trial(old,fan,clear)
    name=issue[0]
    if name=='SD_DRV':
        key=['SD_DRV',55.5,14.9,.6,.3]
        assert key in fan['vias']
        if key not in work['vias']:work['vias'].append(key)
    if not route_key(lp,work,issue,.05,True):return None,'pin'
    ids,blocks,pins=physical(lp,work)
    tasks=[(W,H,step,4,1,0,len(blocks),len(clear),-1,.6,2.8,175000),(.2,.2),*blocks]
    for n in clear:
        group=pins[n]
        assert len(group)>1 and n not in PLANES
        tasks.append((ids[n],n,.20,0,1.,len(group),15,0))
        tasks.extend(group)
    inp='\n'.join(' '.join(map(str,row))for row in tasks)+'\n'
    result=subprocess.run([str(lp.folder/'route_g')],input=inp,text=True,capture_output=True,check=True)
    lines=[]
    for r in result.stdout.splitlines():
        kind,n,*v=r.split()
        if kind=='X':return None,'blocked '+n
        if kind=='V':work['vias'].append([n,*map(float,v),.6,.3])
        elif kind=='T':
            i,x,y,u,b,w=map(float,v)
            lines.append([n,LAYERS[int(i)],x,y,u,b,w])
        else:raise ValueError(r)
    for n,i,x,y,u,b,w in junctions(lines,work['vias']):work['tracks'].append([n,i,w,[x,y],[u,b]])
    work['routed_misses'].remove(issue)
    work.setdefault('fine_moves',[]).append([issue,clear,step])
    return work,'corrected'

MOVE={'SD_DRV':['FAULTZ'],'OK':['MR1 MR2'],'RUN':['R1']}


def run(folder):
    lp=Layout(folder)
    source=READ(folder/'detail.json')
    fan=READ(folder/'fan.json')
    for issue in list(source['routed_misses']):
        for group in MOVE.get(issue[0],[]):
            out,msg=replace(lp,source,fan,issue,group.split(),.05)
            print('refine_g.py',issue[0],group,msg,flush=True)
            if out is not None:
                source=out
                break
    assert not source['routed_misses']
    prune(source)
    source['routed_close']=validate_drills(lp,source)
    print('refine_g.py',len(source['tracks']),len(source['vias']),source['routed_misses'])
    (folder/'fine.json').write_text(json.dumps(source,indent=1)+'\n')

if __name__=='__main__':
    assert __debug__
    home=Path(sys.argv[1]).resolve()
    assert home.name=='carrier-g'
    run(home)
