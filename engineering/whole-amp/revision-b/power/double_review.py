"""Verify two physical-model events against each other and the repeated sensor block."""
from pathlib import Path
from copy import deepcopy
from itertools import product
from math import isfinite
import sys
import json
import double_burst as double
from double_burst import E,read,sha,close,monitor

CORNERS=monitor.CORNERS
RATE=monitor.SENSOR.RATE
LIMIT=.275
START=.300


def grouping(q):
    rows=q['detector']
    keys=set(product((0,1),(-.00025,0.,.00025),CORNERS,(0,1)))
    index={(r['phase'],r['skew_s'],r['corner'],r['half']):r for r in rows}
    assert len(rows)==len(keys) and set(index)==keys
    for k,row in index.items():
        initial=row['initial_A']
        assert 0<=initial<.45 and 0<row['first_rms_A']<.45 and 0<row['second_rms_A']<.45
        assert row['actual']['first']==row['copied']['first']
        for tag in ('actual','copied'):
            rec=row[tag]
            assert 0<=rec['end_A']<=rec['second']['peak_A']<.45
            shift=row['phase']*.5/RATE
            for key,start in [('first',.3),('second',.7)]:
                a=rec[key]
                assert start<=a['time_s']<start+.4 and 0<=a['peak_A']<.45
                point=(a['time_s']-shift)*RATE
                close(point,round(point))
            crossing=max(rec[k]['peak_A'] for k in ('first','second'))>=LIMIT
            assert crossing==(rec['first_crossing_s'] is not None)==(rec['elapsed_s'] is not None)
            if crossing:
                close(rec['first_crossing_s'],START+rec['elapsed_s']+shift)
                close(rec['elapsed_s']*RATE,round(rec['elapsed_s']*RATE))
                assert 0<=rec['elapsed_s']<.8
                assert (rec['elapsed_s']<.4)==(rec['first']['peak_A']>=LIMIT)
        for low,hi in zip(CORNERS[1:],CORNERS[:-1],strict=True):
            p=index[k[:2]+(low,k[-1])]
            z=index[k[:2]+(hi,k[-1])]
            for method in ('actual','copied'):
                assert p[method]['second']['peak_A']<=z[method]['second']['peak_A']+1.e-11
    def summary(group,tag):
        readings=[r[tag] for r in group]
        crossed=[r for r in group if r[tag]['first_crossing_s'] is not None]
        earliest=min(crossed,key=lambda r:r[tag]['first_crossing_s']) if crossed else None
        return dict(first_A=max(r['first']['peak_A'] for r in readings),second_A=max(r['second']['peak_A'] for r in readings),
            half_records=len(crossed),phase_and_skew_count=len(set((r['phase'],r['skew_s']) for r in crossed)),
            first_s=min((r['elapsed_s'] for r in readings if r['elapsed_s'] is not None),default=None),
            sample_time_s=earliest[tag]['first_crossing_s'] if earliest else None,
            phase=earliest['phase'] if earliest else None,skew_s=earliest['skew_s'] if earliest else None)
    result={}
    for k in CORNERS:
        group=[r for r in rows if r['corner']==k]
        assert len(group)==12
        x=summary(group,'actual')
        y=summary(group,'copied')
        result[k]=dict(actual=x,copied=y,second_delta_A=x['second_A']-y['second_A'],
           time_difference_s=None if None in (x['first_s'],y['first_s']) else x['first_s']-y['first_s'])
    return result


