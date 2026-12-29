"""Finish remaining connections on a finer mesh. Only edit the unattached branches."""
from routes_g import *
from finish_g import prune
from math import hypot


def route_key(lp,base,problem,step,flip=False):
    name,want,start=problem
    ids,blocks,sites=physical(lp,base)
    src=next(p for p in sites[name] if p[-1]==start)
    dst=next(p for p in sites[name] if p[-1]==want)
    if name in ('OK','RUN'):
        targets=[(x,y,.6,.6,.30,15,'tree')for n,x,y,d,h in base['vias'] if n==name]
        src=min(targets,key=lambda p:hypot(p[0]-dst[0],p[1]-dst[1]))
    group=[src,dst]if not flip else [dst,src]
    tasks=[(W,H,step,4,1,0,len(blocks),1,-1,.6,3.1,110000),(.2,.2),*blocks,
        (ids[name],name,.20,0,1.,len(group),15,0),*group]
    prompt='\n'.join(' '.join(map(str,row))for row in tasks)+'\n'
    run=subprocess.run([str(lp.folder/'route_g')],input=prompt,capture_output=True,text=True,check=True)
    if 'X 'in run.stdout:return False
    lines=[]
    for row in run.stdout.splitlines():
        kind,net,*v=row.split()
        if kind=='V':
            q=[net,*map(float,v),.6,.3]
            if q not in base['vias']:base['vias'].append(q)
        else:
            assert kind=='T'
            i,x,y,u,v,w=map(float,v)
            lines.append([net,LAYERS[int(i)],x,y,u,v,w])
    for n,i,x,y,u,v,w in junctions(lines,base['vias']):
        base['tracks'].append([n,i,w,[x,y],[u,v]])
    return True


def finalize(folder,base):
    lp=Layout(folder)
    # Restore the complete array for the finer path search, then remove unused barrels.
    for n,x,y in base.get('unused_escapes',[]):
        if n in ('SD_DRV','PLAY'):base['vias'].append([n,x,y,.6,.3])
    missing=[]
    completed=[]
    for item in base['routed_misses']:
        ok=route_key(lp,base,item,.05) or route_key(lp,base,item,.05,True)
        (completed if ok else missing).append(item)
        print('detail_g.py',item,ok,flush=True)
    base.update(routed_misses=missing,completed_fine=completed)
    base['routed_close']=validate_drills(lp,base)
    return base


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    assert root.name=='carrier-g'
    base=READ(root/'routed.json')
    doc=finalize(root,base)
    (root/'detail.json').write_text(json.dumps(doc,indent=1)+'\n')
    print('detail_g.py',len(doc['tracks']),len(doc['vias']),doc['routed_misses'])
