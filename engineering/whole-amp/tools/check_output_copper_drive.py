"""CB-362. Replay the low-line output stage with the three-tap candidate's copper."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

import check_preamp_winding_margin as baseline
from check_loaded_trip_response import attach
from check_output_shutdown import evaluate

SIM = baseline.SIM
SP = baseline.amp.sp
TONE = 1000.
STEP = 1 / (256*TONE)
NODES = ('speaker', 'ot_4', 'b_main', 'screen_limited', 'pi_p1', 'pi_p2', 'pi_g1', 'pi_g2', 'pi_k',
         'el34_ga', 'el34_gb', 'k_a', 'k_b', 'pa_w', 'pb_w', 'ot_pa', 'ot_pb', 'el34_sa', 'el34_sb',
         'grid_a_feed', 'grid_b_feed', 'tap_core', 'sec_high')


def phasor(v):
    return 2*np.fft.rfft(v)[100]/len(v)


def audio(v):
    harmonics = 2*np.abs(np.fft.rfft(v)[np.arange(1, 11)*100])/len(v)
    return dict(power_W=float(harmonics[0]**2/16),
                distortion_pct=float(100*np.linalg.norm(harmonics[1:])/harmonics[0]))


def measure(deck, end, step, rp, r4, r8, screen, *, winding_currents=False):
    SP.load(deck)
    SP.cmd('option itl4=300')
    extra=' i(va) i(vb) i(vt) v(bias_grid)' if winding_currents else ''
    SP.cmd('save '+' '.join(f'v({n})' for n in NODES)+extra)
    SP.cmd(f'tran {step} {end} {end-.202} {step}')
    t = np.asarray(SP.vector('time'))
    assert t.size > 2 and t[-1] >= end-1e-9 and t[0] <= end-.2
    grid = end + (np.arange(51200)/256 - 200)/TONE
    signals = {n: np.interp(grid, t, SP.vector(f'v({n})')) for n in NODES}
    guard={}
    if winding_currents:
        for name in ('va','vb','vt'):
            current=np.interp(grid[25600:],t,SP.vector(f'i({name})'))
            guard[name+'_rms_A']=float(np.sqrt(np.mean(current**2)))
        guard['bias_grid_mean_V']=float(np.interp(grid[25600:],t,SP.vector('v(bias_grid)')).mean())
    SP.cmd('destroy all')
    assert all(np.isfinite(v).all() for v in signals.values())
    before = audio(signals['speaker'][:25600])
    v = {k: a[25600:] for k, a in signals.items()}
    result = audio(v['speaker'])
    if guard:
        result['winding_and_bias']=guard
    result.update(prior_100ms=before, completed_s=float(t[-1]), max_step_s=step,
                  feedback_to_speaker_V_ratio=float(abs(phasor(v['ot_4'])/phasor(v['speaker']))),
                  rail_mean_V=float(v['b_main'].mean()))
    sides = []
    for side, pi in [('a','pi_p1'),('b','pi_p2')]:
        vg = v['el34_g'+side]-v['k_'+side]
        ip = (v['p'+side+'_w']-v['ot_p'+side])/rp
        ig2 = (v['screen_limited']-v['el34_s'+side])/screen
        ig = (v['grid_'+side+'_feed']-v['el34_g'+side])/1500
        sides.append(dict(valve='V5' if side=='a' else 'V6', inverter_plate_DC_V=float(v[pi].mean()),
                          inverter_plate_fundamental_Vpk=float(abs(phasor(v[pi]))),
                          Vgk_DC_V=float(vg.mean()), Vgk_range_V=[float(vg.min()),float(vg.max())],
                          Vgk_fundamental_Vpk=float(abs(phasor(vg))),
                          grid_terminal_peak_A=float(ig.max()), plate_mean_A=float(ip.mean()),
                          plate_rms_A=float(np.sqrt(np.mean(ip**2))),
                          plate_dissipation_W=float(np.mean(ip*(v['ot_p'+side]-v['k_'+side]))),
                          screen_dissipation_W=float(np.mean(ig2*(v['el34_s'+side]-v['k_'+side]))),
                          winding_loss_W=float(np.mean(ip**2)*rp)))
    ga = phasor(v['el34_ga']-v['k_a'])
    gb = phasor(v['el34_gb']-v['k_b'])
    result['grid_separation_deg'] = float(abs(np.angle(ga/gb,deg=True)))
    result['valves'] = sides
    # The upper secondary resistor spans only the 4-to-8 portion of the winding.
    result['secondary_copper_W'] = float(np.mean((v['tap_core']-v['ot_4'])**2)/r4
                                         + np.mean((v['sec_high']-v['speaker'])**2)/(r8-r4))
    return result


def replay_winding(original, mode, models, xml, probe):
    p = original['params']
    trial = (models[:2],xml,models[2],p['name'],p['selector_V'],p['line'],p['drive_mVpk'],False,None)
    diode = baseline.read_model(models[3])
    supply = partial(baseline.preamp_supply,diode=diode,screen_feeds=p['screen_feeds_ohm'],
                     monitor_supply='independent',preload_ohm=p['preload_ohm'])
    def capture(deck, end):
        assert sha256(deck.encode()).hexdigest() == original['deck_sha256']
        factor = 1. + .00393*60 if mode == 'hot_copper' else 1.
        rp, r4, r8 = 100., .1414213562373095, .2
        if mode != 'baseline':
            rp, r4, r8 = 146.5*factor/2, .225*factor, .259*factor
            for ref, value in [('RPA',rp),('RPB',rp),('RSLOW',r4),('RSHIGH',r8-r4)]:
                deck, n = re.subn(rf'(?m)^({ref} \S+ \S+) \S+$',rf'\g<1> {value:.15g}',deck)
                assert n == 1, ref
        return probe(deck, end, factor, rp, r4, r8)
    row = evaluate(trial, duration=p['end_s'], screen_resistance=1800,
                   extra_network=partial(attach,params=p,diode=diode,supply=supply),probe=capture)
    if 'unresolved' in row:
        raise ValueError(row['unresolved'])
    return row


def run_case(job, models, xml):
    original, mode = job
    p = original['params']
    def match_drive(deck, end, factor, rp, r4, r8):
        seed = p['drive_mVpk']
        drive = seed
        attempts = []
        # Match the speaker fundamental again whenever winding loss changes.
        for _ in range(5):
            applied, n = re.subn(r'(?m)^(Bsource PICKUP 0 V=)[^*]+', rf'\g<1>{drive/1000}', deck)
            assert n == 1
            result = measure(applied, end, STEP, rp, r4, r8, p['screen_feeds_ohm'][0])
            attempts.append(dict(drive_mVpk=drive, deck_sha256=sha256(applied.encode()).hexdigest(), **result))
            print(p['selector_V'], mode, round(drive,5), round(result['power_W'],4),
                  round(result['distortion_pct'],4), flush=True)
            if abs(result['power_W']-25.) < .025:
                break
            slope = 2.8
            if len(attempts)>1:
                prev = attempts[-2]
                observed = (result['power_W']-prev['power_W'])/(drive-prev['drive_mVpk'])
                if .3 < observed < 15:
                    slope = observed
            drive += (25.-result['power_W'])/slope
        return dict(original_CB354_deck_sha256=original['deck_sha256'], mode=mode, copper_factor=factor,
                    primary_per_half_ohm=rp, secondary_to_4_ohm=r4, secondary_to_8_ohm=r8,
                    attempts=attempts, matched=bool(abs(attempts[-1]['power_W']-25.) < .025))
    row = replay_winding(original, mode, models, xml, match_drive)
    return dict(mains_V=row['mains_V'], preload_ohm=p['preload_ohm'], **row['trace'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav199','us1m'):
        parser.add_argument(name)
    args = parser.parse_args()
    path = SIM/'preamp-winding-restart.json'
    rows = json.loads(path.read_text())['rows']
    limiting = [r for r in rows if r['params']['line'] == .9 and r['params']['preload_ohm'] == 96900]
    assert sorted(r['mains_V'] for r in limiting) == [108.,198.]
    jobs = [(r,mode) for r in limiting for mode in ('baseline','drawing_copper','hot_copper')]
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        models = tuple(vars(args).values())
        with ProcessPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(partial(run_case,models=models,xml=xml),jobs))
    data = dict(checkpoint='CB-362', hardware_verified=False, rows=results,
                source_sha256={path.name:sha256(path.read_bytes()).hexdigest()},
                scope='Fixed linear CB-354 magnetics, unchanged feedback and screen feeds. Change only winding '
                      'resistance to the CB-361 candidate values. Assume equal primary halves, and compare a '
                      '60 C copper rise. Refer to CB-361 for the separate small-signal response test. '
                      'Actual hot windings, tube currents, feedback stability, and saturation require measurements.')
    (SIM/'output-copper-drive.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
