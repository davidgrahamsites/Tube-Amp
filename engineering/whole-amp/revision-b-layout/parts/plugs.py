"""Reconcile the board plugs with the frozen wire study. Do not change external wiring."""
from collections import defaultdict
from itertools import combinations


def terminate(ref,part,entry,wire):
    key=entry['key'] if entry else ref
    old=wire['interfaces'].get(key)
    if ref=='J1112':
        assert key=='R234' and not old and entry['type']=='VH2'
        names=entry['nets']
        far=['R234 lead 1','R234 lead 2']
        role=entry['role']
        family=entry['type']
    else:
        assert old
        names=old['contacts']
        far=old['far_ends']
        role=old['role']
        family=entry['type'] if entry else old['type']
        if family!=old['type']:
            assert key=='RV8' and old['type']=='MF4' and family=='G4'
    n,head,mate,terminal,*_=wire['families'][family]
    assert n==len(names)==len(far)==len(part['pins'])
    positions=[]
    for i,(net,end) in enumerate(zip(names,far),1):
        actual=part['pins'][str(i)]
        assert (actual or '-')==net,(key,i,actual,net)
        positions.append(dict(number=i,net=actual,far=end if actual else 'Leave empty.'))
    qty=sum(1 for p in positions if p['net']) if terminal!='Screw' else 0
    return dict(ref=ref,key=key,family=family,header=head.split()[0],mate=mate.split()[0],
           terminal=terminal if qty else '',contacts=qty,positions=positions,role=role)


def crossover(heads,wire):
    assert len(heads)==57 and {v['key'] for v in heads}==set(wire['interfaces'])|{'R234'}
    by=defaultdict(list)
    for h in heads:by[h['family']].append(h['ref'])
    risk={k:sorted(v) for k,v in by.items() if len(v)>1}
    # Deliberately count candidate family pairs, never infer mechanical keying or harm.
    pairs=[list(p) for v in risk.values() for p in combinations(v,2)]
    for h in heads:h['same_family_peers']=sorted(set(by[h['family']])-{h['ref']})
    return dict(same_family=risk,pair_count=len(pairs),pairs=pairs,plugs=heads)
