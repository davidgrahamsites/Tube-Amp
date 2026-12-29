"""Check a straight pull against adjacent board parts and other plugs. Do not infer latch operation."""
from envelopes import E, get, bbox, measure, six
import hashlib,json,sys
def swept(box,normal,travel):
    # Continuous axis-aligned translation. Use KiCad X, Y and height in that order.
    assert sorted(map(abs,normal))==[0,0,1] and travel>0
    dx,dz,dy=normal
    d=[q*travel for q in (dx,dy,dz)]
    return [round(x+min(0,t),5)for x,t in zip(box,d)]+[round(x+max(0,t),5)for x,t in zip(box[3:],d)]
def compare(box,items):
    tests=sorted((measure(box,v),k)for k,v in items.items())
    return dict(count=len(tests),nearest=tests[0]if tests else None,
                flags=[(k,dist)for dist,k in tests if dist<=0])
def solve():
    poses=get('poses')['rows'];mates=get('mating')['rows'];sites=get('plug_space')['sites']
    before=get('clearance')['sets']
    boards={k:{r:bbox(v['bounds'])for r,v in a['bodies'].items()}for k,a in before.items()}
    boards['panel']={r:bbox(v)for r,v in get('panel_fit')['bounds'].items()}
    boards['power'].update({k:bbox(v['bounds']) for k,v in get('power_case')['boxes'].items()})
    key=get('plug_space')['fixtures'];h=get('harness')['sites']['stages']
    rows={};flags={};counts=dict(parts=0,plugs=0,panel=0,goal=0)
    for ref,u in poses.items():
        br=u['board'];m=mates[ref]
        box=bbox(m['display_box'])
        travel=round(u['pull']-m['first'],5)
        moving=swept(box,u['axes'][2],travel)
        objects=dict(parts={r:b for r,b in boards[br].items() if r!=ref},
                     plugs={r:bbox(f['display_box']) for r,f in mates.items() if r!=ref and poses[r]['board']==br})
        for design,group in key.items():
            if ref in h[design]:
                objects[design]={r:q['body']for r,q in group.items() if sites[r]['board']==br}
        tests={kind:compare(moving,items)for kind,items in objects.items()}
        for kind,v in tests.items():
            counts[kind]+=v['count']
            if v['flags']:flags.setdefault(ref,{})[kind]=v['flags']
        rows[ref]=dict(start=box,sweep=moving,pull_mm=travel,tests=tests)
    assert counts['parts']==9316 and counts['plugs']==1280
    assert set(poses)==set(mates)==set(sites)
    return dict(rows=rows,flags=flags,counts=counts,unit='mm',
                scope='Swept boxes for the displayed plug moving to the lifted view. Keep all other displayed plugs stationary. Test sample key blocks separately. Ignore the mating header, internal release, wire exit, fingers, tools, enclosure and other boards. A flag calls for solid inspection.',
                inputs={k:hashlib.sha256((E/(k+'.json')).read_bytes()).hexdigest()for k in ('poses','mating','plug_space','clearance','panel_fit','power_case','harness')},approved=False,physical=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    r=solve()
    print('Pull screens',r['counts'],len(r['flags']),r['flags'])
    s=json.dumps(r,sort_keys=True,indent=1)+'\n'
    p=E/'travel.json'
    if '--save'in sys.argv:p.write_text(s)
    assert p.read_text()==s
