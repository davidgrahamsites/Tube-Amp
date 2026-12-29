"""Export power-conserving LoopViz sheet and plated-hole tiles for the steady heat solver."""
from collections import defaultdict
from dataclasses import replace
from itertools import combinations
import json
import math
import sys
import numpy as np
from adapter import actual,finish,ROOT,E,AMP,version,read,dump,sha,pcb,settings,solve_two_terminal
from dissipation import loss,BARREL
from tie import strip,join

TILE=.5
CONTROL={
    'main':{'GND':('JM903.2','C901.2')},
    'power':{'GND':('J1107.1','C29.2'),'COIL_REV':('J1101.3','Q2.3')},
    'reverb':{'GND':('JR6.2','NT630.2'),'PICKUP_REF':('JR3.2','NT630.3')},
}


def runs(tag,geo,branches,gstep):
    points=defaultdict(dict)
    for ref,part in geo['parts'].items():
        for number,net,x,y,*_ in part['pads']:
            if net:points[net][ref+'.'+number]=(x,y)
    assert len(points)=={'main':88,'power':115,'reverb':57}[tag]
    bridge=set()
    if tag=='power':
        earlier=read(E/'bridge.json')
        assert earlier['pcb_sha256']==geo['pcb_hash']
        for state,case in earlier['results']['thin'].items():
            seq=case['sequence'].split()
            for a,b in zip(seq[0::2],seq[1::2],strict=True):
                n,=[n for n,q in points.items() if a.split('+')[0] in q]
                assert all(k in points[n] for k in (a+'+'+b).split('+'))
                bridge.add(n)
                yield state+'/'+n,a,b,n,AMP,.05,case['fine']['leg_mohm'][n],state
    for n,q in sorted(points.items(),key=lambda x:(x[0]=='GND',x[0])):
        if n in bridge:continue
        if n in branches:
            v=branches[n]
            worst=max(v['paths'],key=lambda x:x['reduced']['mohm'])
            yield n,worst['source'],worst['sink'],n,v['amp'],v['cell_mm'],v['worst_mohm'],'allocated'
            continue
        if n in CONTROL[tag]:
            a,b=CONTROL[tag][n]
            reason='selected'
        else:
            # A reproducible pair for sensitivity only. Distance does not imply actual drive or maximum resistance.
            a,b=max(combinations(sorted(q),2),key=lambda p:math.dist(q[p[0]],q[p[1]]))
            reason='separation'
        assert a in q and b in q
        yield n,a,b,n,.01,(gstep if n=='GND' else .075),None,reason


def tiles(nw,watts):
    # A tile contains the whole power of every link midpoint in that tile.
    g=nw.grid
    out=[]
    for idx,lay in enumerate(nw.layers):
        bins=[]
        for links,dx,dy in [(lay.link_x,1,.5),(lay.link_y,.5,1)]:
            y,x=np.where(links>=0)
            q=watts[links[y,x]]
            i=np.floor((g.x0+(x+dx)*g.h)/TILE).astype(int)
            j=np.floor((g.y0+(y+dy)*g.h)/TILE).astype(int)
            assert i.min(initial=0)>=0 and j.min(initial=0)>=0 and i.max(initial=0)<1024
            bins.append(np.bincount(i+1024*j,weights=q))
        if not max(map(len,bins)):continue
        full=np.zeros(max(map(len,bins)))
        for v in bins:full[:len(v)]+=v
        out.extend([idx,int(n%1024),int(n//1024),float(full[n])] for n in np.flatnonzero(full>1.e-19))
    barrel=[]
    for via in nw.vias:
        value=float(np.sum(watts[via.barrel_links]))
        if value<1.e-19:continue
        ids={idx:j for j,(_,idx) in enumerate(via.layer_nodes)}
        for k in via.barrel_links:
            if watts[k]>1.e-19:
                a,b=sorted([ids[nw.a[k]],ids[nw.b[k]]])
                assert b==a+1 and a>=0 and len(via.layer_nodes)==len(nw.layers)
                barrel.append([int(a),via.x,via.y,float(watts[k])])
    assert abs(sum(v[-1] for v in barrel)-watts[nw.kind==BARREL].sum())<1.e-12
    assert abs(sum(v[-1] for v in out+barrel)-sum(watts))<max(1.e-12,1e-7*sum(watts))
    return out,barrel


def analyze(tag,board,job):
    key,a,b,net,amp,h,basis,reason=job
    if tag=='reverb' and net=='GND':board=join(board,strip(board))
    for ref in a.split('+')+b.split('+'):
        pads=board.find_pads(*ref.split('.'))
        assert pads and all(p.net==net for p in pads)
    options=replace(settings(amp,h,15),direct_max_unknowns=185000)
    ohm,nw,s=solve_two_terminal(board,a.split('+'),b.split('+'),options)
    assert ohm>0 and s.stats.residual<1.e-6,(key,ohm,s.stats)
    p=loss(nw,s)
    assert abs(p.sum()-ohm*amp**2)<max(1.e-12,1e-5*ohm*amp**2)
    foils,holes=tiles(nw,p)
    err=None if basis is None else 100*(1000*ohm/basis-1)
    if err is not None:
        assert abs(err)<(.5 if reason.startswith('bridge') else .005),(key,basis,1000*ohm,err)
    return dict(net=net,source=a,sink=b,method=reason,allocated=basis is not None,calculation_A=amp,
          grid_mm=h,mohm=1000*ohm,watts=float(p.sum()),hole_W=float(p[nw.kind==BARREL].sum()),
          residual=s.stats.residual,prior_mohm=basis,delta_percent=err,warnings=nw.warnings,
          tile_W=foils,hole_W_by_layer=holes)


def study(folder,tag,gstep=None):
    rev=version()
    gstep=gstep or (.1 if tag=='reverb' else .2)
    g=read(E/(tag+'-geometry.json'))
    ledger=read(E/(tag+'-branches.json'))
    assert g['pcb_hash']==sha(pcb(tag))==ledger['pcb_hash']
    board=finish(actual(tag))
    work=folder/('thermal-'+tag)
    work.mkdir(exist_ok=True)
    state=dict(pcb_hash=sha(pcb(tag)),revision=rev,tag=tag,copper='reduced',tile_mm=TILE,release=False,
        reader_hash=sha(ROOT/'foil.py'),adapter_hash=sha(ROOT/'adapter.py'),hardware_verified=False)
    results={}
    for j in runs(tag,g,ledger['groups'],gstep):
        k=j[0]
        path=work/(k.replace('/','-')+'.json')
        spec=dict(**state,case=list(j))
        old=read(path) if path.exists() else {}
        if old.get('case')==spec:
            results[k]=old['result']
        else:
            print('foil.py',tag,k,j[1],j[2],j[5],flush=True)
            rec=results[k]=analyze(tag,board,j)
            dump(path,dict(case=spec,result=rec))
        v=results[k]
        print(k,round(v['mohm'],5),len(v['tile_W']),v['warnings'],flush=True)
    state.update(groups=results,nets=len({s['net'] for s in results.values()}))
    assert sha(pcb(tag))==state['pcb_hash']
    print('saved',tag,state['nets'],len(results),flush=True)
    (E/(tag+'-foil.json')).write_text(json.dumps(state,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    from pathlib import Path
    study(Path(sys.argv[1]),sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else None)
