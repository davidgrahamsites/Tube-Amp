"""Keep the rejected continuations separate from the 180 ms shutdown comparison."""
from pathlib import Path
from itertools import product
import sys
import json
import re
import falling_solve as variants
from falling_solve import probe,tail,review,actions,E,sha,read
from rating_windows import close
from pin_review import resources

STEP=17.5


def trace_summary(history,stop,reason,command):
    close(history['end_s'],stop)
    assert history['late_samples']>0 and history['min_step_s']>0
    assert command+.18<stop<1.8
    assert 'Timestep too small' in reason
    for k,v in history['ranges'].items():
        assert v[0]<=history['at_end'][k]<=v[1]
    loc=re.search('trouble with node "([^"]+)"',reason)
    assert history['later_dump_2_J']>0
    end=history['at_end']
    return dict(stop_s=stop,delta_after_command_ms=1000*(stop-command),diagnostic_node=loc[1] if loc else None,
        min_step_s=history['min_step_s'],bank_V=end['bank_V'],screen_V=end['screen_V'],preamp_V=end['preamp_V'],
        regulator_V=end['regulator_V'],dump_2_A=end['dump_2_A'],last_body_V=end['body_forward_V'],
        incomplete_later_dump_2_J=history['later_dump_2_J'])


def reference(folder,idx,method):
    file=E/f'pin-tail-{idx}-{method}-17.5.json'
    q=read(file)
    resources(folder,q)
    assert q['idx']==idx and not q['release'] and not q['hardware_verified'] and q['step_us']==STEP
    assert not q['through_1p8_s'] and q['rejection'] is None and q['physical_deck_and_command_equal']
    h,=q['attempts']
    assert tail.run(folder,idx,STEP,method,True)==h['deck']
    old=read(E/review.name('ramp',idx,34,'fast',STEP))
    previous,=old['attempts']
    assert previous['fixture']==h['gear_identity']
    close(previous['command_s'],h['command_s'])
    close(max(h['sensed'].values()),h['command_s'])
    m=q['rows']
    assert not m['complete'] and m['full'] is None and not m['release']
    r=review.examine(m,'ramp',idx,34,'fast',STEP)
    initial=review.examine(old,'ramp',idx,34,'fast',STEP)
    close(r['stop_s'],h['end_s'])
    if method=='gear':assert m['comparison']==old['comparison'] and h['end_s']==previous['stop_s']
    z=trace_summary(h['history'],h['end_s'],h['reason'],h['command_s'])
    for result,key in [('plate_change_W','plate_W'),('peak_change_W','peak_W'),('energy_change_J','dump_B_J')]:
        close(q['comparison'][result],r['comparison'][key]-initial['comparison'][key])
    z.update(fault=q['fault'],variant=method,file=file.name,sha256=sha(file),plate_delta_W=q['comparison']['plate_change_W'],
        command_s=h['command_s'],comparison_J=r['comparison']['dump_B_J'])
    return z


def altered(folder,kind,module):
    f=module.path(3,kind,STEP)
    q=read(f)
    resources(folder,q)
    assert q['idx']==3 and not q['release'] and not q['hardware_verified'] and q['step_us']==STEP
    record=q['trace']
    old=read(E/review.name('ramp',3,34,'fast',STEP))
    assert module.run(folder,3,kind,STEP,True)==record['fixture']
    previous,=old['attempts']
    assert q['reference']==previous['fixture']
    meta=dict(file=f.name,sha256=sha(f),variant=kind,fault=old['fault'])
    if q['problem'] is not None:
        assert kind in ('ref','linear') and q['result'] is None and 'floor.check' in q['problem']
        assert 'metrics' not in q
        return dict(**meta,excluded='Initial state did not match. Do not use the later data.')
    assert q['metrics']==probe.assess(q,old)
    assert q['metrics']['through_1p8_s'] is None
    z=trace_summary(record['history'],record['stop_s'],record['reason'],previous['command_s'])
    z.update(meta,plate_delta_W=q['metrics']['delta']['plate_W'],command_s=previous['command_s'],
        comparison_J=q['metrics']['short']['dump_B_J'])
    return z


def report(folder):
    rows=[reference(folder,i,k) for i,k in product((3,12),('gear','euler'))]
    rows.extend(altered(folder,k,probe) for k in probe.VARIANTS)
    rows.extend(altered(folder,k,variants) for k in variants.REVISIONS)
    assert len(rows)==11 and len({r['file'] for r in rows})==len(rows)
    stopped=[r for r in rows if 'excluded' not in r]
    assert len(stopped)==9
    deps=[Path(__file__),Path(probe.__file__),Path(tail.__file__),Path(variants.__file__),E/'grid-actions.json']
    return dict(release=False,hardware_verified=False,rows=rows,complete=0,
        initial_rejections=len(rows)-len(stopped),incomplete=len(stopped),
        hashes={f.name:sha(f) for f in deps},
        scope='Numerical diagnostics for the earlier fixed source comparison. A reported branch name is not a failure diagnosis. Terminal values only describe where integration stopped. Do not use these data to qualify a pulse, discharge time or restart.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--write','--check')
    v=report(Path(sys.argv[1]))
    path=E/'grid-tails.json'
    raw=json.dumps(v,indent=1,allow_nan=False)+'\n'
    if sys.argv[2]=='--write':path.write_text(raw)
    assert path.read_text()==raw
    print(len(v['rows']),v['initial_rejections'],v['incomplete'],v['complete'])
