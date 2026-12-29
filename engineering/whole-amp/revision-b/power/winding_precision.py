"""Compare tighter current measurement with the existing shunt and the same trip settings."""
import json
from pathlib import Path
import sys
import numpy as np
import winding_budget as b
import winding_energy as energy
from winding_monitor import monitor,read,s,SLOW,FAST
from winding_capture import d,sha

GAIN=[.020,.019,.018,.0175,.015,.010]
OFFSETS=[100,75,50,25,10,0]


def check(line,step):
    return d.E/f'winding-energy-{line}-{step}.json'


def permitted_gain(c):
    # Post-assembly. The initial resistance is measured during calibration.
    gain=c['fitted_channel_gain_interval']['existing']
    assert abs(gain[1]-1.015*(1.+35e-6*75)*1.002)<1e-12
    assert c['selected']['threshold_A']==SLOW and s.FAST_A==FAST
    return gain[1]-1


def allocation(error):
    tcr=35e-6*75
    fixed=.002
    drift=(1+error)/((1+tcr)*(1+fixed))-1
    assert (1-drift)*(1-tcr)*(1-fixed)>=1-error-1e-12
    return dict(total_gain=error,drift_abs=drift,drift_ohm=drift*.1,
                covers_existing_aging_trial=drift>=.015)


def evaluate(root,line,steps):
    src=check(line,steps)
    if not src.is_file():energy.study(root,line,steps)
    z=read(src)
    meta,x,_,receipt=energy.signals(root,line,steps)
    assert z['capture']==receipt and all(z[k]==v for k,v in meta.items())
    cfg=read(monitor.CAL)
    g=permitted_gain(cfg)
    t=x['time']
    grid=np.arange(round(d.END/s.STEP)+1)*s.STEP
    samples=s.adc_samples(grid,np.interp(grid,t,x['htct']),np.interp(grid,t,x['heater'])/12)
    chart,worst=b.build(samples)
    prior=z['detector']['stats']['high_slow']
    same=chart.maxima(.020,.0001,0.)
    assert abs(same['first_A']-prior['first_A'])<1e-11 and abs(same['second_A']-prior['second_A'])<1e-11
    assert same['trigger_groups']==prior['timings']
    bounds={str(u):chart.critical_gain(u*1e-6) for u in OFFSETS}
    curves=[]
    for gain in sorted(set(GAIN+[g]),reverse=True):
        for off in OFFSETS:
            row=dict(gain=gain,offset_uV=off)
            for name,span in [('cold',-b.SPREAD),('seed',0.),('hot',b.SPREAD)]:
                row[name]=chart.maxima(gain,off*1.e-6,span)
            assert row['cold']['second_A']<=row['seed']['second_A']<=row['hot']['second_A']
            curves.append(row)
    paths=[src,monitor.CAL,Path(__file__),Path(b.__file__),Path(energy.__file__)]
    out=dict(line_V=line,steps=steps,native_change=False,hardware_verified=False,fixture=meta['fixture'],
        source={p.name:sha(p) for p in paths},slow_A=SLOW,fast_A=FAST,start_spread_A=b.SPREAD,
        reproduced_high=same,max_square_error_A2=worst,WSK_high=g,critical_gain=bounds,
        allowances=[allocation(e) for e in GAIN],cases=curves,
        method='Use both ADC phases, three reference shifts, each arm and all 25600 updates. Apply the positive gain and offset budget before squaring. Add the opening variation to RMS, then square. Hold 275 mA and 450 mA unchanged. The tighter bounds are sensitivities and do not qualify a calibration or remove an intended trip.')
    f=d.E/f'winding-precision-{line}-{steps}.json'
    f.write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
    print('winding_precision.py',line,steps,bounds['100'],bounds['0'],worst,flush=True)


if __name__=='__main__':
    for item in sys.argv[2:]:evaluate(Path(sys.argv[1]),*map(int,item.split(':')))
