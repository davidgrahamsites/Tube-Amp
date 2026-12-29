"""Compare the two-resistor solution with the original Main board under the same heat inputs."""
import gc
import json
from pathlib import Path
from unittest.mock import patch
import sys
from spreader import change,solid,load,Problem,TRIALS,inputs,sources,hashes,solve,DESIGNS
from spreader import full,read,E,sha_bytes,flow_vectors,store
from pair_copper import trial,HERE,FILE


def output(value):
    parts={k:dict(body=q['body_C'],pads=q['pad_C'],flow=q['to_pad_W']) for k,q in value['devices'].items() if k in ('R21','R22')}
    return dict(peak_C=value['board']['main']['peak_C'],R=parts,
          heat_W=value['watts']['net_in'],balance_error_W=value['conservation_error_W'])


def process(folder,h,jobs):
    first,second,derived=trial(folder)
    meta=read(E/'r21-pair.json')
    assert json.loads(json.dumps(derived))==meta
    measures={}
    def apply(path,tag,res):
        grid=load(path,tag,res)
        if tag=='main':
            for ref,group in [('R22',first),('R21',second)]:
                measures[ref]=change(grid,group,res)
        return grid
    with patch.object(solid,'load',apply):
        model=Problem(folder,h,TRIALS['target'])
    assert set(measures)=={'R21','R22'}
    deps=sources()+[Path(__file__),FILE,HERE.parent/'native/relief.py',E/'r21-pair.json']
    deps.extend(HERE/(k+'.py') for k in ('pair_copper','spreader','spread_cap','coupled','axial'))
    for arg in jobs:
        idx,which=arg.split('/')
        s,_,source=inputs(folder,idx)
        reference=E/f'thermal-target_{which}-{h:g}-{idx}.json'
        base=read(reference)
        old=output(base)
        names=deps+[reference,*source]
        before=hashes(names)
        new,t=solve(model,s,DESIGNS[which])
        z=output(new)
        assert abs(new['watts']['device']-base['watts']['device'])<1.e-9
        assert base['input']==full(s) and base['condition']==json.loads(json.dumps(new['condition'])) and new['lead_case']==base['lead_case']
        assert abs(z['balance_error_W'])<1.e-6
        print('pair_test.py',h,arg,z['peak_C'],[(r,q['body'],q['pads']) for r,q in z['R'].items()],flush=True)
        assert before==hashes(names)
        key=f'{h:g}-{idx}'
        info=dict(hashes=before,bridge_input=sha_bytes(s.bridge),hardware_verified=False,release=False,
                    reference=old,result=z,lead_case=which,mm=h,input=full(s),change=meta,pixel_change_mm2=measures,
                    scope='Two pairs of surface areas. The signal pole of R21 has no extra metal. Hold branch currents fixed.')
        if which=='leads':
            new.update(**info,external=s.off,heat_flow=flow_vectors.result(model,t))
            store(f'spread_pair-{key}',new,model.contours(t))
        else:
            (E/f'pair-{which}-{key}.json').write_text(json.dumps(info,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    for arg in sys.argv[2:]:
        h,jobs=arg.split(':')
        process(Path(sys.argv[1]),float(h),jobs.split(','))
        gc.collect()
