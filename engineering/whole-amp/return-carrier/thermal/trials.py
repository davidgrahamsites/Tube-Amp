"""Screen all loads at 1 mm. Resolve the extremal loads again at finer pitches on each board."""
from pathlib import Path
import sys,json,gc,resource
import numpy as np
import heat_load as h
from heat_load import mat,E,sha,read,lm
from plate import Plate,AIR,terminals,solid

BASE=E/'board-loads.json'


def selected(dataset,mode,step,env):
    if step==1:return set(dataset)
    screening=read(receipt(mode,1,env))['results']
    assert set(dataset)==set(screening)
    peaks=set()
    def pick(rows,value):
        key=max(rows,key=lambda k:value(k))
        peaks.add(key)
        return key
    def choose(test):return [k for k,x in dataset.items()if test(x)]
    # Preserve the hottest board at each population. Keep the model that gave the highest peak for the extra fine check.
    if step<.25:return {max(screening,key=lambda k:screening[k]['peak_C'])}
    for prefix in ['idle','choke','cross','bound']:
        for stress in [True,False]:
            subset=choose(lambda x:x['code'].startswith(prefix)and x['stress']==stress)
            pick(subset,lambda k:screening[k]['peak_C'])
    pick(dataset,lambda k:dataset[k]['total_board_W'])
    pick(dataset,lambda k:dataset[k]['copper_W'])
    for ref in ['U2','L1','L2','C17','C18']:
        pick(dataset,lambda k:dataset[k]['parts_W'][ref])
    peaks.add(mode+'-choke-1-376-J2-base')
    return peaks


def receipt(mode,step,env):
    return E/f'tray-{mode}-{step:g}-{env}.json'


def config(mode,step,env):
    assert step in mat.H and mode in ('thin','nominal') and env in AIR
    req=[Path(__file__),Path(h.__file__),Path(sys.modules['plate'].__file__),BASE,E/('material-'+mode+'.json')]
    if step<1.:req.append(receipt(mode,1.,env))
    return dict(mode=mode,step_mm=step,environment=env,air_C=AIR[env][0],h_W_m2K=list(AIR[env][1:]),
        inputs={p.name:sha(p)for p in req},geometry=mat.source(),release=False,hardware_verified=False)


def verify(work,mode,step,env):
    path=receipt(mode,step,env)
    actual=read(path)
    results=actual.pop('results')
    peak=actual.pop('hottest')
    expected=config(mode,step,env)
    assert actual==expected
    loads=read(BASE)['results']
    rows={k:v for k,v in loads.items()if v['foil']==mode}
    assert set(results)==selected(rows,mode,step,env)
    assert peak==max(results,key=lambda k:results[k]['peak_C'])
    for key,rec in results.items():
        assert abs(rec['total_W']-rows[key]['total_board_W'])<1.e-8
        assert abs(rec['total_W']-sum(rec['faces_W'].values()))<1.e-7
        assert rec['minimum_C']>=actual['air_C'] and rec['max_residual_W']<1.e-8
        assert rec['peak_C']==rec['max_C'] and rec['peak_C']>=max(v['peak_C']for v in rec['terminals'].values())
    if step==.25:
        with np.load(work/'carrier-thermal'/(path.stem+'.npz'),allow_pickle=False)as z:
            assert set(z.files)=={k+t for k in results for t in ['_temp','_flow']}
            for k,rec in results.items():
                a=z[k+'_temp']
                v=z[k+'_flow']
                assert a.shape==(4,256,432)and v.shape==(3,256,432)
                assert abs(float(np.nanmax(a))-rec['max_C'])<.00001
                np.testing.assert_allclose(np.nansum(v,axis=(1,2),dtype=float),[x['net_W']for x in rec['through']],atol=1.e-6)
    print('trials.py verified',path.stem,len(results),peak,round(results[peak]['peak_C'],4),flush=True)


def solve(work,mode,step,env):
    target=receipt(mode,step,env)
    if target.exists():return verify(work,mode,step,env)
    options=config(mode,step,env)
    record=read(BASE)
    assert h.paths()==record['inputs']
    loads={k:x for k,x in record['results'].items()if x['foil']==mode}
    picked=selected(loads,mode,step,env)
    thin=mode=='thin'
    reader=lm.Reader(work,thin)
    assert record['electrical'].items()>=reader.files.items()
    names=sorted({loads[k]['code']for k in picked})
    items={r.name:r for r in h.sweep(work,reader,names)if r.name in picked}
    assert set(items)==picked
    for label,item in items.items():assert json.loads(json.dumps(item.detail))==loads[label]
    spec=mat.load(work,thin,step)
    board,_,_=mat.c.build(thin)
    grid=solid.Grid.create('T05',spec,0)
    parts=terminals(board,grid)
    del board,grid
    gc.collect()
    model=Plate(spec,env,parts)
    measured={}
    matrices={}
    seed=None
    for i,(key,item)in enumerate(items.items(),1):
        tiles=item.tiles(reader)
        rhs=model.inputs(item.detail,tiles)
        value,seed,temp,flow=model.calculate(rhs,seed)
        value['peak_C']=value['max_C']
        measured[key]=value
        if step==.25:
            matrices[key+'_temp']=temp.astype(np.float32)
            matrices[key+'_flow']=flow.astype(np.float32)
        if step<1 or i%20==0:print('trials.py',target.stem,i,len(items),key,round(value['peak_C'],3),flush=True)
        del temp,flow,rhs,tiles
    if matrices:np.savez_compressed(work/'carrier-thermal'/(target.stem+'.npz'),**matrices)
    peak=max(measured,key=lambda k:measured[k]['peak_C'])
    assert options==config(mode,step,env)
    options.update(hottest=peak,results=measured)
    target.write_text(json.dumps(options,separators=(',',':'),allow_nan=False)+'\n')
    print('trials.py RSS',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    verify(work,mode,step,env)


if __name__=='__main__':
    assert __debug__
    for item in sys.argv[2:]:
        if item=='--check':continue
        m,s,e=item.split(':')
        (verify if '--check'in sys.argv else solve)(Path(sys.argv[1]),m,float(s),e)
        gc.collect()
