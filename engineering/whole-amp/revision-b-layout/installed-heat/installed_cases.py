"""Replay the 107 installed heat cases on the corrected 8/6/4-layer set."""
import sys,json,gc
from pathlib import Path
import numpy as np
import installed_paths as use
import assembly_cases as ref
from assembly_cases import prior,sha,read,HOLD,check



def stamp(layout=use):
    return dict(assembly=ref.stamp(),reverb=use.plug.stamp(),installed=layout.stamp(),script=sha(Path(__file__)))


def path_for(folder,mode,h,tag,state,layout=use):
    p=folder/layout.STORE/f'case-{mode}-{h:g}-{tag}-{state}.json'
    return p,p.with_suffix('.npz')


def solve(folder,mode,h,tag,state,code,pair=None,layout=use):
    path,images=path_for(folder,mode,h,tag,state,layout)
    signal,source,old=ref.files(folder,mode,h,tag,state)
    assert old['boards']['reverb']==sha(use.plug.PRE)
    heads=dict(code=code,pose=use.plug.geometry(),basis=sha(source),layout=layout.POWER.parents[1].name,
        boards=layout.identities(),circuit=old['circuit'],
        bridge_input=old['bridge_input'],signal=tag,step_mm=h,mode=mode,state=state,**HOLD)
    if pair and not path.exists():
        result,fields=ref.bank.calculate(*pair,signal,state)
        np.savez_compressed(images,**fields)
        record=dict(**heads,result=result,fields_hash=sha(images))
        ref.verify(record,old,images)
        dest=path.with_suffix('.part')
        dest.write_text(json.dumps(record,allow_nan=False,separators=(',',':')))
        dest.replace(path)
    data=read(path)
    assert all(data[k]==v for k,v in heads.items())
    ref.verify(data,old,images)
    result=data['result']
    print('installed_cases.py',layout.STORE,mode,h,tag,state,*[round(result['board'][k]['peak_C'],5)for k in ('main','power','reverb')],
          result['conservation_error_W'],flush=True)
    return data,old


def run(folder,choice,only,sample,layout=use):
    assert choice in ref.MODES
    mode,step=choice.split(':')
    h=float(step)
    code=stamp(layout)
    jobs=[(prior.HOT,'nominal')]if sample else prior.jobs(mode,h)
    if only:
        for tag,state in jobs:solve(folder,mode,h,tag,state,code,layout=layout)
    else:
        with layout.circuit(folder,h,mode)as pair:
            for tag,state in jobs:solve(folder,mode,h,tag,state,code,pair,layout=layout)
    assert code==stamp(layout)


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1])/'board'
    for opt in sys.argv[2:]:
        if opt.startswith('--'):continue
        run(root,opt,'--check'in sys.argv,'--sample'in sys.argv)
        gc.collect()
