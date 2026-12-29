"""Reconcile all fitted pins. Resolve trial endpoint areas and physical diameters."""
from binding import *
from board_links import LINKS
from service_links import OTHER
import math

def group_ports(plan,terminal,fitted):
    # Use the installed projection for each header. Keep raw pin numbers separate
    # from the order in the mated view. The latter still needs a keying check.
    ports={}
    for name,board in plan['boards'].items():
        for k,b in board['ports'].items():
            ports['T05.'+k if name=='T05' else k]=(name,b)
    for key,b in plan['boxes'].items():
        ports[key]=(key,b)
    for k,(x,y) in plan['panel']['shafts'].items():
        ports[k]=('controls',[x-10,y-10,363.5,x+10,y+10,379])
    ports['lamp']=('controls',plan['pieces']['controls'][1])
    ports['speaker']=('tabs',terminal)
    ports['GB1']=('in',plan['boxes']['in'])
    ports['white']=('tank',[316,68,6,348,108,43])
    ports['red']=('tank',[198,68,6,230,108,43])
    return ports

def paths():
    knobs=[f'pot{i} J{1010+i} RV{i} tone 3 1.72' for i in range(1,10)]
    return LINKS.splitlines()+knobs+OTHER.splitlines()

def diameter(od,n):
    # Circumscribe a compact symmetric grouping of equal round leads.
    # The single marked jacket already includes its cores and insulation.
    k=float(od.rstrip('*'))
    if n==1 or od.endswith('*'):return k
    d=k*(1+1/math.sin(math.pi/n))
    return math.ceil(d*10)/10

def collect(plan,terminal,slots):
    ports=group_ports(plan,terminal,slots)
    used=defaultdict(list)
    def end(text,name,n):
        port,_,bits=text.partition(':')
        host,rect=ports[port]
        if port in slots:
            selected=slots[port]
            occupied=[k for k,u in selected.items()if u['net']!='EMPTY']
            pins=list(map(int,bits))if bits else occupied
            assert set(pins)<=set(occupied)and len(pins)==n,(port,pins,n)
            for k in pins:
                used[f'{port}.{k}'].append(name)
        else:
            assert not bits
            pins=[]
        return dict(port=port,host=host,area=rect,pins=pins)
    results={}
    for text in paths():
        key,x,y,which,num,od=text.split()
        n=int(num)
        assert key not in results
        sides=[end(z,key,n)for z in (x,y)]
        assert sides[0]['host']!=sides[1]['host']
        results[key]=dict(group=which,leads=n,sides=sides,outside_mm=diameter(od,n),
                          individual_mm=None if od.endswith('*')else float(od),
                          fitted=any(s['pins']for s in sides))
    all_slots={f'{k}.{i}':r for k,rows in slots.items()for i,r in rows.items()}
    assert len(used)==162
    assert set(used)=={k for k,v in all_slots.items()if v['net']!='EMPTY'}
    branches={k:links for k,links in used.items()if len(links)>1}
    assert set(branches)=={'J1101.1','J1102.1','J1102.2','J1102.3'}
    return dict(contact_source=digest(SLOTS),contacts=len(all_slots),populated=len(used),
                slots={k:dict(v,paths=used.get(k,[]))for k,v in all_slots.items()},
                branches=branches,links=results,hardware=False,terminated=False)

if __name__=='__main__':
    assert __debug__
    import json
    cfg,p,t,slots=setup()
    z=collect(p,t,slots)
    s=json.dumps(z,indent=1,sort_keys=True,allow_nan=False,ensure_ascii=False)+'\n'
    f=E/'branches.json'
    if sys.argv[1:]==['--save']:f.write_text(s)
    assert f.read_text()==s
    print(z['contacts'],z['populated'],len(z['links']),sum(v['fitted']for v in z['links'].values()),z['branches'])
