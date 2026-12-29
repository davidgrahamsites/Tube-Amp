"""CB-505. Check one steady 198 V/50 Hz/8 Ω Mable playing condition."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np

import check_heater_array_rated_output as heaters
import check_hot_rated_protection as hot
import check_mable_playing_rating as rating
import check_mable_rated_speaker as matched
from check_output_copper_drive import audio
from return_pedal_reference import fixture_hash

SIM = matched.SIM
OUT = SIM / 'mable-hot-rated-speaker.json'
INPUTS = ('hot-rated-protection.json','preamp-winding-restart.json','heater-array-rated-output.json',
          'mable-rated-speaker.json','mable-filter-trial.json','winding-calibration.json','hot-bias-margin.json')
SCHEMA = 'CB-505.1'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def networks(files):
    hot_record, original, heater_record, *_ = [matched.read(SIM / name) for name in INPUTS]
    a, = [r['assessment'] for r in hot_record['rows'] if r['mains_V']==198]
    source, = [r for r in original['rows'] if r['mains_V']==198 and r['params']['preload_ohm']==96900]
    def assemble(raw, end, factor, rp, r4, r8):
        signed = hot.driven_deck(hot.candidate(raw,hot_record['winding']),a['input_mVpk'])
        assert sha256(signed.encode()).hexdigest() == a['deck_sha256']
        arm = heater_record['new_arm_ohm']
        assert abs(arm-100000/3) < 1e-8
        divided = heaters.with_array(signed,arm)
        pair = matched.networks(files, divided)
        case = pair['mable']
        metadata = {'source_reference':a,'assumed_hot_copper_factor':factor,
                    'OT_copper_ohm':{'primary_per_half':rp,'to_4ohm':r4,'to_8ohm':r8},
                    'winding_H':{'magnetizing':hot_record['winding']['lm_H'],'leakage':hot_record['winding']['leak_H']},
                    'output_winding_cap_pF':hot_record['winding']['cap_pF'],
                    'heater_arm_ohm':arm,'unmodified_hot_divider_deck_sha256':fixture_hash(divided),
                    'reference_with_common_changes_deck_sha256':fixture_hash(pair['reference']),
                    'mable_with_common_changes_deck_sha256':fixture_hash(case),
                    'unmodified_return_trim':matched.one_line(case,'Rloop_909 ')}
        return (case,metadata)
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([hot.baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(hot.baseline.amp.BOARD)],capture_output=True,check=True)
        return hot.replay_winding(source,'hot_copper',files[:4],xml,assemble)['trace']


def observe(deck,drive,start,end,steps):
    test = matched.warm_source(hot.driven_deck(deck, drive),start)
    nodes = tuple(dict.fromkeys(matched.NODES+matched.SLOW_NODES+rating.PROBES))
    t,w = matched.run_transient(test,nodes,end,steps,.405)
    windows = []
    for offset in (.3,.2,.1,0.):
        grid = end-offset+(np.arange(25600)/256-100)*.001
        samples = {n:np.interp(grid,t,arr) for n,arr in w.items()}
        pk = lambda arr:float(2*abs(np.fft.rfft(arr)[100])/len(arr))
        rms = lambda arr:float(np.sqrt(np.mean(arr**2)))
        window = {'end_s':end-offset,**audio(samples['speaker']),
                  'total_AC_W':float(np.var(samples['speaker']))/8,
                  'CT_rms_A':rms(samples['htct']/.1),
                  'HT_A_outer_rms_A':rms((samples['s_a']-samples['hv_a'])/25.637680930642087),
                  'HT_B_rms_A':rms((samples['s_b']-samples['hv_b'])/30.734346000000002),
                  'bias_tap_section_rms_A':rms((samples['s_t']-samples['bias_tap'])/5.096665069357915),
                  'fundamental_Vpk':{n:pk(samples[n]) for n in ('pickup','jack_tip','low','fx_return','pi_g1','speaker')},
                  'mean_V':{n:float(np.mean(samples[n])) for n in ('b_main','b_early','b_pre','href','bias_grid')}}
        windows.append(window)
    return {'input_mVpk':drive,'duration_s':end,'steps_per_period':steps,'deck_sha256':fixture_hash(test),
            'initial_slow_nodes_V':start,'final_slow_nodes_V':{n:float(w[n][-1]) for n in matched.SLOW_NODES},
            'last_four_100ms':windows,'steady_winding_sensor':rating.steady_winding_sensor(t,w,end)}


def cached_run(deck, drive, start, duration, steps, folder):
    identity = sha256(json.dumps([SCHEMA,fixture_hash(deck),drive,start,duration,steps],sort_keys=True).encode()).hexdigest()
    storage = folder/(identity+'.json')
    if storage.exists():
        record = matched.read(storage)
        assert record['identity'] == identity
        return record['result']
    print(f'Starting {drive:.8f} mVpk / {duration} s / {steps} steps',flush=True)
    result = observe(deck,drive,start,duration,steps)
    temp = storage.with_suffix('.partial')
    temp.write_text(json.dumps(dict(identity=identity,result=result),allow_nan=False))
    temp.replace(storage)
    print('Finished', drive, [(round(w['power_W'],6),round(w['distortion_pct'],6)) for w in result['last_four_100ms']],flush=True)
    return result

def main():
    from tempfile import gettempdir
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',nargs=5,help='SiC, US1G, BAV199, US1M, TLV9152')
    parser.add_argument('--cache',type=Path,default=Path(gettempdir())/'renegade-cb505')
    args = parser.parse_args()
    deck,meta = networks(tuple(args.models))
    signed_drive = meta['source_reference']['input_mVpk']
    archive = matched.read(SIM/'mable-rated-speaker.json')
    start = archive['warm_state_V']
    args.cache.mkdir(exist_ok=True,parents=True)
    fixed = cached_run(deck,signed_drive,start,.9,128,args.cache)
    runs = [fixed]
    last = fixed['last_four_100ms'][-1]
    # The independent CB-366 hot 21 kΩ points give the local curvature. Express the
    # measured new output and 25 W as equivalent old inputs, then apply their ratio.
    # This picks a test input; only the new waveform decides whether it works.
    curve, = [r['attempts'] for r in matched.read(SIM/'hot-bias-margin.json')['rows']
              if r['mains_V']==198 and r['trim_ohm']==21000]
    x = np.array([r['drive_mVpk'] for r in curve])
    y = np.array([r['power_W'] for r in curve])
    shape = np.polyfit(x-x[-1],y,2)
    def estimate(p):
        terms = shape.copy()
        terms[-1] -= p
        roots = [float(v.real)+x[-1] for v in np.roots(terms) if abs(v.imag)<1e-8]
        return min(roots, key=lambda value:abs(value-x[-1]))
    drive = float(signed_drive*estimate(25)/estimate(last['power_W']))
    seed = fixed['final_slow_nodes_V']
    fallback = signed_drive+(25-last['power_W'])/2.35
    with ProcessPoolExecutor(max_workers=3) as pool:
        checks = {kind:pool.submit(cached_run,deck,level,seed,.9,steps,args.cache)
                  for kind,level,steps in [('coarse',drive,128),('fine',drive,256),
                                           ('bracket',fallback,128)]}
        coarse, fine, bracket = [checks[key].result() for key in ('coarse','fine','bracket')]
    runs.extend((bracket,coarse,fine))
    for _ in range(2):
        end_power = fine['last_four_100ms'][-1]['power_W']
        observed = (abs(end_power-coarse['last_four_100ms'][-1]['power_W'])+
                    abs(end_power-fine['last_four_100ms'][-2]['power_W']))
        if abs(end_power-25)+observed <= .025:
            break
        coarse_power = coarse['last_four_100ms'][-1]['power_W']
        slope = (bracket['last_four_100ms'][-1]['power_W']-coarse_power)/(bracket['input_mVpk']-drive)
        if not .3 < slope < 15:
            raise ValueError(f'Unusable local drive slope {slope}')
        drive += (25-end_power)/slope
        bracket = coarse
        with ProcessPoolExecutor(max_workers=2) as pool:
            rows = [pool.submit(cached_run,deck,drive,seed,.9,n,args.cache) for n in (128,256)]
            coarse,fine = [r.result() for r in rows]
        runs.extend((coarse,fine))
    prior,last = fine['last_four_100ms'][-2:]
    coarse_last = coarse['last_four_100ms'][-1]
    error = abs(last['power_W']-25)+abs(last['power_W']-coarse_last['power_W'])+abs(last['power_W']-prior['power_W'])
    sense = fine['steady_winding_sensor']
    wind = coarse['steady_winding_sensor']
    slow_margin = min(sense['steady_slow_margin_A'], wind['steady_slow_margin_A'])
    fast_margin = min(sense['steady_fast_margin_A'], wind['steady_fast_margin_A'])
    levels = {'pickup_open_circuit_mVpk':drive, 'Bsource_r_ohm':20000, 'frequency_Hz':1000,
              'selector_V':220, 'mains_Vrms':198, 'mains_Hz':50, 'speaker_load_ohm':8,
              'normalled_J4_external_cable_pF':0, 'full_clean_volume':True,
              'calibrated_return_fixed_ohm':archive['calibration']['fixed_lower_leg_ohm'],
              'calibrated_return_trimmer_ohm':archive['calibration']['unadjusted_trimmer_ohm']}
    result = dict(checkpoint='CB-505',hardware_verified=False,conditions=levels,
        drive_selection={'first_measured_mVpk':signed_drive, 'fixed_input_result_W':fixed['last_four_100ms'][-1]['power_W'],
                         'historical_hot_input_and_power':[[float(a),float(b)] for a,b in zip(x,y)],
                         'target_formula':'mVtest = signed input × equivalent old input at 25 W / equivalent old input at the measured fixed-drive power; use the local root of the quadratic through the three CB-366 points. Verify the result at two time steps and use a direct secant correction only if needed.'},
        scope='One clean 198 Vrms/50 Hz case, 220 V selection, 8 Ω resistance, 1 kHz normalled Mable return. Hot 21 kΩ bias reference and the 24 × 100 kΩ divider are active. The signed 198 V reference used the legacy divider and return. Its full-power transformer model is distinct from the Mable effects winding. The historical two series 220 µF plate capacitors remain; the parallel 56 µF alternative and its startup controls require a different powered model. The bridge is averaged; the spring pickup input is zero.',
        source_sha256={name:digest(SIM/name) for name in INPUTS},
        factory_sha256={p.name:digest(p) for p in [Path(__file__),Path(matched.__file__),Path(rating.__file__),Path(hot.__file__),Path(heaters.__file__)]},
        vendor_file_sha256={s:digest(Path(p)) for s,p in zip(('SiC','US1G','BAV199','US1M','TLV9152'),args.models)},
        method='Use the archived settled drawing-copper rail values solely to seed the first hot run. Start subsequent input trials at the final 50 Hz rail phase of the first measured hot run. Each trial ramps the pickup anew over 4 ms. Measure four consecutive coherent 100 ms windows, and compare the final input at two time steps. Winding response includes two ADC phases and three heater offsets, with a periodic last 100 ms for the one-second monitor.',
        **meta,runs=runs,decision=dict(input_mVpk=drive,input_change_percent=100*(drive/signed_drive-1),
        fundamental_W=last['power_W'],distortion_pct=last['distortion_pct'],
        absolute_error_from_25_W=abs(last['power_W']-25), fine_minus_coarse_W=last['power_W']-coarse_last['power_W'],
        last_minus_previous_block_W=last['power_W']-prior['power_W'],
        THD_fine_minus_coarse_percentage_points=last['distortion_pct']-coarse_last['distortion_pct'],
        CT_rms_last_minus_previous_A=last['CT_rms_A']-prior['CT_rms_A'],observed_power_error_allowance_W=error,
        within_power_window_including_observed_changes=error<=.025,below_five_percent_THD=max(last['distortion_pct'],prior['distortion_pct'],coarse_last['distortion_pct'])<5,
        slow_limit_A=sense['slow_limit_A'],fast_limit_A=sense['fast_limit_A'],
        highest_steady_slow_A=sense['slow_limit_A']-slow_margin,
        highest_steady_fast_A=sense['fast_limit_A']-fast_margin,
        smallest_slow_margin_A=slow_margin,smallest_fast_margin_A=fast_margin,
        both_steady_winding_margins_positive=slow_margin>0 and fast_margin>0))
    OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(result['decision'],flush=True)


if __name__ == '__main__':
    main()
