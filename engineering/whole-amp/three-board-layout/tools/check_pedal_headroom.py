"""Sweep external pedal amplitude through the existing hot PA/loaded receiver model."""
import argparse
from hashlib import sha256
import json
from multiprocessing import get_context
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

MODULE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE.parent/'effects-loop/common-buffer/tools'))
from centered_gain import PAIR, PARTS
from isolation_trade import RESISTANCE
from output_resistor_heat import deck
from receiver_tolerances import gain
from sic_shunt import MODEL_SHA
from vendor_bridge import DIODE_SHA
from winding_centering import original, specification


def spectrum(wave, phase):
    harmonics = [abs(2*np.mean(wave*np.exp(-1j*n*phase))) for n in range(1,11)]
    return dict(fundamental_Vpk=float(harmonics[0]), thd_pct=float(100*np.linalg.norm(harmonics[1:])/harmonics[0]),
                min_V=float(wave.min()), max_V=float(wave.max()))


def measure(job, *, feedback_cap=None):
    sic, diode, hz, amplitude, rail = job
    with patch.object(original,'SPEC',specification(PAIR)):
        netlist = deck(sic,diode,RESISTANCE,PARTS[3],PARTS[2],'loaded',rail,hz,input_caps=PARTS[:2])
    voltage = f'VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 {hz})'
    assert netlist.splitlines().count(voltage) == 1
    assert '.temp 85' in netlist.splitlines()
    fixture = f'VINPUT pedal 0 dc 0 ac 1 SIN(0 {amplitude} {hz})\nRpedal pedal tip 100\nRpull tip 0 1meg\nRstop tip input6 1k\nClead tip 0 500p'
    netlist = netlist.replace(voltage,fixture)
    if feedback_cap is not None:
        assert netlist.splitlines().count('CG cg 0 47u') == 1
        # Keep connection cg-to-ground. Allow one ESR and a positive-voltage leakage load.
        capacitance, esr, rated_current_uA, leak_model = feedback_cap
        assert capacitance > 0 and esr >= 0 and rated_current_uA >= 0
        node = 'cg_int' if esr else 'cg'
        parts = [f'CG {node} 0 {capacitance}u']
        if esr:
            parts.append(f'RCG_ESR cg {node} {esr}')
        if rated_current_uA:
            if leak_model == 'resistance':
                parts.append(f'RCG_LEAK {node} 0 {400e6/rated_current_uA}')
            elif leak_model == 'current':
                parts.append(f'BCG_LEAK {node} 0 I={rated_current_uA}u*tanh(v({node})/5)')
            else:
                raise ValueError(leak_model)
        netlist = netlist.replace('CG cg 0 47u', '\n'.join(parts))
    nodes = ('v(input6)','v(low)','v(preout)','v(fx_return)','v(coupling)','i(vchip)','i(vhv8)')
    probe = ('v(cg)',) if feedback_cap is not None else ()
    stop = 24/hz
    attempts = []
    for method,intervals in [('trap',225),('gear',400),('trap',320),('trap',640)]:
        selected = netlist.replace('.options method=trap maxord=2',f'.options method={method} maxord=2')
        gain.sp.load(selected)
        gain.sp.cmd('op')
        gain.sp.cmd('save '+' '.join(nodes+probe))
        step = 1/(hz*intervals)
        gain.sp.cmd(f'tran {step} {stop} 0 {step}')
        time = gain.sp.vector('time')
        attempts.append(dict(method=method,intervals_per_cycle=intervals,completed_cycles=float(time[-1]*hz)))
        if time[-1] >= stop*(1-1e-6):
            break
        gain.sp.cmd('destroy all')
    else:
        return dict(hz=hz,pedal_Vpk=amplitude,rail_V=rail,complete=False,solver_attempts=attempts)

    grid = np.linspace(stop-8/hz,stop,4096,endpoint=False)
    vin,low,pa,dry,coupling,io,irail = [np.interp(grid,time,gain.sp.vector(n)) for n in nodes]
    phase = 2*np.pi*hz*grid
    result = dict(complete=True,hz=hz, pedal_Vpk=amplitude, rail_V=rail,
                  input=spectrum(vin,phase), low=spectrum(low,phase), pa=spectrum(pa,phase), dry=spectrum(dry,phase),
                  bank_W=float(np.mean((pa-coupling)**2)/RESISTANCE),
                  pa_W=float(np.mean(rail*irail-pa*io)), solver_attempts=attempts, deck_sha256=sha256(selected.encode()).hexdigest())
    if probe:
        cg = np.interp(grid, time, gain.sp.vector(probe[0]))
        result['feedback_cap'] = dict(cap_uF=capacitance, esr_ohm=esr,
                                      rated_leak_uA=rated_current_uA, leak_model=leak_model,
                                      terminal_min_V=float(cg.min()), terminal_max_V=float(cg.max()),
                                      PA_output_mean_V=float(pa.mean()))
    gain.sp.cmd('destroy all')
    return result


def run(sic,diode):
    assert sha256(Path(sic).read_bytes()).hexdigest() == MODEL_SHA
    assert sha256(Path(diode).read_bytes()).hexdigest() == DIODE_SHA
    jobs = [(sic,diode,hz,v,rail) for rail in (300,310,320) for hz in (1000,20000) for v in (1,1.35,1.6,2,3)]
    with get_context('spawn').Pool(4,maxtasksperchild=1) as pool:
        rows = pool.map(measure,jobs,chunksize=1)
    for row in rows:
        if not row['complete']:
            continue
        if row['pedal_Vpk']==1:
            assert 4.75 < row['low']['fundamental_Vpk'] < 4.86 and row['dry']['thd_pct'] < 1,row
        if row['pedal_Vpk']==3:
            assert row['dry']['thd_pct'] > 5,row
    assert all(row['complete'] for row in rows if row['pedal_Vpk'] <= 1.35)
    result = dict(checkpoint='CB-130',completed_cases=sum(row['complete'] for row in rows),requested_cases=len(rows), temperature_degC=85, harness_pf=500, source_ohm=100,
                  scope='Stiff PA rail, retained protected and loaded receiver model, nominal return passives. Steady sine overload. Controlled pedal source replaces the normal send. Does not model the external pedal, clipping recovery after unplugging, unpowered injection, or a physical amplifier.',
                  sic_sha256=MODEL_SHA,diode_sha256=DIODE_SHA,rows=rows)
    (MODULE/'review/pedal-headroom.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic_model')
    parser.add_argument('bridge_diode_model')
    args=parser.parse_args()
    run(args.sic_model,args.bridge_diode_model)
