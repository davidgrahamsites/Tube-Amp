"""Evaluate named B1 board cases. Keep steady heat and isolated fault responses in separate records."""
from pathlib import Path
import sys
import json
import gc
import numpy as np
from evaluate import Problem
from scenarios import HERE,case,hashes,read,files,fault,sha,E,control_loss
from assembly import Conditions
import flow_vectors


TRIALS={
 'target':Conditions(),
 'shielded':Conditions('shielded',convection=2.,exchange=3.,coefficients=(2.,3.5,.5),to_board=1.),
 'all_lands':Conditions('all_lands',to_board=1.),
 'half_air':Conditions('half_air',convection=2.),
 'thin_wall':Conditions('thin_wall',foil=.8,wall=.67),
 'poor_joint':Conditions('poor_joint',contact=.5),
 'grille':Conditions('grille',convection=8.),
 'no_radiation':Conditions('no_radiation',exchange=0.),
 'small_patch':Conditions('small_patch',patch=8.),
 'no_leads':Conditions('no_leads',lead=0.)}


def sources():
    return files()+[HERE/'evaluate.py',HERE/'runs.py',HERE/'flow_vectors.py']


def name(which,h,arg):
    return f'{which}-{h:g}-{arg}'


def get(folder,arg):
    if arg.startswith('fault'):
        return case(272,folder),fault(arg.split('-')[1])
    fields=arg.split('-')
    opt={}
    i=int(fields[0])
    if len(fields)>1:
        mode=fields[1]
        if mode=='esr':opt.update(cap_R=5.92)
        elif mode=='joint':opt.update(jack_R=.05)
        elif mode=='none':opt.update(jack_R=0.,cap_R=0.)
        elif mode=='fine':opt.update(steps=256)
        else:opt.update(profile=mode,steps=int(fields[2]))
    return case(i,folder,**opt),None


def inputs(folder,arg):
    s,f=get(folder,arg)
    key=s.row.get('profile','waves')
    q=E/f'loss-{key}-{s.row["line_V"]:g}-{s.row["steps"]}.json'
    assert s.row==read(q)
    return s,f,[q]


def store(target,rec,fields):
    f=E/('thermal-'+target+'.npz')
    np.savez_compressed(f,**fields)
    rec['contours_hash']=sha(f)
    rec['contours']=f.name
    out=E/('thermal-'+target+'.json')
    out.write_text(json.dumps(rec,separators=(',',':'),allow_nan=False)+'\n')


def solve(folder,opt,h,args):
    items=sources()
    start=hashes(items)
    solver=Problem(folder,h,TRIALS[opt])
    for arg in args:
        s,event,source=inputs(folder,arg)
        expected=hashes(source)
        out,t=solver.solve(s,event)
        out['heat_flow']=flow_vectors.result(solver,t)
        assert start==hashes(items) and expected==hashes(source)
        out.update(hashes={**start,**expected},bridge_input=sha_bytes(s.bridge),
                hardware_verified=False,release=False,case=arg)
        if event:out['events']=control_loss.events()
        store(name(opt,h,arg),out,solver.contours(t))
    del solver
    gc.collect()


def sha_bytes(row):
    from hashlib import sha256
    # Rectifier results may come from the replay cache or the final merged ledger.
    data={k:v for k,v in row.items() if k not in ('index','line_V','mode')}
    return sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def check(path):
    from scenarios import bank,R
    x=read(path)
    assert not x['release'] and not x['hardware_verified']
    assert abs(x['conservation_error_W'])<1.e-6
    assert x['hashes']==hashes([R.parent/f for f in x['hashes']])
    assert sha(E/x['contours'])==x['contours_hash']
    idx=x['input'].get('index',272)
    assert x['bridge_input']==sha_bytes(bank()[idx])
    return x


if __name__=='__main__':
    if sys.argv[1]=='--check':
        rows=sorted(f for f in E.glob('thermal-*.json') if f.with_suffix('.npz').exists())
        for f in rows:check(f)
        print('checked',len(rows))
    else:
        folder=Path(sys.argv[1])
        for arg in sys.argv[2:]:
            key,pitch,trial=arg.split(':')
            solve(folder,key,float(pitch),trial.split(','))
