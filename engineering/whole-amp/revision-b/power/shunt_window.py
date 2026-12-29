"""Bound forward indicated current in the archived repeat trials. This is not a trip controller."""
from math import prod,exp
from pathlib import Path
import json
import sys
import shunt_limits as limits
import onset
import shunt_choice as choice
from shunt_choice import OFFSET,b,d,s,monitor,read,sha

sys.path.append(str(d.E.parent/'commission'))
import inhibit
assert Path(inhibit.__file__).resolve().parent==d.E.parent/'commission'
assert inhibit.OPEN_LIMIT==.264 and inhibit.MIN_RECOVERY==3*b.N and inhibit.MAX_WIDTH==b.N
assert s.SHUNT==.100 and b.RATE==32000 and limits.SLOW==.275 and limits.FAST==.450
assert OFFSET==.000100 and b.SPREAD==.0005
GAIN=.020
DELTA=(OFFSET+b.HALF_COUNT)/s.SHUNT
LIMITS=dict(open_A=inhibit.OPEN_LIMIT,before_second_A=inhibit.OPEN_LIMIT,fast_peak_A=limits.FAST,
            slow_first_A=limits.SLOW,slow_second_A=limits.SLOW)
SPACING=d.E/'winding-spacings-full.json'
MARGIN=d.E/'shunt-margin-220-512.json'
RESULT=d.E/'shunt-window.json'


def options():
    prior=limits.curve()
    source=read(MARGIN)['offer']
    rows=list(limits.offers(read(monitor.CAL)))
    assert len(source)==len(rows)==6
    for expected,row in zip(source,rows,strict=True):
        assert all(expected[k]==v for k,v in row.items()) and row['offset_V']==OFFSET
        yield row
    for initial,solder,label in [(0.,0.,'RESI_trim'),(.001,0.,'RESI_raw'),(.001,.001,'RESI_solder')]:
        # Initial tolerance is omitted only for a calibrated, fitted assembly.
        parts=dict(initial=initial,solder_heat=solder,life=.0075,TCR=75*15.e-6,electronics=limits.FIXED,kelvin=.002)
        interval=[prod(1+sign*x for x in parts.values())for sign in (-1,1)]
        gain=max(1-interval[0],interval[1]-1)
        assert 0<gain<GAIN
        yield dict(label=label,part='PCSR2512BR100N6',allowances=parts,factor=interval,gain=gain,
                   offset_V=OFFSET,prior=limits.verify_bounds(gain,OFFSET,prior))
    yield dict(label='design',part='Total channel target',gain=.014,offset_V=OFFSET,
               prior=limits.verify_bounds(.014,OFFSET,prior))


def maxima(rows):
    assert len(rows)==12 and len({(r['phase'],r['skew_s'],r['half'])for r in rows})==12
    return {k:max(r[k]for r in rows)for k in LIMITS}


def delay(key,ms):
    if key=='fast_peak_A':return 0.
    elapsed=ms/1000 if key in ('before_second_A','slow_second_A')else 0.
    return b.SPREAD*exp(-elapsed/2)


def intervals(high,ms,gain):
    assert 0<=gain<=GAIN and ms>=400
    ratio=(1+gain)/(1+GAIN)
    # Positive linear filters act on squares. Weighted Euclidean norm of the masked
    # offset is at most DELTA. The initial RMS increment has its own decaying weight.
    result={}
    for key,limit in LIMITS.items():
        H=high[key]
        assert H>DELTA
        low=ratio*H
        extra=delay(key,ms)
        upper=low+(1-ratio)*DELTA+extra
        critical=(1+GAIN)*(limit-extra-DELTA)/(H-DELTA)-1
        result[key]=dict(lower_A=low,upper_A=upper,reserve_A=limit-upper,
                         equality_gain=critical,lower_reaches=low>=limit,upper_below=upper<limit)
        assert (gain<critical)==(upper<limit) or abs(upper-limit)<1.e-14
    return result


def classify(q):
    # The second opening can still be blocked even if neither hard threshold is reached.
    held=[k for k,r in q.items()if not r['upper_below']]
    reached=[k for k,r in q.items()if r['lower_reaches']]
    state='bounded_below' if not held else 'reaches' if reached else 'overlap'
    return dict(comparison=state,hold=held,lower_reaches=reached)


def project(case,rows):
    ms=case['period_ms']
    points=[q for q in case['cases']if q['corner']=='high']
    high=maxima(points)
    assert all(case['summary']['high'][k]==v for k,v in high.items())
    data={}
    for row in rows:
        q=intervals(high,ms,row['gain'])
        assert row['prior']['prior_model_only']
        # Reconstruct envelopes independently for both polarities, every phase and skew.
        for k,r in q.items():
            for side in ('lower_A','upper_A'):
                assert max(intervals(p,ms,row['gain'])[k][side]for p in points)==r[side]
        data[row['label']]=dict(**classify(q),bounds=q)
    key,value=min(((k,v['equality_gain'])for k,v in q.items()),key=lambda pair:pair[1])
    return dict(line_V=case['line_V'],period_ms=ms,steps=case['steps'],fixture=case['fixture'],
                file_hash=case['sha256'],reference=high,comparison=data,first_limit=key,equality_gain=value)


def run():
    path=Path(__file__)
    archive=read(SPACING)
    assert not archive['hardware_verified'] and not archive['release']
    assert (archive['slow_A'],archive['fast_A'],archive['hz'])==(limits.SLOW,limits.FAST,b.RATE)
    sources=[Path(m.__file__)for m in (onset,onset.separation,monitor)]+[monitor.CAL]
    assert archive['source']=={p.name:sha(p) for p in sources}
    deps=[*sources,path,SPACING,MARGIN,limits.ADC,limits.BASE,
          *[Path(m.__file__)for m in (inhibit,limits,b,choice)]]
    stamp={p.name:sha(p) for p in deps}
    rows=list(options())
    runs=[project(case,rows)for case in archive['runs']]
    assert len(runs)==8 and all(len(q['cases'])==48 for q in archive['runs'])
    for case in runs:
        item=case['comparison']['RESI_raw']
        print('shunt_window.py',case['line_V'],case['period_ms'],case['steps'],
              case['first_limit'],round(100*case['equality_gain'],5),item['hold'],
              [round(v['upper_A']*1000,5) for v in item['bounds'].values()])
    slowest=[q for q in runs if q['period_ms']==4000]
    assert len(slowest)==3
    limiting=min(slowest,key=lambda q:q['equality_gain'])
    cap=limiting['equality_gain']
    assert 0.<cap<GAIN
    for r in rows:
        assert all(q['comparison'][r['label']]['comparison']=='bounded_below' for q in slowest)==(r['gain']<cap)
    assert stamp=={p.name:sha(p) for p in deps}
    record=dict(inputs=stamp,gain_ceiling_reference=GAIN,offset_V=OFFSET,half_count_V=b.HALF_COUNT,
        initial_extra_A=b.SPREAD,limits_A=LIMITS,options=rows,runs=runs,
        longest=dict(spacing_ms=4000,equality_gain=cap,limit=limiting['first_limit'],line_V=limiting['line_V']),
        method='Bound the maximum forward indication at each of five comparisons. Preserve the sign mask, slow state and full-cycle window. Compare only two simulated events. An opening comparison uses the offline planning reserve. It cannot authorize a start. The inverse ADC file reader retains its own uncertainty settings.',
        hardware_verified=False,release=False,operation_authorized=False)
    if '--check'in sys.argv:assert read(RESULT)==record
    else:RESULT.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run()
