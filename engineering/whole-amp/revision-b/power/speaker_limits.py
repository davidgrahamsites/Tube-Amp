"""Review speaker terminal power across all windows. Compare with the corresponding resistor trial."""
import json
import sys
from math import pi
from pathlib import Path
from rating_windows import E,LINES,files,sha,read,close,common,pair
from steady_limits import identify


def expected_impedance():
    value=read(E/'cajun-loads.json')
    driver=value['driver']
    load,=[u for u in value['models'] if u['name']=='p30000']
    jw=2j*pi*1000
    mot=1/(jw*driver['Cm_F']+1/(jw*driver['Lm_H'])+1/driver['Rm_ohm'])
    z=driver['Re_ohm']+mot
    for branch in load['branches']:
        zl=jw*branch['L_H']
        r=branch['R_ohm']
        z+=zl*r/(r+zl)
    return z,driver['Re_ohm']


def block(v,stage,stop):
    close(v['start_s'],stop-.1)
    close(v['stop_s'],stop)
    assert v['samples']>10000
    z,re=expected_impedance()
    actual=complex(*v['Z1_ohm'])
    close(abs(complex(*v['analytic_ohm'])-z),0.)
    close(abs(actual/z-1),v['relative_Z_error'])
    assert 0<v['real_W']<=v['apparent_VA'] and 0<v['fundamental_W']<=v['apparent_VA']
    close(v['voltage_Vrms'],stage['speaker']['rms'])
    close(v['voltage_Vrms']*v['current_Arms'],v['apparent_VA'])
    close(v['real_W']/v['apparent_VA'],v['power_factor'])
    loss=v['loss_W']
    assert set(loss)=={'voice','motion','0','1','2','3','4'} and min(loss.values())>=0.
    close(loss['voice'],re*v['current_Arms']**2)
    close(v['real_W']-sum(loss.values())-v['stored_rate_W'],v['residual_W'])
    assert min(v['current_THD_pct'],v['voltage_THD_pct'])>=0


def case(kind,line,source,doc=None):
    assert kind in ('loaded','level','zero')
    ref=E/f'combined-offCguard-{line}.json'
    assert sha(ref)==source['origin']
    previous=read(ref)
    path=E/f'{kind}-guard-{line}.json'
    if doc is not None and kind=='level' and 'zero_charge' in doc:
        # The reduced comparison has its own saved file. Never request a missing
        # baseline or attribute its hash to an electrically different input.
        path=E/f'levelz-guard-{line}.json'
        assert doc==read(path)
    d=doc if doc is not None else read(path)
    assert d['line_V']==line and d['previous']==previous['checks']
    assert d['seed']==previous['runs'][-1]['initial_slow_nodes_V']
    assert not d['release'] and not d['hardware_verified']
    files(d['hashes'])
    assert d['hashes'][ref.name]==source['origin']
    assert d['drive_mVpk']==(9. if kind=='level' else previous['drive_mVpk'])
    if kind=='zero':
        for k in ('full','reduced'):assert source[k]==d['zero_charge'][k]
    trials=d['trials']
    assert pair(trials,d['drive_mVpk'])==source['sha256'][kind]
    steady=[r['steady'] for r in trials]
    m=common(steady,line)
    windows=[]
    for row in steady:
        for item,stage,stop in zip(row['transducer'],row['stress'],(.8,.9),strict=True):
            block(item,stage,stop)
            windows.append(item)
    def drift(key):
        return max(abs(windows[i+1][key]-windows[i][key]) for i in (0,2))
    def step(key):
        return abs(windows[1][key]-windows[3][key])
    def peak(key):
        return max(x[key] for x in windows)
    scores=d['checks']
    close(scores['output_drift_W'],drift('real_W'))
    close(scores['power_change_W'],step('real_W'))
    close(scores['relative_impedance_error'],peak('relative_Z_error'))
    close(scores['energy_residual_W'],max(abs(r['residual_W']) for r in windows))
    # These values describe the size of the numerical differences. They give no
    # uncertainty bound for a nonlinear physical speaker at this drive.
    final=windows[-1]
    terminal=peak('voltage_THD_pct')
    current=peak('current_THD_pct')
    bank=max(2*u['bank_and_pass']['equal_56uF_each_A']['AC_rms'] for u in trials)
    return dict(line_V=line,kind=kind,file=path.name,sha256=sha(path),input_mVpk=d['drive_mVpk'],
        final=final,maximum_voltage_THD_pct=terminal,maximum_current_THD_pct=current,under_5pct=terminal<5.,
        THD_step_points=step('voltage_THD_pct'),THD_drift_points=drift('voltage_THD_pct'),
        diagnostics=scores,stress=m,bank_A=bank,
        equal_input_resistor_W=previous['runs'][-1]['last_four_100ms'][-1]['total_AC_W'] if kind!='level' else None)


def agreement(a,b):
    assert a['line_V']==b['line_V'] and a['input_mVpk']==b['input_mVpk']
    assert a['kind']=='loaded' and b['kind']=='zero'
    return {k:abs(a['final'][k]-b['final'][k]) for k in
            ('real_W','current_Arms','voltage_Vrms','voltage_THD_pct','current_THD_pct')}


def inputs():
    control=read(E/'speaker-reference.json')
    files(control['hashes'])
    assert [q['mode'] for q in control['rows']]==['tone','harmonics','changing']
    assert all(q['reversed_rejected'] and q['max_power_errors_W'][-1]<.00025 for q in control['rows'])
    return identify()


def available():
    ids=inputs()
    for line in LINES:
        for kind in ('loaded','zero','level'):
            if (E/f'{kind}-guard-{line}.json').exists():
                v=case(kind,line,ids[line])
                print(kind,line,v['final']['real_W'],v['maximum_voltage_THD_pct'],
                      v['stress']['sensors']['slow_A'],v['stress']['highest_plate_V'],v['bank_A'],flush=True)


if __name__=='__main__':
    if sys.argv[1:]!=['--available']:raise SystemExit('Use --available to list finished comparisons.')
    available()
