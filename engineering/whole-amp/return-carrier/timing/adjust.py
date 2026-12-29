"""Use conductor charge in the three-node active filter and choose a physical capacitance offset."""
from pathlib import Path
import json
import numpy as np
from scipy.optimize import root
from field_source import PORTS,NODES,scope


def read(work,key):
    f=Path(work)/'t05-field'/(key+'.json')
    d=json.loads(f.read_bytes())
    assert d['case']==key and d['sources']==scope() and not d['physical_measurement']
    return d


def terms(doc):
    # Replace each diagonal with one plane shunt plus distinct pair branches.
    rows=doc['rows']
    branches={}
    for k in PORTS:
        p=rows[k]
        for n in NODES:
            if n==k or (n,k) in branches:
                continue
            v=p['mutual_pF'][n]
            if n in PORTS:
                reverse=rows[n]['mutual_pF'][k]
                assert abs(reverse-v)<1.e-7
                v=(v+reverse)*.5
            if n=='GND':
                v+=p['plane_pF']
            assert v>=-1.e-8
            branches[k,n]=max(v,0.)
    assert len(branches)==21
    for k in PORTS:
        assert abs(sum(v for pair,v in branches.items() if k in pair)-rows[k]['self_pF'])<2.e-7
    return branches


def blend(*models):
    assert models and all(v.keys()==models[0].keys() for v in models)
    return {k:sum(m[k] for m in models)/len(models) for k in models[0]}


def load(work,case):
    keys={'bare':['fine','shift','fine-3','fine-4'],'masked':['cover','cover-shift','cover-3','cover-4']}
    if case=='center':
        return blend(*(load(work,k) for k in keys))
    return blend(*(terms(read(work,k)) for k in keys.get(case,[case])))


def stamp(parts,branches,offset=(0.,0.)):
    top,bottom,r1,r2,ci,cf,cg,chip,co=parts
    cf+=offset[0]*1e-12
    cg+=offset[1]*1e-12
    assert min(top,bottom,r1,r2,ci,cf,cg,chip,co)>0
    voltages=['ACIN',*PORTS]
    G=np.zeros((4,4))
    C=np.zeros((4,4))
    def add(a,b,y,into):
        # Drive EQ_OUT from a unity follower. Do not refer output current into its input.
        for i,j in ((a,b),(b,a)):
            if i not in voltages:
                continue
            row=voltages.index(i)
            into[row,row]+=y
            if j in voltages or j=='EQ_OUT':
                into[row,voltages.index('LP_IN' if j=='EQ_OUT' else j)]-=y
    add('ACIN','DIV',1/top,G)
    add('DIV','EQMID',1/bottom,G)
    add('DIV','SUM_LP',1/r1,G)
    add('SUM_LP','LP_IN',1/r2,G)
    add('ACIN','SOURCE',ci,C)
    add('SUM_LP','EQ_OUT',cf,C)
    add('LP_IN','EQMID',cg,C)
    for (a,b),pf in branches.items():
        add(a,b,pf*1.e-12,C)
    return G,C


def response(hz,parts,branches,offset=(0.,0.)):
    G,C=stamp(parts,branches,offset)
    s=2j*np.pi*hz
    z=np.linalg.solve(G+s*C,np.array([s*parts[4],0,0,0]))
    return z[-1]*parts[7]/(parts[7]+1/(s*parts[8]))


def nominal(cg):
    return [43200.,5100.,5490.,10000.,2.2e-6,1200.e-12,cg*1.e-12,60000.,1.5e-6]


def fit(cg,branches):
    p=nominal(cg)
    ref=response(20000,p,{})
    def mismatch(w):
        delta=response(20000,p,branches,w)/ref-1.
        return [delta.real,delta.imag]
    opt=root(mismatch,[0.,-2.5])
    assert opt.success and np.linalg.norm(mismatch(opt.x))<1.e-11 and np.max(abs(opt.x))<30
    return [float(x) for x in opt.x]


def compare(parts,branches,offset=(0.,0.)):
    out={}
    for f in [20,1000,20000]:
        delta=response(f,parts,branches,offset)/response(f,parts,{})
        out[str(f)]=dict(gain_ppm=float((abs(delta)-1.)*1e6),phase_deg=float(np.angle(delta,deg=True)))
    return out
