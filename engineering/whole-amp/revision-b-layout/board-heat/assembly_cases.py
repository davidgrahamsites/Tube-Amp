"""Repeat the 107 reference cases at identical electrical inputs. Check currents, temperature fields and energy."""
from pathlib import Path
from collections import Counter
import sys,gc,json
import numpy as np
import board_paths as circuit
from board_paths import heat,fit,E,REF,HERE,OUT,CAN,NATIVE,HOLD,SOURCE,check,read,sha,manifest
import feed_bodies as bank
import discharge_heat as prior
import reverb_pose as view
MODES=('target:2','target:1','shielded:1','target:0.5','shielded:0.5')


def stamp():
    files=[Path(__file__),Path(view.__file__),view.SETTINGS,Path(view.exchange.__file__),Path(bank.__file__),Path(circuit.__file__),Path(circuit.grid.__file__),Path(prior.__file__),
        REF/'plane_early.py',REF/'network_early.py',SOURCE/'project.json',*fit.sources(),
        *[E/n for n in ('power-geometry.json','power-audit.json','stack.json','ports.json','ports.npz','ground.json')]]
    return dict(**manifest(*files),resistor_selection=sha(bank.SHEET))


def path_for(folder,mode,h,tag,state,label):
    path=folder/'assembled'/f'{label}-{mode}-{h:g}-{tag}-{state}.json'
    return path,path.with_suffix('.npz')


def files(folder,mode,h,tag,state):
    control=fit.study.check()
    old,intermediate,s,source=prior.match(folder,mode,h,tag,state,control)
    before=read(intermediate)
    assert before['inputs']==prior.manifest() and before['basis']==sha(old)
    assert before['boards']==dict(source['boards'],power=sha(circuit.PARENT))
    assert before['fields_hash']==sha(intermediate.with_suffix('.npz'))
    assert all(before[k]==source[k] for k in ('circuit','bridge_input','state','step_mm','signal','mode'))
    assert not any(before[k]for k in HOLD)
    return s,intermediate,before


def verify(data,before,images):
    now=data['result']
    prev=before['result']
    bank.verify(now)
    assert set(now['land_C'])==set(prev['land_C'])|set(circuit.EXTRA)
    assert now['nodes']>0 and abs(now['watts']['device']-prev['watts']['device'])<1.e-9
    assert set(now['devices'])==set(prev['devices'])|set(bank.BANK)
    assert abs(now['conservation_error_W'])<1.e-6 and now['max_residual_W']<1.e-8
    assert abs(now['watts']['net_in']-now['watts']['net_out'])<1.e-6
    assert data['fields_hash']==sha(images)
    assert len(now['heat_flow'])==3
    with np.load(images,allow_pickle=False)as raw:
        assert len(raw.files)==6
        for tag,v in now['heat_flow'].items():
            assert max(v['cell_balance_error_W'],v['tile_balance_error_W'])<1.e-8
            for face in ('front','back'):
                grid=raw[tag+'_'+face]
                assert not np.isinf(grid).any() and np.isfinite(grid).any()
                assert abs(float(np.nanmax(grid))-now['board'][tag][face]['peak_C'])<.0001


def case(folder,mode,h,tag,state,code,label,pair=None):
    path,images=path_for(folder,mode,h,tag,state,label)
    s,origin,before=files(folder,mode,h,tag,state)
    rows=dict(code=code,pose=view.pose(label),basis=sha(origin),layout='boards-review',boards=dict(before['boards'],power=check()),
        circuit=before['circuit'],bridge_input=before['bridge_input'],signal=tag,step_mm=h,mode=mode,state=state,**HOLD)
    if pair is not None and not path.exists():
        result,fields=bank.calculate(*pair,s,state)
        np.savez_compressed(images,**fields)
        rec=dict(**rows,result=result,fields_hash=sha(images))
        verify(rec,before,images)
        temp=path.with_suffix('.part')
        temp.write_text(json.dumps(rec,separators=(',',':'),allow_nan=False))
        temp.replace(path)
    data=read(path)
    assert all(data[k]==v for k,v in rows.items())
    verify(data,before,images)
    result=data['result']
    print('assembly_cases.py',label,mode,h,tag,state,'power',round(result['board']['power']['peak_C'],5),'R17',
         round(result['devices']['R17']['body_C'],5),'energy',result['conservation_error_W'],flush=True)
    return data,before


def run(folder,option,verify_only,sample=False):
    label,option=option.split('@')
    assert view.available(label) and option in MODES
    mode,mm=option.split(':')
    h=float(mm)
    code=stamp()
    jobs=prior.jobs(mode,h)
    if label=='legacy':assert sample
    if sample:jobs=[(prior.HOT,'nominal')]
    if verify_only:
        for tag,state in jobs:case(folder,mode,h,tag,state,code,label)
    else:
        with view.orient(label),circuit.circuit(folder,h,mode)as pair:
            for tag,state in jobs:case(folder,mode,h,tag,state,code,label,pair)
    assert code==stamp()


if __name__=='__main__':
    assert __debug__
    assert sum(len(prior.jobs(v.split(':')[0],float(v.split(':')[1])))for v in MODES)==107
    for test in sys.argv[2:]:
        if test.startswith('--'):continue
        run(Path(sys.argv[1])/'board',test,'--check'in sys.argv,'--sample'in sys.argv)
        gc.collect()
