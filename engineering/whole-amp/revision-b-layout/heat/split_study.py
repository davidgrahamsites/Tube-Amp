"""Compare the two 200 kΩ branches on an isolated, fully refilled Main board."""
from pathlib import Path
from unittest.mock import patch
import sys
import split_stack as stack
from split_load import Pair,replace_land_values,design
import coupled
from coupled import E,inputs,hashes,sources,full,DESIGNS,sha_bytes
from mesh import read,dump,sha

HERE=Path(__file__).resolve().parent


def result(p,v,trial,share):
    refs=['R21','R22',design.NEW]
    body={k:v['devices'][k]for k in refs}
    heat=sum(body[r]['power_W']for r in refs[1:])
    assert abs(heat-v['parts']['R22']['W'])<1.e-10
    assert len(v['devices'])==68 and abs(v['conservation_error_W'])<1.e-6
    assert len(v['land_C'])==431
    names=sorted(v['land_C'],key=lambda k:v['land_C'][k]['peak_C'],reverse=True)[:10]
    return dict(case=trial,fraction_in_R22=share,body=body,lead_assumptions=v['lead_case'],
        nearby={k:v['land_C'][k]for k in ['R20','R22',design.NEW,'C14','C141','R143','R142']},
        warmest={k:v['land_C'][k]for k in names},board=v['board'],W=v['watts'],
        balance_W=v['conservation_error_W'],equation_W=v['max_residual_W'],nodes=p.n,
        branch_W=heat,max_pair_body_C=max(q['body_C'] for k,q in body.items() if k!='R21'))


def analyze(folder,p,rows,case,kind,share):
    s,flag,source=inputs(folder,case)
    assert not flag
    def fit(model,design):return Pair(model,design,rows,share)
    with patch.object(coupled,'Axial',fit):
        v,t=coupled.solve(p,s,DESIGNS[kind])
    replace_land_values(v,p,t,rows)
    r=result(p,v,case,share)
    r.update(condition=v['condition'],input=full(s),rectifier_input=sha_bytes(s.bridge))
    print('split_study.py',case,p.h,p.tag,kind,share,round(r['board']['main']['peak_C'],3),
          [(k,round(x['body_C'],3))for k,x in r['body'].items()],flush=True)
    return r


def run(folder,job):
    mode,step,case,kinds=job.split(':')
    h=float(step)
    _,_,source=inputs(folder,case)
    deps=sources()+source+[HERE/(name+'.py')for name in ('split_stack','split_load','split_study','coupled','axial')]
    original=hashes(deps)
    path,receipt=stack.verify(folder)
    p,stats,rows=stack.thermal(folder,h,mode)
    tests=[]
    for k in kinds.split(','):
        share={'upper':.525,'lower':.475}.get(k,.5)
        label='leads' if k in ('upper','lower') else k
        tests.append(analyze(folder,p,rows,case,label,share))
    assert original==hashes(deps) and sha(path)==receipt['pcb']
    out=dict(native=receipt,grid=stats,source=original,ports=rows,runs=tests,hardware_verified=False,
        release=False,same_current_model=True,
        method='Main uses the actual refilled candidate copper and four new resistor pad positions. Other boards, contact assumptions and the original distributed losses are fixed. Replace one 100 kΩ heat source with two 200 kΩ bodies. Test unequal sharing at constant total power independently from any change in equivalent resistance. No new circuit response or guarantee of natural airflow.')
    target=E/f'split-{mode}-{h:g}-{case}.json'
    dump(target,out)


if __name__=='__main__':
    for job in sys.argv[2:]:run(Path(sys.argv[1]),job)
