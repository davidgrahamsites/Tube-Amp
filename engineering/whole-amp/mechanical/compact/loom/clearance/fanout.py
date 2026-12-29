"""Join each actual T05 pad to a compact pair. Use the installed exit direction."""
import numpy as np
from numpy.linalg import norm
from curves import contain,bends
from apart import analyze
from routes import LOOM,read
from carrier import tails,TRANS,data

def fan(row,spec,a=5.6,b=7.5,straight=1.):
    v=row['c'][::-1,::-1] if spec['reverse'] else row['c']
    pad=np.array([c['xyz']for c in spec['contacts']])
    e=v[0,0]
    u=v[0,1]-e
    u/=norm(u)
    line=pad[0]-pad[1]
    side=line-u*(line@u)
    r=.75 if spec['port']=='J1'else .86
    delta=side/norm(side)*(r+.012)
    out=[]
    for j,m in enumerate(pad):
        p=m+[0.,straight,0.]
        end=e+(1-2*j)*delta
        first=np.linspace(m,p,4)
        arc=np.array([p,p+[0.,a,0.],end-b*u,end])
        c,lo,hi=contain(np.stack([first,arc]),.12)
        out.append(dict(key=spec['contacts'][j]['pad'],r=r,c=c,bound=bends(c,7.0),length=hi.sum()))
    return out


def front():
    parts=data(TRANS/'footprints.json')['parts']
    new=data(TRANS/'placement.json')
    for key,b in (parts|new).items():
        if key in {'J'+str(j) for j in range(1,8)} or b.get('board_side',b.get('face'))!='F':continue
        left,top,right,bottom=b['rect']
        height=18.
        if key in ('U17','U20'):
            assert b['footprint'].startswith('Package_SO:TSSOP-14')
            height=1.2+.8
        if key in ('C136','R123'):
            assert b['footprint'].startswith(('Capacitor_SMD:C_0805','T05_Study:R_0603'))
            height=3.
        yield key,np.array([338.-right,127.6,222.+top,338.-left,127.6+height,222.+bottom])


def shape(p,table):
    items={v['key']:v for v in table}
    pairs=tails(p,table,read(LOOM/'evidence/branches.json'))
    return [(name,spec,fan(items[name],spec)) for name,spec in pairs.items()]


def inspect(cfg,p,t,rows):
    from walls import objects,support
    import itertools
    paths=shape(p,rows)
    whole=list(itertools.chain.from_iterable(g[2] for g in paths))
    g=analyze(whole,5.)
    previous=[]
    report={}
    for j,(k,spec,runs) in enumerate(paths):
        pair=g[j*2,j*2+1]
        assert pair>.01
        old=fan(next(r for r in rows if r['key']==k),spec,7.,5.,2.)
        previous.extend([bool(r['bound']>=3.6*2*r['r'])for r in old])
        for z,(s,r) in enumerate(zip(spec['contacts'],runs,strict=True)):
            c=r['c']
            r0=r['r']
            assert r['bound']>=3.6*2*r0
            assert np.linalg.norm(c[0,0]-s['xyz'])<1.e-6
            nearest=min((support(c,b,0.)-r0,ref)for ref,b in front())
            other=min((support(c,b,rad)-r0-.50,ref)for ref,b,rad in objects(cfg,p,t)if ref!='T05')
            diff=min(g[min(2*j+z,m),max(2*j+z,m)]for m in range(14) if m//2!=j)-1.
            report[r['key']]=dict(s,wire=k,bend_mm=r['bound'],target_mm=7.2*r0,
                    length_mm=r['length'],nearest=nearest,other=other,same_pair=pair,other_pair=diff)
    return report,previous


def external(p,rows,thick=None):
    paths=shape(p,rows)
    runs=[dict(r,r=r['r']+.5)for _,_,pair in paths for r in pair]
    keys=[k for k,_,pair in paths for _ in pair]
    extra=None
    if thick is not None:
        extra=np.r_[np.zeros(sum(len(u['c'])for u in runs)),thick]
    g=analyze(runs+rows,5.5,thick=extra)
    candidates=[]
    alert=[]
    for z,k in enumerate(keys):
        orig=next(a for a in rows if a['key']==k)
        for j,r in enumerate(rows):
            if r['key']==k:continue
            gap=float(g[z,14+j])
            if gap<5.:
                candidates.append((gap,runs[z]['key'],r['key']))
                if r['group']=='line' or r['key']=='AC' or (
                    orig['group']=='quiet' and r['group'] in ('ht','tube','hv')):
                    alert.append((gap,runs[z]['key'],r['key']))
    return sorted(candidates),sorted(alert)
