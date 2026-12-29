"""Register one loose housing with each header. Keep contact axes separate from wire assignments."""
from envelopes import E,get,items
from itertools import product
from collections import Counter
from math import dist
import hashlib,json,sys
def cross(a,b):
    return [a[i-2]*b[i-1]-a[i-1]*b[i-2] for i in range(3)]
def placement(k,row,p,s):
    # World coordinates in mm. Right, above the board, toward increasing KiCad Y.
    a,b,low,d,e,top=row['registered']
    h=s['size'][2]
    pins=[r[2:] for r in p['nets']if r[0].isdigit()]
    dx,dy=[round((y-x)/s['pitch'])for x,y in zip(*pins[:2])]
    ident=row['part']
    if ident=='PH3':
        u=[0,0,1];normal=[1,0,0];origin=[a,(top+low)/2,(b+e)/2]
    elif ident=='PC2':
        u=[0,0,-1];normal=[-1,0,0];origin=[d,(top+low)/2,(b+e)/2]
    else:
        sign=-1 if ident.startswith(('GM','MS'))else 1
        u=[sign*dx,0,sign*dy];normal=[0,1,0]
        origin=[(a+d)/2,top-h,(b+e)/2]
    v=cross(normal,u)
    assert cross(u,v)==normal and sum(t*t for t in u)==1
    axes=[u,v,normal]
    def place(pt):
        return [round(base+sum(r*t for r,t in zip(coef,pt)),5)for base,coef in zip(origin,zip(*axes))]
    # The screw-plug cavities are numbered from the opposite end in the trial view.
    # Check a one-to-one geometric match only. Use the harness record for pin numbers.
    points=[place(pt)for pt in s['datums']]
    assert len(points)==s['circuits']
    if ident in ('PH3','PC2'):
        probes=sorted(c[2]for c in points)
        target=sorted({r[1]for r in pins})
        assert len(probes)==len(target)
        residual=max(abs(i-j)for i,j in zip(probes,target))
        check='Row pitch only'
    else:
        actual=sorted((x,y)for x,z,y in points)
        assert len(pins)==len(actual)
        residual=max(dist(i,j)for i,j in zip(sorted(pins),actual))
        check='Hole centers'
    assert residual<.001,(k,points,pins,residual)
    corners=[place(pt)for pt in product(*zip(s['bounds'],s['bounds'][3:]))]
    bounds=[f(q) for f in (min,max)for q in zip(*corners)]
    # The screw nose nests in the header. JR6 and J1109 remain unseated.
    for n in (0,1,2):
        lo=([a,low,b][n] if n!=1 or not ident.startswith(('GM','MS')) else low-8.41)
        assert lo-.001<=bounds[n] and bounds[n+3]<=[d,top,e][n]+.001,(k,lo,bounds,row['registered'])
    return dict(part=ident,board=row['board'],caption=row['row'],name=s['name'],limit=row['registered_limit'],
                origin=[round(r,5)for r in origin],axes=axes,bounds=bounds,near=row['new_near'][0],centered=row['nearby'][0],probe=check,
                centers=len(points),residual=round(residual,6),pull=max(9,min(23,h*.85)))
def verify():
    src=get('chassis')['parts'];sites=get('plug_space')['sites']
    data={};boards={k:items(k)for k in ['main','direct','power','panel','reverb']}
    for k,v in sites.items():
        p=boards[v['board']][k]
        t=placement(k,v,p,src[v['part']])
        if v['board']=='main'and k in boards['direct']:
            assert p['nets']==boards['direct'][k]['nets']
        data[k]=t
    totals=Counter()
    for a in data.values():totals[a['probe']]+=a['centers']
    assert len(data)==58
    print('Housing registrations',len(data),'contact positions',totals)
    return dict(rows=data,counts=totals,
        inputs={k:hashlib.sha256((E/k).read_bytes()).hexdigest()for k in
                ['plug_space.json','chassis.json',*(n+'.js' for n in boards)]},
        limitations='Trial axis alignment. Check actual engagement, pin numbering, wall interference, latch orientation, wire exit and pull travel. No electrical test.',physical=False,fabrication=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    data=verify();s=json.dumps(data,sort_keys=True,indent=1,ensure_ascii=False)+'\n'
    file=E/'poses.json'
    if '--save'in sys.argv:file.write_text(s)
    assert file.read_text()==s
