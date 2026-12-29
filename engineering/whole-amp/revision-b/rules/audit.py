"""Review schematic insulation and individual package dimensions, without board edits."""
from collections import Counter, defaultdict
from itertools import combinations,combinations_with_replacement
import csv
import json

from geometry import E, HERE, legacy, observed, sha
from paths import CIRCUITS, groups
from spacing import LEVELS, geometry_gap, level, pair


def inventory(rows,board,rules):
    by_net=defaultdict(list)
    empty=[]
    for item in rows:
        for k,n in item['pins'].items():
            pin=f"{item['ref']}.{k}"
            if n:
                by_net[n].append(pin)
            else:
                empty.append(pin)
    roles=groups(board)
    assert roles.keys()==by_net.keys(),(board,set(roles)^set(by_net))
    records={}
    for name,role in sorted(roles.items()):
        group=level(role,name)
        orig=rules.get(name,{})
        assert LEVELS[group][2]>=orig.get('clearance',.25)
        assert LEVELS[group][3]>=orig.get('creepage',0)
        records[name]=dict(path=role,level=group,pins=sorted(by_net[name]),
            old_air_mm=orig.get('clearance',.25),old_surface_mm=orig.get('creepage'),
            inherited_width_mm=orig.get('track_width',.30))
    return records,sorted(empty)


def exclusions(records):
    matrix=Counter()
    levels=Counter()
    for a,b in combinations(sorted(records),2):
        x,y=sorted([records[a]['level'],records[b]['level']])
        rule=pair(x,y)
        matrix[f'{x}/{y}']+=1
        levels[(rule['air_mm'],rule['surface_mm'],rule['screen'])]+=1
    return dict(sorted(matrix.items())),[dict(air_mm=x,surface_mm=y,screen=k,count=v)
        for (x,y,k),v in sorted(levels.items())]


def compare(items,models,records):
    results=[]
    unassigned=[]
    for r in items:
        ref=r['ref']
        part=r['package']
        if not part:
            unassigned.append(ref)
            continue
        lands=models[part]
        assert set(r['pins'])=={i for i,_ in lands},(ref,part)
        for (i,l),(j,t) in combinations(lands,2):
            a,b=r['pins'][i],r['pins'][j]
            if i==j or (a==b and a):
                continue
            # Retain the neighboring named net's floor at an unused pin.
            na,nb=[records[n]['level'] if n else 'process' for n in (a,b)]
            rule=pair(na,nb)
            gap=geometry_gap(l,t)
            notes=[]
            if not a or not b:
                notes.append('unused')
            if ref=='NT630':
                assert {a,b}<={'GND','PICKUP_REF','DRIVE_REF'}
                notes.append('intentional tie')
            if rule['screen']=='outside':
                notes.append('voltage review')
            if gap<rule['air_mm']:
                notes.append('air')
            if gap<rule['surface_mm']:
                notes.append('surface')
            results.append(dict(ref=ref,pin_a=i,pin_b=j,a=a,b=b,gap_mm=gap,
                level_a=na,level_b=nb,air_mm=rule['air_mm'],surface_mm=rule['surface_mm'],
                disposition=', '.join(notes) or 'nominal lands only'))
    return results,sorted(unassigned)


def audit():
    all_pairs=[]
    methods={s.name:sha(s) for s in sorted(HERE.glob('*.py')) if s.stem in ('spacing','geometry','paths','audit')}
    info=dict(hardware_verified=False,pcb_authorized=False,release=False,sources=methods,
        scope='Schematic and individual library lands only. Same-plane direct gap. No slots, mask, production spread, circuit board or product safety approval.',
        levels=LEVELS,table={f'{x}/{y}':pair(x,y) for x,y in combinations_with_replacement(sorted(LEVELS),2)},boards={})
    for board in CIRCUITS:
        rows,models,refs=observed(board)
        rules,ref=legacy(board)
        info['sources'].update(refs|ref)
        records,open_pins=inventory(rows,board,rules)
        matrix,counts=exclusions(records)
        pairs,missing=compare(rows,models,records)
        air=[x for x in pairs if 'air' in x['disposition'] and 'tie' not in x['disposition']]
        surface=[x for x in pairs if 'surface' in x['disposition'] and 'tie' not in x['disposition']]
        data=dict(parts=len(rows),pin_count=sum(len(r['pins']) for r in rows),open_pins=open_pins,
             named=records,retired=sorted(set(rules)-set(records)-{'*'}),
             pair_matrix=matrix,counts=counts,package_pairs=len(pairs),missing=missing,
             air_pairs=len(air),surface_pairs=len(surface),air_parts=sorted({p['ref'] for p in air}),
             surface_parts=sorted({p['ref'] for p in surface}))
        info['boards'][board]=data
        all_pairs.extend(dict(board=board,**v) for v in pairs)
        print(board,len(records),len(open_pins),sum(matrix.values()),len(pairs),len(missing),
              len(air),len(surface),data['surface_parts'])
    return info,all_pairs


def write():
    info,rows=audit()
    f=E/'package-gaps.csv'
    with f.open('w',newline='') as dest:
        writer=csv.DictWriter(dest,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    info['gaps_sha256']=sha(f)
    (E/'insulation.json').write_text(json.dumps(info,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':write()
