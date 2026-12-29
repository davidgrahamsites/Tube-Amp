"""Check overload, loading and sensitivity using the original ngspice adapter."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import sys
import json
import numpy as np
import return_model as rm
from return_model import trial, make, fixture_hash, extremes, harmonic_metrics, LIMITS, VALUES

NODES=('pedal','tip','fx_return','srcp','srcn','fp','fn','legp','legn','aftercu','ex','winding','port','signal','low',
       'eq2_out','eqmid','send_in','mix_out','wet_ac','pi_g1','line8')
SCHEDULE=(20,43.65,82.41,1000,5000,10000,20000)


def scenarios():
    for hz in SCHEDULE:
        yield dict(group='nominal',hz=hz)
    for hz in (20,1000,20000):
        yield dict(group='step',hz=hz,n=2400)
    for tag,pair in extremes()['bounds'].items():
        for i,case in enumerate(pair):
            for gain in (19.,21.):
                yield dict(group='filter',hz=tag,index=i,parts=case['parts'],bridge=gain)
    for tag in (12,100):
        yield dict(group='virtual probe',hz=20000,pF=tag)
        for i,case in enumerate(extremes()['bounds'][20000]):
            yield dict(group='combined probe',hz=20000,index=i,parts=case['parts'],pF=tag)
    for value in (.05,.15):
        yield dict(group='magnetizing',hz=20,adjust={'Lmag':value})
    for value in (5,15):
        yield dict(group='leakage',hz=20000,adjust={'Lleak':value*1e-6})
    for value in (500,1000):
        yield dict(group='winding C',hz=20000,high_pF=value)
    for hz in (20,1000,20000):
        yield dict(group='mute wet',hz=hz,adjust={'RMUTE':1.0})
    for i,case in enumerate(extremes()['bounds'][20000]):
        yield dict(group='step extreme',hz=20000,index=i,parts=case['parts'],bridge=19.,n=2400)


def process(deck, case):
    hz=case['hz']
    n=case.get('n',1200)
    lmag=case.get('adjust',{}).get('Lmag',.1)
    resistance=case.get('adjust',{}).get('Rhighcopper',172.5)
    d=trial.change(deck,'VINPUT pedal 0 DC 0 AC 1',trial.signal_source('pedal',hz,1.35))
    t,w,actual,solver=trial.run_waveform(d,hz,1/(n*hz),NODES)
    assert np.all(np.diff(t)>0)
    last=t>=17/hz
    out=w['fx_return']
    target=LIMITS.get(str(hz))
    level=trial.levels(t,out,hz)
    phase=(17+np.arange(8192)/8192)/hz
    sample=np.interp(phase,t,out)
    metrics=harmonic_metrics(sample,8192*hz,hz,10)
    amp=level['fundamental_Vpk']
    assert abs(2*abs(np.mean(sample*np.exp(-2j*np.pi*hz*phase)))-amp)<1e-8
    def peak(x):
        return float(max(abs(x[last])))
    def ac(x):
        return trial.levels(t,x,hz)['fundamental_Vpk']
    mag=ac(w['ex']-w['fn'])/(2*np.pi*hz*lmag)
    i1=(w['srcp']-w['legp'])/.1595
    i2=(w['srcn']-w['legn'])/.1595
    hi=(w['winding']-w['port'])/resistance
    i1rms=float(np.mean(np.interp(phase,t,i1)**2)**.5)
    branches={k:ac(w[k]) for k in ('tip','mix_out','send_in','signal','pi_g1','wet_ac','low')}
    return dict(JR1=level,window_Vpk=target,
       signed_margin_V=float(min(amp-target[0],target[1]-amp)) if target else None,
       peak_abs_JR1_V=peak(out),other_fundamentals_Vpk=branches,coherent=metrics,magnetizing_Apk=mag,
       peak_high_A=peak(hi),bridge_output_Apk=[peak(i1),peak(i2)],primary_leg_Arms=i1rms,
       bridge_Vpk=peak(w['srcp']-w['srcn']),low_Vpk=peak(w['low']),
       estimated_copper_W=float(.5*np.mean(np.interp(phase,t,(w['fp']-w['aftercu'])/.5)**2)
                        +resistance*np.mean(np.interp(phase,t,hi)**2)),
       loaded_winding_Vpk=ac(w['fp']-w['fn']),solver=solver,steps=n,raw_points=len(t),
       last_max_step_s=float(max(np.diff(t[last]))),transient_sha256=fixture_hash(actual))


def run(args):
    folder,base,i,case=args
    if 'high_pF' in case:
        base=trial.change(base,'.end',"Cport port 0 %sp\n.end"%case['high_pF'])
    d,leg,y=make(base,case.get('parts',VALUES),case.get('bridge',20),case.get('adjust'))
    if 'pF' in case:
        d=trial.change(d,'.end',"Rmeter fx_return 0 10meg\nCmeter fx_return 0 %sp\n.end"%case['pF'])
    stamp=fixture_hash(d)
    path=folder/f'return-{i:02}.json'
    key=dict(scenario=case,leg=leg,open_probe_calibration_Vrms=y,deck_sha256=stamp,
             runner_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    if path.exists() and json.loads(path.read_text())['key']==key:
        return json.loads(path.read_text())
    print('tone',i,case['group'],case['hz'],flush=True)
    row=dict(key=key,loaded_low_level_Vrms=trial.low_level_gain(d)*.1/np.sqrt(2),result=process(d,case))
    path.write_text(json.dumps(row,allow_nan=False))
    print('done',i,row['result']['JR1']['fundamental_Vpk'],row['result']['signed_margin_V'],flush=True)
    return row


def main(folder,ids):
    base=rm.original(folder)
    jobs=[(folder,base,i,c) for i,c in enumerate(scenarios()) if not ids or i in ids]
    with ProcessPoolExecutor(2) as pool:
        rows=list(pool.map(run,jobs))
    if ids:
        return
    _,leg,y=make(base)
    band=extremes()
    result=dict(scope='One stage. Drive 1.35 V peak. Average bridge. Full wet. Remove PA340, R609. R616 560 ohms. Thermal effects, core saturation, switching ripple and pedal overload excluded. Measure actual transfer and sign before relying on these values.',
                source=rm.NOM['deck_sha256'],verified_control=True,hardware_verified=False,
                method='Fit each assembly at 100 mV peak with the pedal connected through 100 ohms and 500 pF. Remove the virtual meter while trimming. Select two adverse ideal follower corners per frequency. Test each at the two gain limits. Measure the last of 18 cycles. No extrapolation outside the saved amplitude windows.',
                nominal_calibration_Vrms=y,fixed_ohm=rm.FIXED,nominal_trim_ohm=leg-rm.FIXED,
                adjustable_total_ohm=leg,ideal=band,travel=rm.travel(leg,band),
                extra_5pct=rm.travel(leg,band,.05),rows=rows)
    (rm.m.OUT/'return.json').write_text(json.dumps(result,allow_nan=False,indent=2)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),[int(k) for k in sys.argv[2:]])
