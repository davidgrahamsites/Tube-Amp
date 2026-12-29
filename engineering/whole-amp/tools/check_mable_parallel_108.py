"""CB-507. Test rated clean playing at 108 V / 60 Hz with the running Mable supply."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

import check_heater_array_rated_output as heater
import check_hot_rated_protection as hot
import check_mable_parallel_rating as parallel
import check_mable_rated_speaker as amp
import check_winding_sensor_margin as sensor
from return_pedal_reference import fixture_hash


SIM = amp.SIM
OUTPUT = SIM / 'mable-parallel-108-rating.json'
HZ = 60
REFERENCE = SIM / 'heater-array-rated-output.json'


def decks(files):
    previous = amp.read(REFERENCE)
    original = previous['source_reference']
    trial = previous['array_runs'][-1]['assessment']
    assert (trial['selector_V'], trial['mains_V'], trial['Hz']) == (120, 108, HZ)
    source, = (r for r in amp.read(SIM/'preamp-winding-restart.json')['rows']
               if r['mains_V'] == 108 and r['params']['preload_ohm'] == 96900)
    def assemble(raw, end, factor, rp, r4, r8):
        case = hot.candidate(raw, amp.read(SIM/'hot-rated-protection.json')['winding'])
        signed = hot.driven_deck(case, original['input_mVpk'])
        assert sha256(signed.encode()).hexdigest() == original['deck_sha256']
        divided = hot.driven_deck(heater.with_array(case, previous['new_arm_ohm']), trial['input_mVpk'])
        assert sha256(divided.encode()).hexdigest() == trial['deck_sha256']
        installed = parallel.install_parallel_supply(amp.networks(files, divided)['mable'])
        return divided, installed
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([hot.baseline.amp.loop.CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml',
                        '-o', xml, str(hot.baseline.amp.BOARD)], check=True, capture_output=True)
        return hot.replay_winding(source, 'hot_copper', files[:4], xml, assemble)['trace']


def seed_for(divided, cache):
    path = cache/(fixture_hash(divided)+'-warm.json')
    if not path.exists():
        print('Preparing 108 V / 60 Hz rails at 276 complete mains periods', flush=True)
        path.write_text(json.dumps(amp.warm_rails(divided), allow_nan=False))
    return amp.read(path)


def winding_sensor(t, waves, end):
    """Read consecutive 100 ms blocks with the same ADC and the true 60 Hz fast window."""
    calibration = amp.read(SIM/'winding-calibration.json')
    grid = np.arange(round(.4/sensor.STEP)+1)*sensor.STEP
    if t[0] > end-.4+1e-8 or t[-1] < end-1e-8:
        raise ValueError('The ADC needs four full playing blocks')
    shunt, heater_v = (np.interp(grid+end-.4, t, waves[name]) for name in ('htct','heater'))
    offset = (sensor.OFFSET_V+sensor.ADC_FS/(2*(2**23-1)))/sensor.SHUNT
    rows = []
    block = round(.1*sensor.RATE)
    for phase, (times, volts, reference) in enumerate(sensor.adc_samples(grid, shunt, heater_v/12)):
        high = abs(volts)/sensor.SHUNT*(1+sensor.GAIN_ERROR)+offset
        for position in ('previous','final'):
            # The archive's steady detector uses the last physical 100 ms for
            # the one-second equilibrium. Pad only early history in the prior
            # block, before applying heater skew, to preserve identical ends.
            def block_ending(data):
                return np.r_[data[:block],data[:-block]] if position=='previous' else data
            volts_high = block_ending(high)
            heater_ref = block_ending(reference)
            for skew in (-sensor.PHASE_SKEW, 0., sensor.PHASE_SKEW):
                positive = np.interp(times-skew, times, heater_ref) >= 0
                _, fast, _, slow = sensor.detectors((volts_high*positive,volts_high*~positive),times,HZ,True)
                rows.append({'block':position,'adc_phase':phase,'heater_skew_us':round(1e6*skew),
                             'slow_A':calibration['high_scale']*float(slow[-block:].max()),
                             'fast_A':calibration['high_scale']*float(fast[-block:].max())})
    return {'slow_limit_A':calibration['selected']['threshold_A'],'fast_limit_A':sensor.FAST_A,
            'phase_cases':rows, **{position:{key:max(r[key] for r in rows if r['block']==position)
                                             for key in ('slow_A','fast_A')}
                                   for position in ('previous','final')}}


def observe(deck, drive, seed, end, steps, cache):
    key = sha256(json.dumps(['CB507.1', fixture_hash(deck),drive,seed,end,steps,HZ],
                            sort_keys=True).encode()).hexdigest()
    path = cache/(key+'.json')
    if not path.exists():
        print(f'Running {drive:.8f} mV peak at {steps} steps/cycle for {end} s', flush=True)
        run = parallel.evolve(deck,drive,seed,end,steps,winding_sensor=winding_sensor)
        atomic = path.with_suffix('.partial')
        atomic.write_text(json.dumps(run, allow_nan=False))
        atomic.replace(path)
    run = amp.read(path)
    w = run['last_four_100ms'][-1]
    print(f"Completed {drive:.8f} mV / {steps}: {w['power_W']:.7f} W, {w['distortion_pct']:.6f}% THD, "
          f"{1e3*run['steady_winding_sensor']['final']['slow_A']:.6f} mA", flush=True)
    return run


def comparison(coarse,fine):
    last, previous = fine['last_four_100ms'][-1],fine['last_four_100ms'][-2]
    rough = coarse['last_four_100ms'][-1]
    power = last['power_W']
    dstep, dblock = power-rough['power_W'], power-previous['power_W']
    error = abs(25-power)+abs(dstep)+abs(dblock)
    result = {'drive_mVpk':fine['input_mVpk'],'fundamental_W':power,'total_AC_W':last['total_AC_W'],
              'THD_H2_to_H10_pct':last['distortion_pct'],'power_window_W':.025,
              'step_difference_W':dstep,'last_block_difference_W':dblock,
              'observed_error_and_drift_sum_W':error,'speaker_power_with_observed_changes_pass':error<.025,
              'speaker_distortion_pass':max(w['distortion_pct'] for r in (coarse,fine)
                                            for w in r['last_four_100ms'][-2:])<5}
    for name in ('slow','fast'):
        key = name+'_A'
        check = fine['steady_winding_sensor']
        final = check['final'][key]
        rough = coarse['steady_winding_sensor']['final'][key]
        drift = final-check['previous'][key]
        top = max(r['steady_winding_sensor'][p][key] for r in (coarse,fine) for p in ('final','previous'))
        limit = check[name+'_limit_A']
        headroom = limit-top
        result[name] = {'greatest_of_last_two_blocks_and_steps_A':top,'threshold_A':limit,
                        'raw_margin_A':headroom,'fine_minus_coarse_A':final-rough,
                        'last_minus_previous_block_A':drift,'margin_less_observed_changes_A':
                        headroom-abs(final-rough)-abs(drift)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',nargs=5,help='SiC, US1G, BAV199, US1M, TLV9152 model paths')
    parser.add_argument('--cache',type=Path,default=Path('/tmp/renegade-cb507'))
    args = parser.parse_args()
    args.cache.mkdir(parents=True,exist_ok=True)
    base,deck = decks(tuple(args.models))
    seed = seed_for(base,args.cache)
    saved = amp.read(REFERENCE)
    previous = [r['assessment'] for r in saved['array_runs']]
    initial = previous[-1]
    slope = (initial['power_W']-previous[0]['power_W'])/(initial['input_mVpk']-previous[0]['input_mVpk'])
    assert 0.5<slope<8 and int(.9*HZ)==54
    # A starting estimate, taken from the nearby signed array and Mable runs.
    # Only the pickup amplitude changes when matching the final rated point.
    drive = 8.79
    runs = []
    with ProcessPoolExecutor(max_workers=2) as pool:
        for attempt in range(3):
            pending = [pool.submit(observe,deck,drive,seed,.9,n,args.cache) for n in (128,256)]
            coarse,fine = (job.result() for job in pending)
            runs.extend([coarse,fine])
            decision = comparison(coarse,fine)
            if decision['speaker_power_with_observed_changes_pass']:
                break
            if attempt:
                older = runs[-3]
                slope = (decision['fundamental_W']-older['last_four_100ms'][-1]['power_W'])/(drive-older['input_mVpk'])
                if not .5<slope<8:
                    raise ValueError('Check the local speaker power slope and the settling record')
            seed = fine['final_slow_nodes_V']
            drive += (25-decision['fundamental_W'])/slope
    bounds = [REFERENCE, SIM/'hot-rated-protection.json', SIM/'preamp-winding-restart.json',
              amp.FILTER, SIM/'winding-calibration.json', SIM/'parallel-reservoir-start.json',
              SIM/'preamp-start-pass.json', parallel.regulator.HD/'series-contract.json']
    source_files = [Path(x.__file__) for x in (heater,hot,amp,parallel,sensor,parallel.regulator)]
    readings = fine['last_four_100ms'][-1]
    bank = readings['bank_and_pass']
    report = {
        'checkpoint':'CB-507','hardware_verified':False,
        'question':'At the 108 V mains condition with the smallest earlier winding margin, can the warm amp deliver 25 W into 8 ohms and stay below both winding trips?',
        'configuration':{'line_and_selector_V':[108,120],'line_Hz':HZ,'tone_Hz':1000,'load_ohm':8,
                         'line_source':amp.one_line(deck,'Vline '),'bias_trim_card':amp.one_line(deck,'Rtrim '),
                         'feedback_tap_ohm':4,'hot_copper_factor':1.2358,'reference_arm_ohm':saved['new_arm_ohm'],
                         'divider':'24 intact 100 kohm resistors and no intentional capacitors.',
                         'return':'Clean pickup, internal effects return, loaded dry and spring circuits. CB-495 single-stage filter, 20 dB bridge and winding model. Fixed 4.99 kohm plus 2861.109 ohm calibrated trim.',
                         'fixed_return_gain_leg_card':amp.one_line(deck,'Rloop_909 '),
                         'HT':'CB-506 running HT network with two nominal 56 uF full-rail capacitors, independent leakage and 440 kohm bleed. Charge contacts closed. Removed 8.799993 mA former PA340 HT drain. Loaded two-transistor CB-482 preamp pass and separate 96.9 kohm preload.',
                         'base_signed_native_array_deck_sha256':initial['deck_sha256'],
                         'installed_deck_sha256_before_drive_and_seed':fixture_hash(deck)},
        'reference':{'source_file':REFERENCE.name,'legacy_39k':saved['source_reference'],'intact_24_resistors':initial,
                     'sensor_scope':'CB-499 took maxima over its full original capture and periodic steady block. CB-507 reads only sustained playing. Compare headrooms with that distinction.'},
        'method':'Initialize slow nodes at the same mains phase after 4.6 s (276 mains periods) on the signed 108 V heater-array deck. Allow 0.9 s (54 mains periods) after the 4 ms pickup ramp on the present supply. Each late 100 ms block spans six mains periods and 100 audio periods. Target a 25 W fundamental, absolute error below 0.025 W, with H2 through H10 below 5%. Compare 128 and 256 maximum steps per audio period. For each 100 ms block apply the archived 32 ksample/s ADC, two ADC phases, three heater phase offsets, gain/error and upper calibration. Apply the 60 Hz fast RMS span and the one-second slow detector in periodic equilibrium.',
        'decision':decision,'playing_supply':{'B_MAIN_mean_V':bank['b_main']['mean'],
             'B_PRE_mean_V':bank['b_pre']['mean'],'rectifier_peak_A':bank['cb506_rect']['max'],
             'CT_rms_A':bank['htct']['rms']/sensor.SHUNT,'winding_section_rms_A':readings['winding_rms_A'],
             'equal_56uF_each_AC_ripple_rms_A':bank['equal_56uF_each_A']['AC_rms']},
        'limitations':'Nominal warm 1 kHz drive and matched load only. The ideal averaged bridge and low-voltage supply omit actual source droop, switching losses and transformer measurements. Output magnetics, reservoir sharing, part temperatures and the 24-resistor heater reference remain hardware checks. Cold start, faults and the other mains voltages are separate tests.',
        'input_file_sha256':{p.name:sha256(p.read_bytes()).hexdigest() for p in bounds},
        'factory_sha256':{p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),*source_files]},
        'vendor_model_sha256':{name:sha256(Path(p).read_bytes()).hexdigest() for name,p in
                                zip(('SiC','US1G','BAV199','US1M','TLV9152'),args.models)},
        'runs':runs}
    OUTPUT.write_text(json.dumps(report,indent=2,allow_nan=False,ensure_ascii=False)+'\n')
    print(json.dumps(decision,indent=2),flush=True)


if __name__ == '__main__':
    main()
