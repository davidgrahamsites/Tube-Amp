"""Compare a warm enclosure with fixed air. Use only the residual board view of the enclosure."""
from pathlib import Path
import gc
import sys
import numpy as np
from coupled import solve,DESIGNS
from runs import Problem,inputs,TRIALS,sources,hashes,sha_bytes,E
from mesh import dump
from scenarios import full


def vectors(problem):
    m=problem.m
    env=m.net
    conv=m.options.convection
    rad=m.options.exchange
    conductances={}
    for tag,b in env.boards.items():
        for label,z in [('front',0),('rear',-1)]:
            name=tag+'.'+label
            nodes,g=env.side[name]
            keep=b.index[z]>=0
            assert np.array_equal(nodes,b.index[z][keep])
            area=b.spec['fill'][keep]*b.h**2*1.e-6
            wall=g-area*conv
            # The sink response has its own boundary. Do not count it again.
            assert min(wall)>-1.e-12 and max(wall-rad*area)<1.e-12
            conductances[name]=(nodes,np.maximum(wall,0.))
    return conductances


def report(p,s,v,t,new,boundaries):
    wall_W={}
    convection_W={}
    for key,(i,g) in boundaries.items():
        raw=p.m.net.side[key][1]
        wall_W[key]=float(g@(t[i]-new.get(key,0.)))
        convection_W[key]=float((raw-g)@t[i])
    heat=v['watts']
    sink=sum(heat['external'][k] for k in ('SK624','SK426'))
    total=sum(convection_W.values())+sum(wall_W.values())+sink+heat['direct_air_other']+heat['axial_air']
    residue=float(total-heat['net_in'])
    assert abs(residue)<1.e-6
    return dict(wall_delta_K=new,base_air_C=p.air,wall_W=wall_W,convection_W=convection_W,sinks_W=sink,
        combined_W=heat['net_in'],extra_rhs_W=heat['other_input'],local_copper_W=heat['copper_local'],
        check_W=residue,board=v['board'],junction_C=v['balance']['junction_C'],sinks_C=v['balance']['sinks_C'],
        bodies_C={k:r['body_C'] for k,r in v['devices'].items()},lands=v['land_C'])


def run(folder,h,idx,dev=False):
    s,f,src=inputs(folder,idx)
    assert f is None
    files=sources()+src+[Path(__file__).with_name(n+'.py') for n in ('coupled','axial','walls')]
    keep={} if dev else hashes(files)
    p=Problem(folder,h,TRIALS['target'],testing=dev)
    side=vectors(p)
    names=list(side)
    results={}
    base=None
    for name,changes in [('base',{}),('upper',{'main.front':10.}),('walls',{k:10. for k in names})]:
        extra=np.zeros(p.n)
        for k,rise in changes.items():
            i,g=side[k]
            extra[i]+=g*rise
        assert max(extra-10.*p.m.net.env)<1.e-10
        v,t=solve(p,s,DESIGNS['leads'],extra)
        if base is None:base=t.copy()
        z=report(p,s,v,t,changes,side)
        z.update(min_rise_K=float(min(t-base)),max_rise_K=float(max(t-base)))
        assert z['min_rise_K']>-.0001
        if name=='upper':local=t.copy()
        if name=='walls':assert min(t-local)>-.0001
        print('walls.py',h,idx,name,z['max_rise_K'],z['bodies_C']['R22'],z['lands']['U630'],z['check_W'],flush=True)
        results[name]=z
    gain={k:float(sum(g)) for k,(i,g) in side.items()}
    if not dev:
        assert keep==hashes(files)
        dump(E/f'wall-{h:g}-{idx}.json',dict(hashes=keep,scope='Fixed air. Apply a 10 K radiative boundary shift only.',
            conductance_W_K=gain,bridge_input=sha_bytes(s.bridge),mm=h,input=full(s),cases=results,
            hardware_verified=False,release=False))


if __name__=='__main__':
    for arg in (v for v in sys.argv[2:] if v!='--dev'):
        h,i=arg.split(':')
        run(Path(sys.argv[1]),float(h),i,'--dev' in sys.argv)
        gc.collect()
