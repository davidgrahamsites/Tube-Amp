"""Join seven stored runs with four gain budgets. Read only. --save replaces results.json."""
import hashlib
import json
from pathlib import Path
import sys

import analytic
import guard

D=Path(__file__).resolve().parent
R=D.parent
E=R/'evidence'
P=R/'power'
CASES=((132,400,256),(220,400,512),(242,400,256),(220,800,256),
       (132,4000,128),(220,4000,128),(242,4000,128))
ARCHIVE=1e-7


def stamp(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data,'sha256').hexdigest()


def file(name):
    found=[base/name for base in (P,E,R/'commission',R.parent/'tools') if (base/name).is_file()]
    assert len(found)==1,name
    return found[0]


def read(path):
    return json.loads(path.read_text())


def linked(p):
    value=read(p)
    assert all(value[k] is False for k in ('release','hardware_verified','operation_authorized'))
    for name,h in value['inputs'].items():
        assert stamp(file(name))==h,(p.name,name)
    return value


def cpu(base,archive,check):
    rel=Path('processor/x86_64/comparison-132-4000-128.json')
    result=read(base/rel)
    row=result['replayed']
    assert result['architecture']=='x86_64' and result['matches_archive'] is True
    assert result['hardware_verified'] is False and result['release'] is False
    assert result['adapter']==stamp(P/'shunt_gap.py') and result['run']==stamp(P/'processor_gap.py')
    original,=[q for q in archive['runs']if (q['line_V'],q['period_ms'],q['steps'])==(132,4000,128)]
    assert original==row and len(row['cases'])==48
    npz=base/rel.parent/'gap-132-4000-128.npz'
    if check:assert stamp(npz)==row['sha256']
    x=read(npz.with_suffix('.json'))
    arm=read(base/npz.with_suffix('.json').name)
    keys=('parent','fixture','steps','onset_s','end_s','line_V','hz','envelope_source')
    assert all(x[s]==arm[s]for s in keys)
    assert x['samples']==result['samples']
    return dict(relative_file=str(rel),digest=stamp(base/rel),samples=x['samples'],
            replayed_sha256=row['sha256'],equal_records=len(row['cases']),same_summary=True,
            same_fixture=True,python=result['python'],library=result['library'])


def replay(phase,room,archive):
    v,ms,steps=(room[k]for k in ('line_V','period_ms','steps'))
    if ms==400:
        assert not room['archive_outside'] and phase['control_error_A']<ARCHIVE
        return None
    ref,=[q for q in archive['runs']if (q['line_V'],q['period_ms'],q['steps'])==(v,ms,steps)]
    chk=phase['archive_check']
    assert chk['archive_tolerance_A']==ARCHIVE and chk['direct_tolerance_A']==1e-10
    assert ref['sha256']==chk['archive_sha256'] and ref['fixture']==chk['fixture']
    assert phase['cache_hash']==chk['current_sha256']
    assert chk['same_archive']==(ref['sha256']==phase['cache_hash'])
    source=phase['results']['check']['original']
    delta={k:source[k]-ref['summary']['high'][k] for k in analytic.LIMITS}
    assert delta==chk['archive_difference_A']
    assert room['archive_difference_A']==max(map(abs,delta.values()))
    failed=[k for k,x in delta.items() if abs(x)>=ARCHIVE]
    assert failed==room['archive_outside']==chk['missed'] and (not failed)==chk['archive_match']
    control=max(map(abs,chk['direct_difference_A'].values()))
    assert control<1e-10
    all_cases=chk['all_cases']
    assert len(all_cases)==4 and len(ref['cases'])==48
    switched=sum(len(row['threshold_changes']) for row in all_cases.values())
    assert switched==0
    return dict(fast_delta_uA=delta['fast_peak_A']*1e6,failures=failed,all_delta_A=delta,
                max_direct_A=control,threshold_changes=switched,archive_sha256=ref['sha256'])


