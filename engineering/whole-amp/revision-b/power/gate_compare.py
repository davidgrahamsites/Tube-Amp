"""Keep both original JFET channels. Replace only the two equal gate resistances.
Report failed convergence without changing timing or crediting a missing output test.
"""
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import json
import re
import sys
import off_rating as monitor
from off_rating import cutoff,c,p,model


def linear(root,line,loop):
    d=monitor.ACCESS(root,line,loop)
    assert d.count('.param Rgoff1={Rgoff}\n')==2
    corrected=cutoff.fixed_gate(d)
    assert corrected.count('RRg g gi {Rgon1}')==2
    assert len(re.findall(r'(?im)^J1 d g s jfet_650(?:_B)?\s*$',corrected))==2
    stamp=sha256((monitor.STAMP+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    return corrected.replace('\n.end\n',f'\n* equal gate check {stamp}\n.end\n')


def replay(folder,v,drive):
    option='C'
    key='fixedC'
    added=tuple(n for n in model.NODES if n not in p.LATE+p.rated.NODES)
    with patch.dict(c.OPTIONS,{key:model.VERSIONS[option]}),patch.object(c,'NET',model.trial_input),patch.object(p,'net',linear),\
         patch.object(p,'capture',monitor.capture),patch.object(p,'LATE',p.LATE+added),patch.object(p.rated,'run_transient',monitor.checked):
        try:
            c.trial(folder,v,key,drive)
        except RuntimeError as e:
            msg=str(e)
            if 'Transient did not complete' not in msg:raise
            print('stopped',v,msg[-290:],flush=True)
            return dict(line=v,seed_mVpk=drive,converged=False,detail=msg.split('doAnalyses:')[-1][:245])
    return dict(line=v,seed_mVpk=drive,converged=True,output=f'combined-{key}-{v}.json')


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for token in sys.argv[2:]:
        value,x=token.split(':')
        result=replay(folder,int(value),float(x))
        data=dict(scope='Gate commands remain at -18 V and both channels use the full model. Use a fixed 4 ohm gate resistor for both current directions.',hardware_verified=False,
                  release=False,result=result,source=sha256(Path(__file__).read_bytes()).hexdigest())
        (p.m.OUT/f'gate-law-{value}.json').write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
