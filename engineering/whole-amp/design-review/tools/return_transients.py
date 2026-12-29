"""Transient tests of the one-stage model. Keep each change distinct from the CB-495 control."""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

from cb495_fixture import trial, fixture_hash, calibration_base
from native_checks import OUT, WHOLE
sys.path.insert(0,str(trial.SIM/'signal-checks'/'tools'))
from signals import harmonic_metrics

BASIS=json.loads((trial.SIM/'mable-filter-trial.json').read_text())
NOM=BASIS['rows']['one_stage']
LIMITS=json.loads((trial.SIM/'return-filter-parts.json').read_text())['target_Vpk']


def calibrated(base,feedback,ground,resistance,db=20):
    if resistance!=100:
        base=trial.change(base,'R616 OUT_BUF OUT_AC 100.0',f'R616 OUT_BUF OUT_AC {resistance}.0')
    if (feedback,ground)!=(1500,820):
        base=trial.change(base,'Clpfb sumlp eq2_out 1.5n',f'Clpfb sumlp eq2_out {feedback}p')
        base=trial.change(base,'Clpg pluslp eqmid 820p',f'Clpg pluslp eqmid {ground}p')
    leg=4990+NOM['trimmer_ohm']
    d=trial.set_gain(base,leg,db)
    observed=trial.low_level_gain(d)*.1/np.sqrt(2)
    if (feedback,ground,resistance,db)!=(1500,820,100,20):
        scale=BASIS['low_level_target_Vrms']/observed
        leg=38200/((1+38200/leg)*scale-1)
        d=trial.set_gain(base,leg,db)
        observed=trial.low_level_gain(d)*.1/np.sqrt(2)
    if abs(observed-BASIS['low_level_target_Vrms'])>.001:
        raise ValueError(('Recheck small signal calibration',leg,observed))
    return d,float(leg),float(observed)


def tone(deck,hz,resolution):
    d=trial.change(deck,'VINPUT pedal 0 DC 0 AC 1',trial.signal_source('pedal',hz,1.35))
    t,waves,actual,solver=trial.run_waveform(d,hz,1/(resolution*hz),('fx_return','srcp','srcn','low'))
    if not np.all(np.diff(t)>0):
        raise ValueError('Inspect raw sample times')
    y=waves['fx_return']
    levels=trial.levels(t,y,hz)
    # One whole period. Omit right endpoint and DC. Check against the new signal tools.
    phase=(17+np.arange(8192)/8192)/hz
    sample=np.interp(phase,t,y)
    metrics=harmonic_metrics(sample,8192*hz,hz,10)
    alt=float(np.sqrt(2)*abs(np.mean(sample*np.exp(-2j*np.pi*hz*phase)))*np.sqrt(2))
    if abs(alt-levels['fundamental_Vpk'])>1e-8:
        raise ValueError('Fundamental mismatch')
    lo,hi=LIMITS[str(hz)]
    bridge=waves['srcp']-waves['srcn']
    last=t>=17/hz
    return dict(hz=hz,max_step_s=1/(resolution*hz),steps_per_cycle=resolution,samples=len(t),
                largest_last_step_s=float(np.diff(t[last]).max()),last_step_limit_s=1/(resolution*hz),
                solver=solver,deck_sha256=fixture_hash(actual),JR1=levels,coherent_metrics=metrics,
                bridge_differential_peak_V=float(np.max(abs(bridge[last]))),
                low_extrema_V=[float(f(waves['low'][last])) for f in (np.min,np.max)],
                reference_Vpk=[lo,hi],signed_margin_V=float(min(levels['fundamental_Vpk']-lo,hi-levels['fundamental_Vpk'])))


def collection():
    yield 'control',1500,820,100,20,20000,1200
    yield 'control',1500,820,100,20,1000,1200
    for row in NOM['spring_active_timing_cap_limits']:
        yield 'timing',row['feedback_pF'],row['ground_pF'],100,20,20000,1200
    for hz in (1000,20000):
        yield 'R616 only',1500,820,560,20,hz,1200
    for row in NOM['spring_active_timing_cap_limits']:
        if (row['feedback_pF']<1500)!=(row['ground_pF']<820):
            yield 'refinement',row['feedback_pF'],row['ground_pF'],100,20,20000,2400


def run(sic,tlv,scratch):
    scratch.mkdir(exist_ok=True)
    base,source=calibration_base(sic,tlv)
    rows=[]
    cache={}
    for i,(tag,fb,g,r,db,hz,step) in enumerate(collection()):
        print(i,tag,fb,g,r,db,hz,step,flush=True)
        key=fb,g,r,db
        if key not in cache:
            cache[key]=calibrated(base,*key)
        deck,leg,y=cache[key]
        path=scratch/f'tone-{i:02}.json'
        details=dict(series=tag,feedback_pF=fb,ground_pF=g,R616_ohm=r,db=db,Hz=hz,
                     resolution=step,leg_ohm=leg,calibration_Vrms=y,AC_sha256=fixture_hash(deck),
                     runner_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        if path.exists() and json.loads(path.read_text())['case']==details:
            row=json.loads(path.read_text())
        else:
            row=dict(case=details,tone=tone(deck,hz,step))
            path.write_text(json.dumps(row,allow_nan=False))
        result=row['tone']
        if tag=='control':
            baseline=next(item for item in NOM['strong_1p35Vpk'] if item['Hz']==hz)
            assert result['deck_sha256']==baseline['deck_sha256']
            assert abs(result['JR1']['fundamental_Vpk']-baseline['JR1']['fundamental_Vpk'])<.01
        print('JR1',result['JR1']['fundamental_Vpk'],result['signed_margin_V'],flush=True)
        rows.append(row)
    report=dict(hardware_verified=False,source=source,configuration=BASIS['winding'],
                method='18 periods of a 1.35 V peak sine. Calibrate each pair at 1 kHz with 0.100 V peak. The 8192 point grid interpolates the final period. Check adaptive time steps, harmonic bins 2 through 10, adjacent periods and selected half time steps.',
                limits='CB-495 averaged bridge and legacy spring mixer with R609. Nominal winding. No switching edges, saturation, installed cables, actual expression circuit or hardware approval.',
                rows=rows)
    (OUT/'transients.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('sic','tlv','scratch'):
        parser.add_argument(key,type=Path)
    run(**vars(parser.parse_args()))