def group(base,case,spec,archive,check):
    name='-'.join(map(str,case))
    files=[E/(k+'-'+name+'.json')for k in ('opening-train','opening-room','shunt-phase')]
    train,room,phase=map(linked,files)
    assert train['script']==stamp(P/'opening_train.py')
    assert train['limits']==room['limits_A']==phase['limits_A']==analytic.LIMITS
    assert room['file']==files[2].name and room['stamp']==stamp(files[2])
    assert train['trace']==room['trace']==phase['cache_hash']
    assert train['trace'] and phase['signal']==Path(phase['signal']).name
    if check:assert stamp(base/phase['signal'])==train['trace']
    for r in (train,room,phase):
        assert tuple(r[k]for k in ('line_V','period_ms','steps'))==case
    assert phase['line_Hz']==train['frequency_Hz']==(60 if case[0]==132 else 50)
    assert phase['rate_Hz']==32000 and phase['shifts']==list(range(-8,9))
    assert train['samples']==case[1]*32 and room['initial_spread_A']==.0005
    assert room['shift_error_V']==.01 and room['offset_A']==(.0001+.3/2/(2**23-1))/.1
    assert room['max_error_A']<1e-10 and max(map(abs,room['direct_delta_A']))<1e-10
    assert set(train['options'])==set(room['options'])==set(analytic.LABELS)
    coeff=room['coefficients']
    return dict(key=name,frequency_Hz=train['frequency_Hz'],block_samples=train['samples'],
        stamps={q.name:stamp(q) for q in files},trace=phase['signal'],trace_sha256=train['trace'],
        equality_gain=analytic.equalities(coeff,room),zero_gain_A=analytic.upper(coeff,0.),
        archive=replay(phase,room,archive),
        rows=[analytic.evaluation(case,k,train,room,phase,spec[k]) for k in analytic.LABELS])


def build(base,check=False):
    archive=read(E/'winding-spacings-full.json')
    specs=read(E/'shunt-window.json')
    assert all(q['release'] is False and q['hardware_verified'] is False for q in (archive,specs))
    budgets={v['label']:v for v in specs['options']}
    cases=[group(base,c,budgets,archive,check)for c in CASES]
    rows=[v for q in cases for v in q['rows']]
    total=dict(rows=len(rows),pair_flags=sum(bool(a['pair_flags'])for a in rows),
        held_flags=sum(bool(a['held_flags'])for a in rows),slow=sum(bool(a['first_slow'])for a in rows),
        fast=sum('fast_A' in a['held_flags']for a in rows),observer_holds=sum(a['hold']for a in rows),
        first_hit=[sum(a['first_opening']==j for a in rows)for j in [1,2,3]],
        max_recheck_A=max(a['max_recheck_A']for a in rows))
    sources=[D/k for k in ('guard.py','analytic.py','saved.py','study.py')]
    sources.extend(R/'commission'/name for name in ('inhibit.py','winding_events.py','winding.py','winding_record.py'))
    sources.extend([E/'shunt-window.json',E/'winding-spacings-full.json',P/'phase_replay.py',P/'processor_gap.py'])
    return guard.envelope(total=total,cases=cases,x86=cpu(base,archive,check),
            sources={str(q.relative_to(R)):stamp(q) for q in sources},archive_limit_A=ARCHIVE)


def main():
    if not __debug__:raise RuntimeError('Source checks require assertions')
    if not set(sys.argv[2:])<={'--save','--traces'}:raise SystemExit('Unexpected option')
    report=build(Path(sys.argv[1]),'--traces'in sys.argv or '--save'in sys.argv)
    path=D/'results.json'
    data=json.dumps(report,allow_nan=False,indent=1)+'\n'
    if '--save'in sys.argv:path.write_text(data)
    assert path.read_text()==data
    print('Checked',report['total'])
    print('x86 matches',report['x86']['equal_records'],'stored cases')


if __name__=='__main__':
    main()
