"""Test collector compensation of the screen regulator under line and load steps."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path

import numpy as np
from check_screen_pass_circuit import RESULT as BASE_RESULT, MODEL_SHA, deck, reference_model, sp


def compensated(circuit, cap, series, output_cap):
    original = 'Ccomp cath fb 2.2n'
    assert circuit.count(original) == 1 and circuit.count('Cout out 0 100n') == 1
    branch = f'Rcomp comp fb {series}' if series else 'Vprobe comp fb 0'
    network = f'Ccomp col comp {cap}\n'+branch if cap is not None else ''
    return circuit.replace(original,network).replace(
        'Cout out 0 100n',f'Cout out 0 {output_cap}')


def test(job, model):
    mode, vt, beta, cap, series, output_cap, method, step_us = job
    load = 'PWL(0 .00123 .002 .00123 .00201 .083 .012 .083 .01201 .00123 .030 .00123)'
    supply = '471.4'
    if mode == 'line':
        supply = 'PWL(0 356 .002 356 .007 471.4 .015 471.4 .020 356 .030 356)'
        load = '.028'
    circuit=compensated(deck(model,supply,load,vt,beta),cap,series,output_cap)
    circuit=circuit.replace('.options reltol=',f'.options method={method} reltol=')
    sp.load(circuit)
    probes = 'v(raw) v(out) v(cath) v(col) v(gp) v(src) v(comp) v(fb)'
    sp.cmd('save '+probes+(' i(vprobe)' if not series else ''))
    sp.cmd(f'tran {step_us}u .03 0 {step_us}u')
    t=np.array(sp.vector('time'))
    if t[-1] < .029999:
        detail = next((s for s in reversed(sp.logs) if 'Timestep too small' in s), 'Incomplete record')
        sp.cmd('destroy all')
        return dict(mode=mode,vt_V=vt,beta=beta,comp_F=cap,series_ohm=series,out_F=output_cap,
                    method=method,step_us=step_us,stopped_s=float(t[-1]),unresolved=detail)
    def v(n): return np.array(sp.vector('v('+n+')'))
    out=v('out')
    settled=out[t>=.029]
    held=out[(t>=.010)&(t<=.0119)]
    result=dict(mode=mode,vt_V=vt,beta=beta,comp_F=cap,series_ohm=series,out_F=output_cap,
        method=method,step_us=step_us,minimum_V=float(min(out)),maximum_V=float(max(out)),
        end_pp_V=float(np.ptp(settled)),end_mean_V=float(np.mean(settled)),
        high_plateau_pp_V=float(np.ptp(held)),high_plateau_mean_V=float(np.mean(held)),
        max_comp_voltage_V=float(max(abs(v('col')-v('comp')))),
        max_series_current_A=(float(max(abs(v('comp')-v('fb')))/series) if series
                              else float(max(abs(np.array(sp.vector('i(vprobe)')))))),
        max_abs_Vgs=float(max(abs(v('gp')-v('src')))))
    sp.cmd('destroy all')
    return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    model=reference_model(parser.parse_args().model)
    # Include both a high-side gain corner and an input-voltage transition at each corner.
    jobs=[(mode,vt,beta,'2.2n',0,'100n','gear',2) for mode,vt,beta in
          product(('load','line'),(2.5,4.5),(10,80))]
    jobs.extend([('load',3.5,30,'2.2n',0,'100n',method,step) for method,step in
                 [('gear',2),('gear',.5),('trap',.5)]])
    jobs.extend([('load',3.5,30,'470p',1000,'100n','gear',2),
                 ('load',3.5,30,'2.2n',33000,'1u','gear',2)])
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(test,model=model),jobs))
    BASE_RESULT.with_name('screen-compensation.json').write_text(json.dumps(
        dict(checkpoint='CB-298',hardware_verified=False,reference_sha256=MODEL_SHA,rows=rows),
        indent=2)+'\n')
