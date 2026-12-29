"""Check the 1 ms line transitions against the commanded waveform and sample bounds."""
from pathlib import Path
import sys
import json
from copy import deepcopy
import line_shape as direct
from line_shape import steps,change,E,read,sha
from rating_windows import close

# These attempts missed the original 1 mV pilot-product check and produced no usable data.
REJECTED={'242:two:peak','132:two:return','242:two:return'}


def examine(q,meta):
    assert all(q[k]==v for k,v in meta.items())
    assert q['samples']>=51000 and len(q['phases'])==16
    assert q['prior']['possible_with_cap_error'] and 35<=q['prior']['hold_cap']['min_V']<=35.007
    if 'indirect_fixture' in meta:
        err=q['errors']
        assert set(err)=={'source_V','envelope','pilot_V','product_V'}
        assert 0<=err['envelope']<1.e-7 and all(0<=v<.001 for v in err.values())
    fast=0
    slow=0
    for i,a in enumerate(q['phases']):
        close(a['offset_s'],i/(16*steps.RATE))
        close(a['max_increase_V'],a['peak_source_V']-a['prior_V'])
        assert a['min_source_V']<=a['peak_source_V']<=a['max_source_V']
        assert change.START/steps.RATE<=a['peak_s']<=1.8
        n=(a['peak_s']-a['offset_s'])*steps.RATE
        close(n,round(n))
        for key,error in [('earliest',change.PER_READING),('unavoidable',-change.PER_READING)]:
            assert (a[key] is not None)==(a['max_source_V']+error>=change.ABSOLUTE or a['max_increase_V']+2*error>=change.CHANGE)
            if a[key] is not None:assert change.START/steps.RATE<=a[key]<=1.801
        fast+=int(a['earliest'] is not None)
        slow+=int(a['unavoidable'] is not None)
    assert fast==q['possible_calls'] and slow==q['certain_calls'] and fast>=slow
    close(q['max_change_with_error_V'],max(v['max_increase_V'] for v in q['phases'])+.1)
    close(q['max_absolute_with_error_V'],max(v['max_source_V'] for v in q['phases'])+.05)
    return dict(line_V=q['from_V'],lower_V=q['low_V'],phase=q['phase'],dose_uA=q['dose_uA'],samples=q['samples'],
       upper_change_V=q['max_change_with_error_V'],upper_level_V=q['max_absolute_with_error_V'],
       possible_calls=fast,forced_pairs=slow,reserve_V=q['prior']['hold_cap']['min_V'])


def rejects(folder):
    args=(242,'two','peak')
    _,_,meta=direct.direct(folder,*args)
    ref=read(direct.output(*args))
    tests=[(('hardware_verified',),True),(('release',),True),(('low_V',),242),
        (('errors','product_V'),.001),(('phases',0,'earliest'),.7),(('phases',1,'prior_V'),0.),
        (('phases',2,'offset_s'),.1),(('possible_calls',),10),(('max_change_with_error_V',),0.)]
    for keys,value in tests:
        q=deepcopy(ref)
        z=q
        for k in keys[:-1]:z=z[k]
        assert z[keys[-1]]!=value
        z[keys[-1]]=value
        try:examine(q,meta)
        except AssertionError:continue
        raise AssertionError(keys)
    return len(tests)


def report(folder):
    groups=[]
    for spec in steps.TESTS:
        line,mode,phase=spec.split(':')
        args=(int(line),mode,phase)
        _,_,meta=direct.direct(folder,*args)
        f=direct.output(*args)
        q=read(f)
        a=examine(q,meta)
        a.update(spec=spec,file=f.name,sha256=sha(f),errors=q['errors'])
        old=steps.output(*args)
        if spec in REJECTED:
            assert not old.exists()
            a['excluded']=dict(fixture=meta['indirect_fixture'],reason='At least 1 mV difference from the pilot times the line envelope. No result used.')
        else:
            _,_,prior=steps.source_deck(folder,*args)
            assert prior['fixture']==meta['indirect_fixture']
            b=examine(read(old),prior)
            a['earlier']=dict(file=old.name,sha256=sha(old),upper_change_V=b['upper_change_V'],upper_level_V=b['upper_level_V'],
               change_difference_V=a['upper_change_V']-b['upper_change_V'],level_difference_V=a['upper_level_V']-b['upper_level_V'])
        groups.append(a)
    assert len(groups)==8 and sum('earlier' in r for r in groups)==5
    paths=[Path(__file__),Path(steps.__file__),Path(direct.__file__),Path(change.__file__)]
    return dict(hardware_verified=False,release=False,rows=groups,rejected=sorted(REJECTED),controls=rejects(folder),
        samples=sum(a['samples'] for a in groups),clocks=len(groups)*16,hashes={p.name:sha(p) for p in paths},
        scope='Warm idle, eight explicit amplitude changes. Matched primary connection and low reserve. The direct time expression drives the source. A separate pilot and envelope check it. No startup, music, noise, mixed faults or actual hardware.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--write','--check')
    v=report(Path(sys.argv[1]))
    f=E/'grid-lines.json'
    raw=json.dumps(v,indent=1,allow_nan=False)+'\n'
    if sys.argv[2]=='--write':f.write_text(raw)
    assert raw==f.read_text()
    print(len(v['rows']),v['samples'],v['clocks'],v['controls'])