def summarize(q,meta,base):
    assert all(q[k]==v for k,v in meta.items())
    close(q['latest_s'],1.1)
    assert q['samples']>150000 and .15<q['highest_shunt_A']<.5
    rows=q['windows']
    assert len(rows)==7
    results=[]
    for d,n in zip(rows,(2,3,4,6,7,8,10),strict=True):
        state=d['electrodes']
        close(state['start_s'],n/10)
        close(state['stop_s'],(n+1)/10)
        assert state['points']>1000 and d['feed_W']>0
        v=d['speaker']
        close((v['rms']**2-v['mean']**2)/8,d['total_ac_W'])
        assert 0<d['fundamental_W']<=d['total_ac_W']+.003
        legs=[state[p] for p in 'ab']
        for part in legs:
            assert all(abs(part[k+'_residual_A'])<2.e-6 for k in ('grid_feed','plate_feed','cathode'))
        results.append(dict(at_s=n/10,fundamental_W=d['fundamental_W'],total_W=d['total_ac_W'],
            THD_pct=d['harm2to10_pct'],bank_mean_V=state['Bplus_V'],grid_mean_V=state['bias_grid_V'],
            plate_peak_V=max(s['plate_peak_V'] for s in legs),screen_W=max(s['screen_W'] for s in legs),
            grid_charge_C=max(s['grid_charge_C'] for s in legs),source_max_V=d['bias_out']['max']))
    groups=grouping(q)
    assert base['fixture']==meta['single'] and base['line_V']==meta['line_V'] and base['step']==meta['steps']
    # The two jobs differ in stop time and a later command. Keep the actual
    # difference to the original first run separate from the paired comparison.
    x=results[1]
    y=results[4]
    first=dict(fundamental_W=x['fundamental_W']-base['clipped_W'],
        thermal_A=groups['earlier_bound']['actual']['first_A']-base['detectors']['thermal']['peak_A'],
        plate_peak_V=x['plate_peak_V']-base['clipped']['plate_peak_V'])
    assert all(isfinite(v) for v in first.values())
    changes={k:y[k]-x[k] for k in x if k!='at_s'}
    return dict(line_V=q['line_V'],steps=q['steps'],samples=q['samples'],highest_shunt_A=q['highest_shunt_A'],
        original_first_difference=first,windows=results,second_minus_first=changes,cases=groups)


def negatives(q,meta,base):
    tests=[(('release',),True),(('hardware_verified',),True),(('period_s',),.5),(('samples',),0),
        (('overload_start_s',1),.8),(('detector',1,'phase'),2),(('detector',1,'skew_s'),.002),
        (('detector',3,'actual','first','time_s'),.91),(('detector',4,'copied','first','peak_A'),.7),
        (('detector',7,'actual','elapsed_s'),-.3),(('windows',4,'electrodes','start_s'),.71),
        (('windows',4,'electrodes','a','grid_feed_residual_A'),.01),(('windows',5,'total_ac_W'),0.)]
    for keys,value in tests:
        d=deepcopy(q)
        v=d
        for k in keys[:-1]:v=v[k]
        assert v[keys[-1]]!=value
        v[keys[-1]]=value
        try:summarize(d,meta,base)
        except AssertionError:continue
        raise AssertionError(keys)
    return len(tests)


def report(folder,complete):
    rows=[]
    sources=[Path(__file__),Path(double.__file__),E/'pulse-limits.json']
    ref=read(sources[-1])
    invalid=0
    for line in double.TARGETS:
        f=double.output(line,64)
        if not f.exists():
            assert not complete,f
            continue
        _,_,meta=double.case(folder,line,64)
        q=read(f)
        base,=[r for r in ref['rows'] if r['line_V']==line and r['step']==64]
        row=summarize(q,meta,base)
        if not invalid:invalid=negatives(q,meta,base)
        row.update(file=f.name,sha256=sha(f))
        rows.append(row)
    if complete:assert len(rows)==3 and invalid==13
    return dict(release=False,hardware_verified=False,rows=rows,invalid=invalid,
        samples=sum(r['samples'] for r in rows),detector_records=len(rows)*48,
        hashes={p.name:sha(p) for p in sources},
        scope='Two bursts solved without resetting analog or detector state. The paired copy feeds exactly the first 400 ms block twice. No trip feedback, thermal model, load variation or hardware approval.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--available','--write','--check')
    q=report(Path(sys.argv[1]),sys.argv[2]!='--available')
    print(len(q['rows']),q['samples'],q['detector_records'],q['invalid'])
    for r in q['rows']:print(r['line_V'],r['cases']['high'])
    if sys.argv[2]!='--available':
        target=E/'pulse-double.json'
        raw=json.dumps(q,indent=1,allow_nan=False)+'\n'
        if sys.argv[2]=='--write':target.write_text(raw)
        assert target.read_text()==raw
