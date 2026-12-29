"""Replay the 107 installed heat cases with the corrected Reverb board and rigid orientation."""
import sys,json,gc
from pathlib import Path
import numpy as np
import assembly_cases as ref
from assembly_cases import prior,sha,read,HOLD,check
import plug_paths as use


def stamp():
    return dict(assembly=ref.stamp(),reverb=use.stamp(),script=sha(Path(__file__)))


def path_for(folder,mode,h,tag,state):
    p=folder/'plug'/f'case-{mode}-{h:g}-{tag}-{state}.json'
    return p,p.with_suffix('.npz')


def solve(folder,mode,h,tag,state,code,pair=None):
    path,images=path_for(folder,mode,h,tag,state)
    signal,source,old=ref.files(folder,mode,h,tag,state)
    assert old['boards']['reverb']==sha(use.PRE)
    heads=dict(code=code,pose=use.geometry(),basis=sha(source),layout='boards-review + plug-review',
        boards=dict(old['boards'],power=check(),reverb=sha(use.BOARD)),circuit=old['circuit'],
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
    print('plug_cases.py',mode,h,tag,state,*[round(result['board'][k]['peak_C'],5)for k in ('main','power','reverb')],
          result['conservation_error_W'],flush=True)
    return data,old


def run(folder,choice,only,sample):
    assert choice in ref.MODES
    mode,step=choice.split(':')
    h=float(step)
    code=stamp()
    jobs=[(prior.HOT,'nominal')]if sample else prior.jobs(mode,h)
    if only:
        for tag,state in jobs:solve(folder,mode,h,tag,state,code)
    else:
        with use.circuit(folder,h,mode)as pair:
            for tag,state in jobs:solve(folder,mode,h,tag,state,code,pair)
    assert code==stamp()


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1])/'board'
    for opt in sys.argv[2:]:
        if opt.startswith('--'):continue
        run(root,opt,'--check'in sys.argv,'--sample'in sys.argv)
        gc.collect()
