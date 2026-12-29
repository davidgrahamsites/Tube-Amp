"""Explore single open circuits at the six restart pickups and eight capacitor returns."""
from collections import defaultdict,deque
from hashlib import sha256
from pathlib import Path
import json
import csv

E=Path(__file__).resolve().parents[1]/'evidence'
NAMES=('B_RAW','B_SCREEN','SCREEN_LIMITED','SCREEN_MON','B_PRE','B_EARLY')
# Each tuple lists the high terminals. The separate screen capacitor is behind 47 ohms.
STORAGE=(('C29','C30'),('C26',),('Coutcap',),('Cmonitor',),('C13','C25'),('C12',))
CAPS=[ref for group in STORAGE for ref in group]


def read_inputs():
    with (E/'wire-check.csv').open(encoding='utf-8-sig') as f:
        contacts={r['Drawing contact']:r for r in csv.DictReader(f)}
    packages=json.loads((E/'power-packages.json').read_text())
    units={q['ref']:q for q in packages['parts']}
    schedule=[]
    for i,(rail,parts) in enumerate(zip(NAMES,STORAGE,strict=True),1):
        for r in parts:
            if r in units:
                assert units[r]['pins']=={'1':rail,'2':'GND'}
            else:
                assert r in ('Coutcap','Cmonitor')
        for lane,pick in [('A','JP024'),('B','JP025')]:
            pin=f'{pick}.{i}'
            assert units[pick]['pins'][str(i)]==contacts[pin]['Net']==rail
            proposed=parts[0 if lane=='A' else -1]+'.1'
            if lane=='A' and i==3:proposed='SCREEN_LIMITED before Routcap'
            schedule.append(dict(lane=lane,channel=i,reference_pin=pin,original_net=rail,
                proposed_tap=proposed,through_screen_plug=lane=='A' and i in (3,4),
                separate_lead_required=lane=='B' and i in (3,4)))
    for n in (1,2):
        pin=f'JP023.{n}'
        assert units['JP023']['pins'][str(n)]==contacts[pin]['Net']==NAMES[n+1]
        assert contacts[pin]['Study only']=='P-screen' and contacts[pin]['Slot']==str(n+1)
    return schedule


def topology(split):
    edges={}
    def edge(tag,p,q):
        assert tag not in edges
        edges[tag]=(p,q)
    for i,(rail,parts) in enumerate(zip(NAMES,STORAGE,strict=True),1):
        for p in parts:
            edge(p+'.2 return',p+'.2','RETURN')
            edge('Routcap' if i==3 else p+'.1 takeoff',p+'.1',rail)
        if i in (3,4):
            on_board=f'JP023.{i-2}'
            edge('P-screen.'+str(i-1),rail,on_board)
        else:
            on_board=rail
        for lane,ref in [('A','JP024'),('B','JP025')]:
            tap=on_board
            if split:
                if i not in (3,4):
                    tap=parts[0 if lane=='A' else -1]+'.1'
                elif lane=='B':
                    tap=parts[0]+'.1'
            tag='external B.'+str(i) if split and i in (3,4) and lane=='B' else ref+'.'+str(i)
            edge(tag,tap,lane+str(i))
    for lane in ('A','B'):
        edge(lane+' reference',lane+'0','RETURN')
    return edges


def reachable(edges,node,cut):
    graph=defaultdict(set)
    for name,(a,b) in edges.items():
        if name in cut:continue
        graph[a].add(b)
        graph[b].add(a)
    seen={node}
    q=deque([node])
    while q:
        s=q.popleft()
        for v in graph[s]-seen:
            seen.add(v)
            q.append(v)
    return seen


def lost(edges,cuts):
    # At least one intact measurement must span BOTH ends of each storage part.
    missing=[]
    for channel,group in enumerate(STORAGE,1):
        for p in group:
            hi=reachable(edges,p+'.1',cuts)
            lo=reachable(edges,p+'.2',cuts)
            if not any(lane+str(channel) in hi and lane+'0' in lo for lane in ('A','B')):
                missing.append(p)
    return missing


def run(split):
    graph=topology(split)
    assert not lost(graph,[])
    result=[]
    for cut in [*[ [k] for k in graph ],['P-screen.2','P-screen.3'],
                [n for n in graph if n.startswith('JP024.')],[n for n in graph if n.startswith('JP025.')],
                [n for n in graph if n.startswith('external B.')]]:
        if not cut:continue
        miss=lost(graph,cut)
        returns=[p for p in CAPS if p+'.2 return' in cut]
        result.append(dict(open=cut,not_observed=miss,requires_return_veto=returns))
    singles=[q for q in result if len(q['open'])==1]
    positive=[q for q in singles if q['not_observed'] and not q['requires_return_veto']]
    negative=[q for q in singles if q['requires_return_veto']]
    assert len(negative)==8 and all(q['not_observed']==q['requires_return_veto'] for q in negative)
    assert len(positive)==(0 if split else 10)
    if split:
        assert all(not r['not_observed'] for r in result if not r['requires_return_veto'])
    return dict(edges=graph,tests=result,single_opens=len(singles),lost_high=len(positive),
                lost_return=len(negative),whole_plugs=sum(len(q['open'])>1 for q in result))


def main():
    pins=read_inputs()
    baseline=run(False)
    trial=run(True)
    # Two cuts in the same sense pair and failure upstream of both contacts must still be held.
    double={}
    for i,n in enumerate(NAMES,1):
        a='JP024.'+str(i)
        b=('external B.' if i in (3,4) else 'JP025.')+str(i)
        double[n]=lost(trial['edges'],[a,b])
        assert double[n]==list(STORAGE[i-1])
    obj=dict(scope='Connectivity only. Bus takeoffs are topology assumptions. External device pin numbers are logical. Never infer physical integrity or a discharge time.',
        deck_label='Revision B study. No native board or connector assignment changed.',
        hardware_verified=False,release=False,old=baseline,proposal=trial,pins=pins,double_high_loss=double,
        inputs={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),E/'wire-check.csv',E/'power-packages.json')})
    (E/'monitor-paths.json').write_text(json.dumps(obj,indent=2)+'\n')
    print([(x['single_opens'],x['lost_high'],x['lost_return'],x['whole_plugs']) for x in [baseline,trial]])


if __name__=='__main__':main()
