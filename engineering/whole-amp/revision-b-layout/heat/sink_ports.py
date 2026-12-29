"""Reduce the B1 thermal conductance to the two sinks and four regulator junctions."""
from dataclasses import asdict,replace
import gc
import sys
from pathlib import Path
import numpy as np
from assembly import Model,TABS,SINK,resistance
from runs import TRIALS,sources,E,read,hashes
from positions import dump

NAMES=SINK+TABS
LINKS=[0,1,1,1]
COEFFS={'target':(1.,2.,.50),'earlier':(1.65,2.9,.50),'restricted':(2.,3.5,.50),'mutual':(1.,2.,.80)}


def block(opts):
    ref=read(E/'regulator-heat.json')
    mounts=read(E/'fit.json')['settings']['sink_assignment']
    assert [next(i for i,k in enumerate(SINK) if t in mounts[k]) for t in TABS]==LINKS
    g=np.zeros((6,6))
    g[:2,:2]=np.linalg.inv(resistance(opts))
    for i,(name,j) in enumerate(zip(TABS,LINKS,strict=True),2):
        contact=ref['contact_K_W'][name]+opts.contact
        y=1/(ref['junction_to_case_K_W'][name]+contact)
        x=np.zeros(6)
        x[i],x[j]=1.,-1.
        g+=np.outer(x,x)*y
    return g


def response(folder,setting):
    model=Model(folder,1.,setting)
    ports=list(model.sinks.values())+list(model.chips.values())
    h=np.empty((6,6))
    err=[]
    for i,p in enumerate(ports):
        x=np.zeros(model.net.size)
        x[p]=1.
        r,a=model.solve(x)
        h[:,i]=r[ports]
        err.append(a['error_W'])
    assert max(abs(h-h.T).ravel())<1.e-6 and min(np.linalg.eigvalsh(h))>0
    # Unit junction inputs have already been tested as part of the pad response matrix.
    cross=[]
    if setting==TRIALS['target']:
        tab=read(E/'thermal-responses.json')
        for n,name in enumerate(TABS,2):
            t=tab['rows'][tab['order'].index(['power',name])]
            v=np.array([t['sink_K_W'][k] for k in SINK]+[t['chip_K_W'][k] for k in TABS])
            cross.append(float(max(abs(v-h[:,n]))))
        assert max(cross)<1.e-5
    eps=float(abs(h-h.T).max())
    radiating=model.rad.diag[ports[:2]]
    return dict(settings=asdict(setting),H=h.tolist(),exchange_W_K=radiating.tolist(),
           worst_energy_error_W=max(map(abs,err)),symmetry_error_K_W=eps,baseline_cross_K_W=cross)


def apply(data,x,coeff,delta):
    """Reattach the new sink and joint conductances. Keep radiation, PCB lead paths and sources fixed."""
    opt=type(TRIALS['target'])(**data['settings'])
    updated=replace(opt,coefficients=coeff,contact=delta)
    assert min(np.linalg.inv(resistance(updated)).sum(axis=1)-data['exchange_W_K'])>0
    dg=block(updated)-block(opt)
    h=np.array(data['H'])
    mat=np.eye(6)+h@dg
    assert np.linalg.cond(mat)<100
    v=np.asarray(x)-opt.air
    q=np.linalg.solve(mat,v.T).T
    assert np.max(np.abs(v-q-q@dg.T@h.T))<1.e-8
    return q+opt.air


def values(a):
    return np.asarray([a['sinks_C'][k] for k in SINK]+[a['junction_C'][k] for k in TABS])


def extract(folder):
    path=Path(__file__)
    src=sources()+[path,E/'thermal-responses.json']
    checks={'target':('target',0.),'poor_joint':('target',.5)}
    paths={k:E/f'thermal-{k}-1-102.json' for k in ('target','poor_joint','half_air','no_leads','shielded','grille')}
    src.extend(paths.values())
    before=hashes(src)
    models={}
    for setting,fn in paths.items():
        if setting=='poor_joint':continue
        y=read(fn)
        assert y['input']['index']==102
        data=response(folder,TRIALS[setting])
        x=values(y['balance'])
        direct={}
        for name,(label,extra) in (checks.items() if setting=='target' else []):
            reference=read(paths[name])
            approx=apply(data,x,COEFFS[label],extra)
            err=max(abs(approx-values(reference['balance'])))
            assert err<1.e-5
            direct[name]=float(err)
        row={}
        for title,coeff in COEFFS.items():
            v=apply(data,x,coeff,0.)
            row[title]=dict(zip(NAMES,v.tolist()))
        print('sink_ports.py',setting,data['symmetry_error_K_W'],direct,[round(max(v[k] for k in TABS),3) for v in row.values()],flush=True)
        models[setting]=dict(**data,nodes_C=x.tolist(),case_102=row,direct_error_K=direct)
        gc.collect()
    assert hashes(src)==before
    d=dict(inputs=before,terminals=NAMES,models=models,transfer=COEFFS,hardware_verified=False,release=False,
        scope='Vary sink self, mutual and extra contact terms only. Keep foil, source and view factors fixed. The shielded model also changes the fraction of heat reaching the PCB.')
    dump(E/'sink-ports.json',d)


if __name__=='__main__':extract(Path(sys.argv[1]))
