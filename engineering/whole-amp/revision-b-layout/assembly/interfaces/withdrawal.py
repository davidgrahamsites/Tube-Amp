"""Resolve conservative travel flags with actual solids. Retain the rejected loose pull."""
import sys,json
from mating import Part,V,get,E,gap,shifted,prepare,bounds,digest
from envelopes import bbox
def path_check(shape,target,axis,length):
    # For pure translation the distance can decrease by at most the travel.
    # Bound each interval by midpoint distance minus half its length. Stop at contact.
    stack=[(0.,length)]
    tests=[];status='clear';lower=float('inf')
    while stack:
        lo,hi=stack.pop()
        a=(lo+hi)*.5
        d,v=gap(shifted(shape,axis,a),target)
        bound=d-(hi-lo)*.5-.0001
        tests.append([round(a,6),d,v,round(bound,6)])
        if v>.0001:status='overlap';break
        if bound>0:lower=min(lower,bound);continue
        if hi-lo<=.002:status='unresolved';break
        stack.extend([(a,hi),(lo,a)])
    end=gap(shifted(shape,axis,length),target)
    if end[1]>.0001:status='overlap'
    return dict(status=status,minimum_lower_mm=round(lower,6) if status=='clear'else None,end=end,probes=tests)
def solve():
    travel=get('travel');poses=get('poses')['rows'];mates=get('mating')['rows']
    mounted,loose,boxes=prepare()
    fixtures=get('plug_space')['fixtures']
    def shown(k):
        p=poses[k]
        return shifted(loose(p),p['axes'][2],mates[k]['first'])
    rows={};options={};counts={}
    for ref,flags in travel['flags'].items():
        q=poses[ref];shape=shown(ref)
        assert bbox(bounds(shape))==travel['rows'][ref]['start']
        for kind,items in flags.items():
            for other,box_distance in items:
                if kind=='parts':obj=mounted(q['board'],other)
                elif kind=='plugs':obj=shown(other)
                else:
                    # Keep the entire guide box even across the holes and the two moving halves.
                    a,b,c,d,e,f=fixtures[kind][other]['body']
                    obj=Part.makeBox(d-a,e-b,f-c,V(a,-e,c))
                code=ref+'/'+kind+'/'+other
                result=path_check(shape,obj,q['axes'][2],travel['rows'][ref]['pull_mm'])
                rows[code]=result
                counts[result['status']]=counts.get(result['status'],0)+1
                print(code,result['status'],result['minimum_lower_mm'],result['end'],flush=True)
                if ref=='J1109':
                    options[kind]={}
                    for length in (6,8,8.9,9,14.9,15,23):
                        options[kind][str(length)]=gap(shifted(shape,q['axes'][2],length),obj)
    return dict(rows=rows,counts=counts,J1109=options,
      unit='mm, mm3',method='Compute the distance at the midpoint of each travel interval. Subtract half the interval length and 0.0001 mm for numerical error. Subdivide until positive. Treat intervals of 0.002 mm or less without a positive lower bound as unresolved. Check full fixture boxes. The moving housing can translate only.',
      inputs={k:digest(E/(k+'.json')) for k in ('poses','mating','travel','plug_space')},
      limits='No latch, harness, tool or enclosure verification. J1109 is a loose projection. Omit mating header in its own pull.',approved=False,physical=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    r=solve();print(r['counts'],r['J1109'])
    s=json.dumps(r,indent=1,sort_keys=True)+'\n'
    p=E/'withdrawal.json'
    if '--save'in sys.argv:p.write_text(s)
    assert p.read_text()==s
