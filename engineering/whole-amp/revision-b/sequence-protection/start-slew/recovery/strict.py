"""Check exact recasts of the strict-tolerance control. No added dynamic element."""
from unittest.mock import patch
import json,sys
import precision,replay,roots

def recast(job,name):
    before,d=precision.settings(job)
    src,=[s for s in d.splitlines() if s.startswith('Bcut ')]
    if name=='voltage':
        e='Eds drain_copy 0 cb482sw sense 1'
        new=e+'\n'+src.replace('V(cb482sw,sense)','V(drain_copy)')
    elif name=='gate':
        e='Eds drive_copy 0 control gate_offset 1'
        new=e+'\n'+src.replace('V(control)-V(gate_offset)','V(drive_copy)')
    elif name=='scaled':
        e='Eds current_copy 0 sense aftercut 0.01'
        new=e+'\n'+src.replace('V(gate_offset)','100*V(current_copy)')
    elif name=='law':
        k=src.index('*(1e-12')
        e='Blaw copy_law 0 V='+src[k+1:]
        new=e+'\n'+src[:k]+'*V(copy_law)'
    elif name=='iteration':
        return before,d.replace('itl4=100','itl4=1000')
    elif name=='integrate':
        return before,d.replace('itl4=100','itl4=100 trtol=1')
    else:raise ValueError(name)
    assert new!=src
    return before,replay.deck.swap(d,src,new)
def run(job,name):
    base=replay.transform
    def change(j):
        with patch.object(replay,'transform',base):return recast(j,name)
    with patch.object(replay,'observe',roots.check_roots),patch.object(replay,'transform',change):
        r=replay.calculate(job)
    print(name,r['meter'].get('last_s'),flush=True)
    return dict(name=name,**r)
if __name__=='__main__':
    lane=int(sys.argv[1])
    rows=[]
    for name in ['voltage','gate','scaled','law','iteration','integrate'][lane::2]:
        rows.append(run(next(precision.specs()),name))
    (replay.E/f'strict-probe-{lane}.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
