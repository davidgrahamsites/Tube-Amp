"""Reapply the complete timing checks to the two loaded voltage inputs."""
import loaded as run
from loaded import a,E
from unittest.mock import patch
from importlib.util import spec_from_file_location,module_from_spec
import sys,json

def mixed(report):
    from itertools import product
    margins=[]
    for i in range(len(run.SPEC)):
        row=json.loads(run.path(i).read_bytes())
        for stage,x,y in zip(('first','final'),row['sampler']['specified']['marks'],
                                row['observed']['permission'][3:],strict=True):
            for values in product(*((x[k],y[k])for k in x)):
                v=a.gate.check(dict(zip(x,values)),stage)
                lo,key=min((amount,k)for k,amount in v['margins'].items()if k.endswith('_V'))
                assert v['always'] and lo>.12
                margins.append((lo,i,stage,key))
    lo,idx,phase,key=min(margins)
    assert len(margins)==report['paired_limits']==320
    return dict(margin_V=lo,reserve_V=lo-.12,case=idx,phase=phase,key=key)

def tests():
    path=E.parent.parent/'verify.py'
    spec=spec_from_file_location('charge_review',path)
    base=module_from_spec(spec)
    spec.loader.exec_module(base)
    assert base.act is a
    def loaded_path(key,i):
        assert key=='fixed'
        return run.path(i)
    with run.loaded(),patch.object(a,'path',loaded_path):
        result=base.full()
    original=base.full()
    changes=[]
    for i,(old,new)in enumerate(zip(original['cases'],result['cases'],strict=True)):
        assert new['case']==old['case']
        row=base.read(run.path(i))
        assert row['result']['above_150mA_s']==0.
        changes.append(dict(index=i,condition=run.SPEC[i][0],peak_change_mA=1000*(new['peak_A']-old['peak_A']),
                         margin_change_mV=new['margin_mV']-old['margin_mV']))
    assert len(changes)==20
    assert result['limits']['V']['value']>.12
    return dict(replay=result,mixed=mixed(result),changes=changes,additional_V=.12,
            analog_margin_V=result['limits']['V']['value']-.12,
            peak_A=max(x['peak_A']for x in result['cases']),
            minimum_mV=min(x['margin_mV']for x in result['cases']),
            hardware=False,authorized=False)

if __name__=='__main__':
    assert __debug__
    target=E/'loaded-review.json'
    report=tests()
    out=json.dumps(report,allow_nan=False,indent=1,sort_keys=True)+'\n'
    if sys.argv[1:]==['--save']:target.write_text(out)
    assert target.read_text()==out
    for k in ('peak_A','minimum_mV','analog_margin_V'):print(k,report[k])
    print(report['mixed'])
    print('Worst peak shift',max(report['changes'],key=lambda x:abs(x['peak_change_mA'])))
