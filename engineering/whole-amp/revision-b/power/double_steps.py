"""Compare two integration limits on one paired waveform. Never use a copy to fill a missing run."""
from pathlib import Path
import json
import sys
import opening_state as state
from opening_state import review,read,sha,E,close,LIMIT


def verify(folder,line,step):
    reference=read(E/'pulse-limits.json')
    raw=read(review.double.output(line,step))
    _,_,meta=review.double.case(folder,line,step)
    ref,=[r for r in reference['rows'] if r['line_V']==line and r['step']==step]
    data=review.summarize(raw,meta,ref)
    for k,eps in [('thermal_A',1.e-7),('fundamental_W',1.e-5),('plate_peak_V',1.e-4)]:
        close(data['original_first_difference'][k],0.,eps)
    rejected=review.negatives(raw,meta,ref)
    assert rejected==13
    hist=state.row(folder,line,step)
    if (line,step)==(242,64):
        # The original one-event study has no socket replay for this one coarse case.
        assert 'repeated' not in ref
    else:
        replay=ref['repeated']['high'][0]
        assert replay['period_s']==.4 and replay['fill']=='none'
        copy=data['cases']['high']['copied']
        assert copy['first_s']==replay['first_s']
        assert copy['phase_and_skew_count']==replay['crossing_cases']
    return raw,data,hist,rejected


def signature(r):
    return r['phase'],r['skew_s'],r['corner'],r['half']


def comparison(low,high):
    identity=('fixture','single','line_V','hz','input_mVpk','overload_start_s','period_s','end_s')
    assert all(low[k]==high[k] for k in identity)
    pairs={}
    for k in ('actual','copied'):
        x={signature(r):r[k] for r in low['detector']}
        y={signature(r):r[k] for r in high['detector']}
        assert x.keys()==y.keys() and len(x)==48
        def hit(v):return v['first_crossing_s'] is not None
        flips=[list(i) for i in sorted(x) if hit(x[i])!=hit(y[i])]
        delta=[abs(x[i]['second']['peak_A']-y[i]['second']['peak_A']) for i in x]
        pairs[k]=dict(changed=flips,largest_A=max(delta))
    return pairs


def check_pair(folder,line):
    raw,coarse,c_start,old_rejected=verify(folder,line,64)
    other,fine,f_start,rejected=verify(folder,line,128)
    same=comparison(raw,other)
    assert old_rejected==rejected
    assert c_start['steps']==64 and f_start['steps']==128
    assert c_start['line_V']==f_start['line_V']==line
    diff={}
    for name in review.CORNERS:
        a=coarse['cases'][name]
        b=fine['cases'][name]
        left=a['actual']['second_A']
        right=b['actual']['second_A']
        bounds=[r['cases'][name]['actual']['peak_interval_A'] for r in (c_start,f_start)]
        lower=min(k[0] for k in bounds)
        upper=max(k[1] for k in bounds)
        assert lower<=min(left,right)<=max(left,right)<=upper
        diff[name]=dict(coarse_A=left,fine_A=right,change_A=right-left,
            crossing_changed=(left>=LIMIT)!=(right>=LIMIT),
            copied_fine_A=b['copied']['second_A'],copy_change_A=b['copied']['second_A']-right,
            first_sample_s=b['actual']['sample_time_s'],first_elapsed_s=b['actual']['first_s'],
            phases=b['actual']['phase_and_skew_count'],copied_phases=b['copied']['phase_and_skew_count'],
            sensitivity_range_A=[lower,upper],
            sensitivity='below' if upper<LIMIT else 'reached' if lower>=LIMIT else 'unresolved')
    w=fine['windows'][4]
    delta={k:w[k]-coarse['windows'][4][k] for k in w if k!='at_s'}
    return dict(line_V=line,hz=raw['hz'],steps=[64,128],fine_samples=other['samples'],
        changed_records=same,checks=diff,first=fine['windows'][1],second=w,
        shift_in_second=delta,second_minus_first=fine['second_minus_first'],fine_rejected=rejected,
        files={d['file']:d['sha256'] for d in (c_start,f_start)})


def report(folder,complete):
    rows=[]
    for line in review.double.TARGETS:
        f=review.double.output(line,128)
        if f.is_file():rows.append(check_pair(folder,line))
        elif complete:raise AssertionError(f)
        else:
            # Check the original record while waiting for the independent solution.
            raw,_,_,_=verify(folder,line,64)
            assert all(not r['changed'] and r['largest_A']==0. for r in comparison(raw,raw).values())
            _,_,meta=review.double.case(folder,line,128)
            assert raw['fixture']==meta['fixture']
    if not complete:return rows
    assert len(rows)==3
    for step in (64,128):
        saved=read(E/f'pulse-history-{step}.json')
        assert saved==state.summary(folder,step)
    deps=[Path(__file__),Path(state.__file__),Path(review.__file__),Path(review.double.__file__),
          E/'pulse-double.json',E/'pulse-history-64.json',E/'pulse-history-128.json']
    return dict(release=False,hardware_verified=False,rows=rows,fine_samples=sum(r['fine_samples'] for r in rows),
        invalid=sum(r['fine_rejected'] for r in rows),hashes={p.name:sha(p) for p in deps},
        scope='Each step uses the same circuit and drive. The copied detector takes the first block of its own run. The sensitivity range spans the two resolutions with independent 0.5 mA opening changes. This is not a numerical error guarantee or a real duty limit.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--write','--check','--available')
    complete=sys.argv[2]!='--available'
    result=report(Path(sys.argv[1]),complete)
    if complete:
        f=E/'pulse-steps.json'
        raw=json.dumps(result,allow_nan=False,indent=1)+'\n'
        if sys.argv[2]=='--write':f.write_text(raw)
        assert f.read_text()==raw
        print('Fine samples and input rejections',result['fine_samples'],result['invalid'])
    rows=result['rows'] if complete else result
    print('Pairs',len(rows))
    for line in rows:print(line['line_V'],line['checks']['high'])
