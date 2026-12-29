"""Resolve repeated-overload copper energy by winding. Never infer rise without thermal data."""
from pathlib import Path
import json
import sys
import numpy as np
import winding_capture as capture
import winding_math as term
import winding_monitor as monitor
from winding_capture import d,sha,read

SEGMENTS=('Rt','Ra','Rb','Rh','Rprimary','Rctsense')
INTERVALS={'initial':(.2,.3),'overload_1':(.3,.4),'recovery_1':(.4,.7),
           'overload_2':(.7,.8),'recovery_2':(.8,1.1),'repeated':(.3,1.1)}


def signals(root,line,steps):
    f=capture.path(root,line,steps)
    _,meta=capture.fixture(root,line,steps)
    with np.load(f,allow_pickle=False) as z:
        assert json.loads(str(z['meta']))==meta
        x={key:z[key] for key in z.files if key!='meta'}
    e=capture.audit(x,meta)
    assert max(e.values())<1.e-6
    r=meta['ohms']
    assert set(r)==set(SEGMENTS)
    currents={k:(x[v] if v else (x[a]-x.get(b,0.))/r[k]) for k,(a,b,v) in capture.WINDINGS.items()}
    return meta,x,currents,dict(cache_sha256=sha(f),errors_A=e,samples=len(x['time']))


def losses(t,c,r):
    rows={}
    bias=c['Rt']-c['Ra']
    for name,(a,b) in INTERVALS.items():
        d={k:term.exposure(t,z,a,b,r[k]) for k,z in c.items()}
        power=sum(d[k]['W']for k in ('Rt','Ra','Rb'))
        proxy=d['Rctsense']['rms_A']**2*r['Rb']
        # Independent identity. Vt = Va + Ibias. Vt + Vb = -Ict.
        thermal=d['Rt']['rms_A']**2*r['Rb']+d['Rb']['W']
        diff=d['Ra']['W']-d['Rt']['rms_A']**2*r['Ra']
        assert abs(thermal+diff-power)<1e-10
        rows[name]=dict(segments=d,bias_tap_rms_A=term.exposure(t,bias,a,b,1.)['rms_A'],
            HV_W=power,HV_J=power*(b-a),CT_full_arm_W=proxy,CT_minus_HV_W=proxy-power,
            CT_overlap_W=proxy-thermal,series_tap_correction_W=diff,
            specified_copper_W=power+d['Rh']['W']+d['Rprimary']['W'])
    for k in SEGMENTS:
        parts=sum(rows[key]['segments'][k]['J'] for key in ('overload_1','recovery_1','overload_2','recovery_2'))
        assert abs(parts-rows['repeated']['segments'][k]['J'])<1.e-9
    return rows


def study(root,line,steps):
    meta,x,c,receipt=signals(root,line,steps)
    t=x['time']
    parts=losses(t,c,meta['ohms'])
    axis=np.linspace(.3,1.1,801)
    details={}
    traces={}
    for k in ('Rt','Ra','Rb'):
        traces[k]=dict(slow=term.weighted(t,c[k],.3,1.1),fast=term.period(t,c[k],.3,1.1,meta['line_hz']))
        row={}
        for name,(stamp,wave) in traces[k].items():
            row[name]=dict(first=term.peak(stamp,wave,.3,.7),second=term.peak(stamp,wave,.7,1.1),
                 peak_A=float(wave.max()),end_A=float(wave[-1]))
            if name=='slow':row['history_A']=np.interp(axis,stamp,wave).round(9).tolist()
        details[k]=row
    original=read(d.output(line,128))['detector']
    observed=monitor.assess(t,x,meta,traces,original,axis)
    q=observed['stats']
    print('winding_energy.py',line,steps,receipt['samples'],parts['repeated']['HV_W'],
        [details[k]['slow']['peak_A'] for k in traces],q['high_slow'],q['high_fast'],flush=True)
    deps=[Path(__file__),Path(term.__file__),Path(monitor.__file__)]
    report=dict(**meta,calculation_sha256={p.name:sha(p) for p in deps},capture=receipt,intervals=parts,
       arms=details,history_start_s=.3,history_increment_s=.001,detector=observed,
       method='Uninterrupted circuit. Exact integral of piecewise linear current squared. One-second state starts at each last 100 ms mean square before the first overload. Physical one-cycle peaks use the sample knots plus shifted knots. Compare the unchanged ADC and calibration to the simulated currents. Fixed winding resistances. No transformer thermal time constant, hot-spot factor, contact temperature, core loss, bench evidence or trip action.')
    target=d.E/f'winding-energy-{line}-{steps}.json'
    tmp=target.with_suffix('.writing')
    tmp.write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    tmp.replace(target)


if __name__=='__main__':
    for arg in sys.argv[2:]:study(Path(sys.argv[1]),*map(int,arg.split(':')))
