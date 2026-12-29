"""Carry the preamp/primary-only control to 1.8 s. No screen discharge command."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np
import joint_trip as j
import joint_review as gate
from joint_trip import actions,E,read,sha,source
from rating_windows import close

TRIALS=tuple(spec for spec in j.TRIALS if ':off:' in spec)


def path(spec):
    return E/('pin-long-'+spec.replace(':','-')+'.json')


def inputs(folder,spec):
    assert spec in TRIALS
    line,tag,timing,step=j.parts(spec)
    src,ref,names,initial,meta=j.base(folder,line,tag,timing,step)
    prior=j.output(spec)
    short=read(prior)
    baseline=gate.validate(short,meta,src,initial)
    when=baseline['command_s']
    deck=j.combined(src,when,tag,timing)
    assert source.bias.fixture_hash(deck)==baseline['fixture']
    files=[prior,Path(__file__),Path(j.__file__),Path(gate.__file__),Path(actions.__file__)]
    details=dict(hardware_verified=False,release=False,line_V=line,fault=meta['fault'],step_us=step,
        spec=spec,fixture=baseline['fixture'],command_s=when,hashes={p.name:sha(p) for p in files},
        scope='Continue the same preamp and primary control to 1.8 s. No extra screen discharge. Only the end time changes.')
    return details,deck,ref,names,baseline


def solve(folder,spec):
    meta,deck,ref,names,base=inputs(folder,spec)
    target=path(spec)
    if target.exists():
        stored=read(target)
        assert all(stored[k]==v for k,v in meta.items())
        return stored
    when=meta['command_s']
    print('long_window.py',spec,when,flush=True)
    t,w=j.trace(deck,names,1.8,meta['step_us']*1.e-6)
    before=source.floor.check(deck,t,w)
    assert before['possible_with_cap_error'] and 35<=before['hold_cap']['min_V']<=35.007
    scans=source.clocks(t,w)
    times=gate.phase_bounds(scans)
    close(when,times['B'])
    def metrics(x,y):
        with patch.object(actions.loss,'fire',lambda t,w,c:source.command(source.clocks(t,w))):
            obs=actions.loss.reduce_trace(x,y,when,'A',ref)
        assert obs['commands_s']==times
        off=actions.trip.assess(x,y,when,True)
        on=x>=source.bias.FAULT
        dif=y['cb506_regdiff'][on]
        assert max(abs(dif-y['xpre.regin'][on]+y['b_pre'][on]))<.002
        return dict(observed=obs,cutoff=off,dump=None,reference_diff_V=[float(min(dif)),float(max(dif))],
            peak_reverse_A=float(max(y['reverse'][on])))
    short=metrics(*actions.first_window(t,w,when+j.WINDOW))
    full=metrics(t,w)
    data=dict(**meta,phases=scans,prior=before,short=short,full=full)
    compare(data,meta,base)
    tmp=target.with_suffix('.pending')
    tmp.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    tmp.replace(target)
    return data


def compare(data,meta,base):
    assert all(data[k]==v for k,v in meta.items())
    when=meta['command_s']
    timing=gate.phase_bounds(data['phases'])
    close(timing['B'],when)
    assert data['prior']['possible_with_cap_error'] and 35<=data['prior']['hold_cap']['min_V']<=35.007
    for key in ('short','full'):
        assert data[key]['observed']['commands_s']==timing and data[key]['dump'] is None
    a=gate.levels(data['short'],when,when+j.WINDOW)
    b=gate.levels(data['full'],when,1.8)
    assert b['samples']>a['samples']
    for name in ('plate_W','peak_W','v6_W','screen_W'):
        close(a[name],base[name],.002)
        assert b[name]>=a[name]-1.e-5
    b.update(spec=meta['spec'],line_V=meta['line_V'],fault=meta['fault'],short_W=a['plate_W'],
         change_W=b['plate_W']-a['plate_W'],change_peak_W=b['peak_W']-a['peak_W'],
         residual_W=b['plate_W']-base['plate_W'],late_W=data['full']['observed']['sockets']['a']['final100_W'],
         replay_difference_W=a['plate_W']-base['plate_W'])
    return b


def review(folder):
    rows=[]
    for spec in TRIALS:
        d,*_,prior=inputs(folder,spec)
        q=read(path(spec))
        row=compare(q,d,prior)
        row.update(file=path(spec).name,sha256=sha(path(spec)))
        rows.append(row)
    assert len(rows)==6
    return dict(release=False,hardware_verified=False,rows=rows,samples=sum(x['samples'] for x in rows),
        hashes={p.name:sha(p) for p in [E/'grid-joint.json',Path(__file__)]},
        scope='Quiet primary and preamp control only. The extra screen command is absent in all six records. No startup or hardware clearance.')


if __name__=='__main__':
    folder=Path(sys.argv[1])
    if sys.argv[2] in ('--check','--write'):
        q=review(folder)
        out=E/'grid-long.json'
        raw=json.dumps(q,indent=1,allow_nan=False)+'\n'
        if sys.argv[2]=='--write':out.write_text(raw)
        assert out.read_text()==raw
        print(len(q['rows']),q['samples'])
    else:
        failures=[]
        for spec in sys.argv[2:]:
            try:
                q=solve(folder,spec)
                print(spec,q['full']['observed']['sockets']['a']['plate100_W'],flush=True)
            except (AssertionError,ValueError):
                import traceback
                traceback.print_exc()
                failures.append(spec)
        if failures:raise SystemExit('Incomplete '+str(failures))
