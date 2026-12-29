"""Compare two exact input sweeps. Keep signed terminal power and resistor ratings separate."""
from pathlib import Path
from copy import deepcopy
from math import isfinite
import json
import sys
import zero_level
import speaker_limits as speaker
from rating_windows import E,LINES,read,sha,files,close

LOW=(108,198)
MODES=('matched','fixed')


def locate(line,group):
    assert line in LINES and group in MODES
    reduced=line in LOW
    if group=='matched':return 'zero' if reduced else 'loaded'
    return 'levelz' if reduced else 'level'


def decision(v):
    """Compare numerical changes with remaining distance to a reference, in percentage points."""
    d=v['maximum_voltage_THD_pct']
    shift=v['THD_step_points']+v['THD_drift_points']
    assert isfinite(d+shift) and d>=0 and shift>=0
    return ('at or above' if d>=5. else 'close' if 5.-d<=shift else 'below'),shift


def unit(line,group,identity,rating):
    kind=locate(line,group)
    if kind=='levelz':v=zero_level.case(line,identity)
    else:v=speaker.case(kind,line,identity)
    assert rating['line_V']==line and rating['sha256']==identity['origin']
    if group=='matched':
        close(v['input_mVpk'],rating['drive_mVpk'])
        close(v['equal_input_resistor_W'],rating['final_ac_W'])
    else:
        assert v['input_mVpk']==9. and v['equal_input_resistor_W'] is None
    file=E/v['file']
    assert file.name==f'{kind}-guard-{line}.json' and sha(file)==v['sha256']
    d=read(file)
    win=[u for t in d['trials'] for u in t['steady']['transducer']]
    assert len(win)==4 and win[-1]==v['final']
    for u in win:
        z=complex(*u['Z1_ohm'])
        assert z.real>0 and z.imag>0
        # For V1=I1*Z, P1=|I1|²*Re(Z). Reject a stored fundamental inconsistent with total RMS.
        i=(u['fundamental_W']/z.real)**.5
        assert i<=u['current_Arms']*1.001 and i*abs(z)<=u['voltage_Vrms']*1.001
        assert abs(u['residual_W'])<.005 and u['relative_Z_error']<.002
        assert u['peak_A']>=u['current_Arms'] and u['terminal_peak_V']>=u['voltage_Vrms']
    final=win[-1]
    tag,sensitivity=decision(v)
    v.update(input_group=group,comparison_5pct=tag,numerical_change_points=sensitivity,
         real_range_W=[min(q['real_W'] for q in win),max(q['real_W'] for q in win)],
         voltage_THD_range_pct=[min(q['voltage_THD_pct'] for q in win),max(q['voltage_THD_pct'] for q in win)],
         incorrect_8ohm_W=final['voltage_Vrms']**2/8,
         extra_if_8ohm_W=final['voltage_Vrms']**2/8-final['real_W'],
         matched_1k_resistor_W=rating['fundamental_W'] if group=='matched' else None)
    return v


def negative(identity):
    # Exercise nonphysical records without touching the original files.
    ref=read(E/'loaded-guard-220.json')
    mutations=[(('line_V',),120),(('release',),True),(('hardware_verified',),True),
          (('drive_mVpk',),9.),(('trials',0,'steps_per_cycle'),64),
          (('trials',1,'applied_deck_sha256'),'bad'),(('trials',1,'duration_s'),.5),
          (('checks','power_change_W'),.25)]
    address=('trials',1,'steady','transducer',1)
    mutations.extend((address+(k,),v) for k,v in [('real_W',-2.),('residual_W',.1),('apparent_VA',1.),
           ('power_factor',1.),('Z1_ohm',[8.,0.]),('voltage_Vrms',2.),('current_Arms',.1),
           ('start_s',.2),('relative_Z_error',1.)])
    for keys,val in mutations:
        d=deepcopy(ref)
        dest=d
        for k in keys[:-1]:dest=dest[k]
        assert dest[keys[-1]]!=val
        dest[keys[-1]]=val
        try:speaker.case('loaded',220,identity,doc=d)
        except AssertionError:continue
        raise AssertionError(keys)
    assert locate(235.4,'matched')=='loaded' and locate(198,'fixed')=='levelz'
    for d,tag in [(0.,'below'),(4.99,'close'),(5.,'at or above')]:
        n=dict(maximum_voltage_THD_pct=d,THD_step_points=.02,THD_drift_points=.001)
        assert decision(n)[0]==tag
    return len(mutations)


def study(complete):
    ids=speaker.inputs()
    src=read(E/'output-limits.json')
    files(src['sources'])
    assert [r['line_V'] for r in src['rows']]==list(LINES)
    refs={r['line_V']:r for r in src['rows']}
    rows=[]
    missing=[]
    for group in MODES:
        for n in LINES:
            name=locate(n,group)
            if not (E/f'{name}-guard-{n}.json').exists():
                missing.append((group,n))
                continue
            rows.append(unit(n,group,ids[n],refs[n]))
    control=speaker.case('loaded',220,ids[220])
    alt=speaker.case('zero',220,ids[220])
    errors=speaker.agreement(control,alt)
    assert errors['real_W']<.0001 and max(errors.values())<.0001
    stopped=[]
    for name in ('speaker-108','loaded-198','level-108','level-198'):
        p=E/f'abort-{name}.json'
        q=read(p)
        assert not q.get('release') and not q.get('hardware_verified')
        stopped.append(p)
    before=[E/x for x in ('speaker-reference.json','output-limits.json','levelz-source.json','cajun-loads.json',alt['file'])]
    paths=before+stopped+[E/r['file'] for r in rows]+[Path(__file__),Path(speaker.__file__),Path(zero_level.__file__)]
    if complete:assert not missing and len(rows)==14,missing
    return dict(release=False,hardware_verified=False,negative_controls=negative(ids[220]),
        scope='Warm 1 kHz, fitted small-signal load and 2 nF lead. Two 100 ms windows at each of two step limits. 5 percent is only a comparison for the speaker. Close marks a smaller gap than the sum of the observed time-step and window differences. This is not a bound on the actual speaker or a guarantee between tested levels.',
        missing=missing,reduction_220=errors,aborted=[v.name for v in stopped],rows=rows,
        hashes={q.name:sha(q) for q in paths},time_windows=len(rows)*4,detector_comparisons=len(rows)*24,
        samples=sum(q['stress']['samples'] for q in rows),max_energy_residual_W=max(q['diagnostics']['energy_residual_W'] for q in rows),
        max_relative_Z_error=max(q['diagnostics']['relative_impedance_error'] for q in rows))


if __name__=='__main__':
    assert sys.argv[1:] in (['--available'],['--check'],['--write'])
    q=study(sys.argv[1]!='--available')
    print('Windows',q['time_windows'],'pending',q['missing'],'negative',q['negative_controls'])
    for z in q['rows']:
        print(z['line_V'],z['input_group'],round(z['final']['real_W'],4),
              round(z['maximum_voltage_THD_pct'],5),z['comparison_5pct'])
    if not q['missing'] and sys.argv[1]!='--available':
        f=E/'load-decision.json'
        text=json.dumps(q,indent=1,allow_nan=False)+'\n'
        if sys.argv[1]=='--write':f.write_text(text)
        assert f.read_text()==text
