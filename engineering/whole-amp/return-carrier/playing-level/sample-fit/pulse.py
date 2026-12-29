"""Replay a high frequency burst. Retain the numerical stops and equivalent-reference retries."""
import sys,json
from unittest.mock import patch
from circuit import PARENT,E,k,trim_at,net
from recipes import get

sys.path.insert(0,str(PARENT/'reserve'))
import fit
assert fit.sw.fixture is k.fixture


def pulse(label,case,step,ref):
    p,cf,cg=get(label)
    def fitted(data,name,bank):
        assert name==case and bank==(cf,cg)
        trim=trim_at(p,case,cg,cf)
        return trim,k.variant(net(p,case,'held',trim,cg,cf),12500,'active')
    with patch.dict(fit.BANKS,{label:(cf,cg)}), patch.object(fit,'deck',fitted), \
            patch.object(fit.recovered,'prepare',fit.prepare):
        doc=fit.recovered.calculate(label+'-'+case,step,ref)
    assert abs(doc['stop_s']-.0009)<1.e-12 and doc['cycles']==list(range(14,19))
    return doc


if __name__=='__main__':
    assert __debug__ and len(sys.argv)==5
    tag,load,step,ref=sys.argv[1:]
    step,ref=int(step),int(ref)
    path=E/f'{tag}-{load}-{step}ns-r{ref}.json'
    try:
        r=pulse(tag,load,step,ref)
    except AssertionError as exc:
        if 'Timestep too small' not in str(exc):
            raise
        path.with_suffix('.stop.json').write_text(json.dumps(dict(label=tag,case=load,step_ns=step,
            reference_index=ref,diagnostic=str(exc),complete=False),indent=1)+'\n')
        raise
    print(tag,load,r['fund_Vpk'],min(r['margin_V']),flush=True)
    path.write_text(json.dumps(r,indent=1,allow_nan=False)+'\n')
