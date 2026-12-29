"""Test the CB-304 screen regulator at the boundary between dropout and regulation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
import resource
import subprocess
import sys
from pathlib import Path

import numpy as np

from check_screen_feedback_loop import AVG_SHA, pass_deck
from check_screen_pass_circuit import RESULT, reference_model, sp

TRANS_SHA = 'f63dd83f66e2e56a7e68ddf3470cb38b5672dd90e018b2d37af793bea0e006ac'
LOADS = (.00123, .028, .083)
RAW_SAMPLE = (340, 350, 356, 365, 370, 375, 377, 378, 379, 380, 381, 382, 385, 400, 450, 490)


def nominal_deck(model, part, raw, load, vt=3.5, beta=30):
    additions = 'Cbase base 0 1u\nClocal cath nlocal 22n\nRlocal nlocal fb 2200\nCstray fb 0 12.5p'
    circuit = pass_deck(model, raw, load, vt, beta, None, 0, '100n', additions,
                        divider_scale=.1, output_esr=47, gate_stop=1000, emitter_ohm=100)
    return circuit.replace('Xref cath fb 0 ATL431LI_TRANS',
                           'Vrefbias cath cathpin 0\nXref cathpin fb 0 '+part)


def vector(name):
    return np.array(sp.vector(name), dtype=float)


def dc_sweep(model, part, load, rising):
    first, last, step = (340, 490, .5) if rising else (490, 340, -.5)
    sp.load(nominal_deck(model, part, first, load))
    sp.cmd('save v(raw) v(out) v(cath) v(fb) i(vrefbias) i(vraw)')
    sp.cmd(f'dc vraw {first} {last} {step}')
    raw, out, cath, bias, source = map(vector, ('v(raw)', 'v(out)', 'v(cath)', 'i(vrefbias)', 'i(vraw)'))
    order = np.argsort(raw)
    vals = np.column_stack([raw, out, cath, 1000*bias, -1000*source])[order]
    # The two models use different absolute reference offsets. Compare to each
    # model's own high-rail plateau, retaining the two absolute voltages.
    valid = (out >= 0) & (out <= raw+.001) & (cath > 0) & (cath <= 36) & (-source >= load)
    samples = [list(map(float, sample)) for sample in vals if np.isclose(sample[0], RAW_SAMPLE).any()]
    row = dict(part=part, load_A=load, rising=rising, completed=bool(abs(raw[-1]-last)<.0001),
               reached_raw_V=float(raw[-1]), points=len(raw), port_checks_failed=int(np.sum(~valid)),
               columns=['raw_V','out_V','cath_V','reference_mA','raw_mA'], samples=samples)
    if row['completed'] and len(raw) == 301:
        plateau = vals[-1,1]
        settled = (abs(vals[:,1]-plateau) <= .5) & (vals[:,3] >= 1.0)
        # Require the full remainder of the sweep to satisfy this condition.
        passed = np.flatnonzero(np.logical_and.accumulate(settled[::-1])[::-1])
        row.update(plateau_V=float(plateau), first_within_half_V_and_1mA=float(vals[passed[0],0]) if len(passed) else None)
    sp.cmd('destroy all')
    return row, vals


def transient(circuit, method, step_us, end_s, probes, windows, metrics):
    sp.load(circuit.replace('.options ', f'.options method={method} ', 1))
    sp.cmd('save '+' '.join(probes))
    sp.cmd(f'tran {step_us}u {end_s} 0 {step_us}u')
    t = vector('time')
    signals = [vector(probe) for probe in probes]
    result = dict(method=method, step_us=step_us, end_s=end_s, reached_s=float(t[-1]),
                  completed=bool(t[-1] >= end_s-1e-9), points=len(t),
                  last=dict(zip(probes, (float(v[-1]) for v in signals))))
    result['windows'] = {}
    for label, (start, stop) in windows.items():
        if t[-1] < stop-1e-9:
            continue
        x = np.linspace(start, stop, 401)
        # Interpolate to a uniform time grid for means, use solver extrema too.
        interval = (t>start) & (t<stop)
        stats = {}
        for i, key in metrics:
            values = np.interp(x,t,signals[i])
            peak = np.concatenate((values,signals[i][interval]))
            stats[key] = dict(mean=float(np.trapezoid(values,x)/(stop-start)),
                              minimum=float(peak.min()), maximum=float(peak.max()))
        result['windows'][label] = stats
    if not result['completed']:
        result['detail'] = next((s for s in reversed(sp.logs) if 'Timestep too small' in s), 'trace ended early')
    sp.cmd('destroy all')
    return result


def reference_control(model, method, step):
    ct = ('Bare TL431LI reference sweep\n.options reltol=1e-5 abstol=1e-11 vntol=1e-7\n'
          'Vfeed supply 0 12\nRfeed supply k 3.3k\n'
          'Vdrive ref 0 PWL(0 2.40 .002 2.40 .007 2.55 .012 2.55 .017 2.40 .022 2.40)\n'
          'Xref k ref 0 TL431LI_TRANS\n'+model+'\n.end')
    return transient(ct, method, step, .022, ('v(ref)','v(k)','i(vfeed)'),
                     {'low':(.001,.002), 'high':(.010,.012), 'low_again':(.020,.022)}, ((1,'cath_V'),))


def line_transition(model, method, step, load):
    raw = 'PWL(0 356 .002 356 .007 471.4 .015 471.4 .020 356 .030 356)'
    probes = ('v(raw)','v(out)','v(fb)','v(cath)','i(vrefbias)')
    r=transient(nominal_deck(model, 'TL431LI_TRANS', raw, load), method, step, .03, probes,
                {'low':(.001,.002),'high':(.013,.015),'low_again':(.028,.030)},
                ((1,'out_V'),(3,'cath_V'),(4,'reference_A')))
    return dict(load_A=load,**r)


def measure(job, trans_path, avg_path):
    mode, part, load, method, step = job
    avg = part == 'TL431LI_AVG'
    model = reference_model(avg_path if avg else trans_path, AVG_SHA if avg else TRANS_SHA)
    if mode == 'reference':
        return reference_control(model,method,step)
    if mode == 'ramp':
        return line_transition(model,method,step,load)
    up,u=dc_sweep(model,part,load,True)
    down,d=dc_sweep(model,part,load,False)
    maxdiff=None
    if len(u)==len(d) and np.allclose(u[:,0],d[:,0]):
        maxdiff=float(np.max(abs(u[:,1]-d[:,1])))
    return dict(rising=up,falling=down,max_direction_difference_V=maxdiff)


def bounded(job, args):
    # Discontinuous PSpice branches can consume unlimited Newton iterations.
    # Keep each comparison independent, including a solver that never finishes.
    command=[sys.executable,__file__,str(args.transient_model),str(args.average_model),'--one',json.dumps(job)]
    try:
        proc=subprocess.run(command,capture_output=True,text=True,timeout=150)
    except subprocess.TimeoutExpired:
        record=dict(completed=False,reason='150 s wall-time limit')
    else:
        if proc.returncode==0:
            record=json.loads(proc.stdout)
        elif proc.returncode in (-24,-9):
            record=dict(completed=False,reason='40 s solver CPU limit')
        else:
            raise RuntimeError(proc.stderr[-1500:] or str(proc.returncode))
    print(job,record.get('completed',True),record.get('reached_s',record.get('reason','')),flush=True)
    return {'test':job[0],'part':job[1],'load_A':job[2],'method':job[3],'step_us':job[4],**record}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('transient_model',type=Path)
    p.add_argument('average_model',type=Path)
    p.add_argument('--one')
    args=p.parse_args()
    if args.one:
        resource.setrlimit(resource.RLIMIT_CPU,(40,44))
        print(json.dumps(measure(json.loads(args.one),args.transient_model,args.average_model),allow_nan=False))
        sys.exit(0)
    part='TL431LI_TRANS'
    methods=(('gear',2.),('gear',.5),('trap',.5))
    jobs=[('dc',m,load,None,None) for m in ('TL431LI_AVG',part) for load in LOADS]
    jobs += [('reference',part,None,method,step) for method,step in methods]
    jobs += [('ramp',part,load,method,step) for load in LOADS for method,step in methods]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(bounded,args=args),jobs))
    RESULT.with_name('screen-dropout-transition.json').write_text(json.dumps(dict(
        checkpoint='CB-306',hardware_verified=False,reference='TL431LI',transient_model_sha256=TRANS_SHA,
        average_model_sha256=AVG_SHA,temperature_C=27,nominal_vt_V=3.5,nominal_beta=30,
        bare_reference=[r for r in rows if r['test']=='reference'],dc=[r for r in rows if r['test']=='dc'],
        ramps=[r for r in rows if r['test']=='ramp']),indent=2,allow_nan=False)+'\n')
