"""Compare reused KiCad solids to actual pad locations. This cannot identify a pin's function."""
from inspect_fit import *
from functools import lru_cache

def sample(shape,z):
    wires=shape.slice(Z,z)
    return [[(p.x,p.y) for p in w.discretize(Deflection=.0005)] for w in wires]

def gauges(p,shape,shift,thickness):
    # Round plated drills only. Slots without a pin number are insulation cuts.
    holes=[q for q in p['pads'] if q['pin'] and q['drill'][0]]
    faces=[q for q in p['pads'] if q['pin'] and not q['drill'][0]]
    checks=[]
    if holes:
        sections=[sample(shape,z) for z in (-.02,-thickness+.04)]
        for q in holes:
            x,y=[a-b for a,b in zip(q['local'],shift)]
            assert q['drill'][0]==q['drill'][1]
            ds=[]
            for wires in sections:
                nearest=min((max(math.hypot(x-a,y-b)for a,b in wire)for wire in wires),default=None)
                if nearest is None:break
                ds.append(round(q['drill'][0]-2*nearest,5))
            checks.append([q['pin'],'diameter_gap_mm',min(ds) if len(ds)==len(sections) else None])
    for q in faces:
        vol=shape.common(padpart(p,q,shift)).Volume
        checks.append([q['pin'],'pad_contact_mm3',round(vol,8)])
    return checks

def verify():
    data,rows,_=registry()
    lib=json.loads((OUT/'clearance.json').read_text())['library']
    shapes={}
    cache={}
    out={}
    for row in rows:
        if row['kind']!='library':continue
        name,ref=row['board'],row['ref']
        p=data[name]['parts'][ref]
        path=model(row)
        if path not in shapes:
            assert digest(path)==lib[row['file']]['sha256']
            shapes[path]=Part.read(str(path))
        sh=shapes[path]
        signature=(path,tuple(row['shift']),data[name]['thickness'],tuple((q['pin'],*q['local'],*q['size'],*q['drill'],round(angles(p,q)%180,5))for q in p['pads']if q['pin']))
        if signature not in cache:
            checks=gauges(p,sh,row['shift'],data[name]['thickness'])
            assert len(checks)==sum(1 for q in p['pads']if q['pin'])>0
            cache[signature]=checks
        out[name+'/'+ref]=cache[signature]
    bad=[(k,n,m,s)for k,group in out.items()for n,m,s in group if s is None or s<=0]
    print('library',len(shapes),'registrations',len(cache),'positions',len(out),'probes',sum(map(len,out.values())),'suspects',len(bad),bad[:13])
    for key in ('diameter_gap_mm','pad_contact_mm3'):
        ds=sorted((s,k,n)for k,group in out.items()for n,m,s in group if m==key and s is not None)
        print(key,len(ds),ds[:3])
    raw=dict(library=len(shapes),positions=len(out),tested=sum(map(len,out.values())),suspects=bad,contacts=out,
             kinds={'diameter_gap_mm':'Minimum of two board face drill diameters minus circumscribed section diameter.',
                    'pad_contact_mm3':'Common solid volume in the centered 90 percent of a pad rectangle in the first 0.05 mm.'},
             limits='Nominal mechanical alignment only. Reused solids have no electrical pin names. No tolerance, profile or part-number approval.')
    path=OUT/'library.json'
    payload=json.dumps(raw,sort_keys=True,separators=(',',':'))+'\n'
    if sys.argv[1:]==['--save']:path.write_text(payload)
    assert path.read_text()==payload
if __name__=='__main__':
    assert __debug__
    verify()
