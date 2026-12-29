"""CB-415. Replay the actual pedal buffer/equalizer command through a switching bridge."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import gettempdir
from return_pedal_reference import checked_models, fixture_hash

import numpy as np

from check_return_bridge_waveform import change, SIM, sp
from check_return_equalizer_trim import assemble
from check_return_playing_matrix import digest, store
from return_playing_stimulus import AUDIO_US, CARRIER_EDGE_US, CARRIER_US, pwl

FREQ = 20000
CYCLES = 18
STOP_US = CYCLES * AUDIO_US
SUPPLY = 15.0
CASES = ((91, 18.55, 0), (91, 15.75, 0), (91, 15.75, 675000), (82, 18.55, 0))
CACHE = Path(gettempdir()) / 'renegade-cb415'


def pedal_deck(models, cap):
    source = f'Bpedal pedal 0 V=1.35*min(time*{FREQ}/2,1)*sin(2*pi*{FREQ}*time)'
    return change(assemble(models, cap), 'VINPUT pedal 0 DC 0 AC 1', source)


def simulate(deck, step_s, nodes):
    sp.load(deck)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save ' + ' '.join(f'v({n})' for n in nodes))
        sp.cmd(f'tran {step_s:.12g} {STOP_US*1e-6:.12g} 0 {step_s:.12g}')
        t = np.array(sp.vector('time')) * 1e6
        if not len(t) or t[-1] < STOP_US-1e-6:
            raise RuntimeError((float(t[-1]) if len(t) else None, sp.logs[-5:]))
        voltages = {n:np.array(sp.vector(f'v({n})')) for n in nodes}
        if not all(np.isfinite(v).all() for v in voltages.values()):
            raise ValueError('Non-finite voltage')
        return t, voltages
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def fundamental(t, v):
    phase = np.arange(8192) / 8192
    y = np.interp(STOP_US - AUDIO_US + AUDIO_US * phase, t, v)
    return float(abs(2 * np.mean(y * np.exp(-2j*np.pi*phase))))


def capture(models, cap, reference):
    deck = pedal_deck(models, cap)
    for leg, sign in (('p', 5), ('n', -5)):
        deck = change(deck, f'Esrc{leg} src{leg} 0 signal 0 {sign}',
                      f'Bsrc{leg} src{leg} 0 V=7.5+({sign})*v(signal)')
    check = min((r for r in reference if r['Hz']==FREQ and r['stage1_feedback_cap_pF']==cap),
                key=lambda r:r['max_step_ns'])
    # These content-normalized hashes were taken from the two original
    # CB-400 deck hashes after substituting each include's file digest.
    expected = {82:'33d598dc5248c5ad75454d08cc634857b9f045b1a20f94297bc3e5b5fa5ccb5b',
                91:'479b6691cf2ee1604b4caeaf46436d035a19c839889e385329ee9ff0b56eb9cf'}
    normalized = fixture_hash(deck)
    if normalized != expected[cap]:
        raise ValueError('Averaged pedal-to-receiver fixture differs from CB-400')
    t, v = simulate(deck, 1/(FREQ*2400), ('tip','srcp','srcn','fx_return'))
    command = v['srcp'] - v['srcn']
    levels = dict(tip_fundamental_Vpk=fundamental(t,v['tip']),
                  averaged_bridge_drive_Vpk=fundamental(t,command),
                  receiver_fundamental_Vpk=fundamental(t,v['fx_return']))
    if any(abs(levels[k]-check[k])>0.001 for k in levels):
        raise ValueError(('CB-400 replay', levels, check))
    centers = np.arange(CARRIER_US/2, STOP_US, CARRIER_US)
    return dict(cap_pF=cap, deck_sha256=sha256(deck.encode()).hexdigest(), reference_deck_sha256=check['deck_sha256'],
                content_normalized_sha256=normalized, **levels,
                command_samples_V=np.interp(centers,t,command).tolist())


def switching_leg(command, sign):
    points = [(0.0, 0.0)]
    for cycle, sample in enumerate(command):
        center = CARRIER_US * (cycle + 0.5)
        width = CARRIER_US * (1 + sign*sample/SUPPLY) / 2
        if not CARRIER_EDGE_US < width < CARRIER_US-CARRIER_EDGE_US:
            raise ValueError(('PWM outside linear duty range',cycle,sample))
        lo, hi = center - width/2, center + width/2
        half = CARRIER_EDGE_US/2
        points.extend(((lo-half,0), (lo+half,SUPPLY), (hi-half,SUPPLY), (hi+half,0)))
    return np.array(points)


def switched_job(models, source, case, step, model_signature):
    cap, bias, extra = case
    deck = pedal_deck(models, cap)
    command = source['command_samples_V']
    edges = {}
    for suffix, sign in (('p',1),('n',-1)):
        edges[suffix] = switching_leg(command,sign)
        node = 'src'+suffix
        deck = change(deck,f'E{node} {node} 0 signal 0 {5*sign}',
                      pwl('V'+node, node, edges[suffix]))
    for suffix in ('','B20'):
        gate = f'Vctl13{suffix} cmd13{suffix} island13{suffix}'
        new = f'{gate} {-bias}'
        if extra:
            new += f'\nRextra415{suffix} plus18{suffix} island13{suffix} {extra}'
        deck = change(deck,gate+' -18',new)
    deck_hash = sha256(deck.encode()).hexdigest()
    cache_key = sha256((deck_hash+model_signature+str(step)).encode()).hexdigest()
    saved = CACHE/(cache_key+'.json')
    if saved.is_file():
        return json.loads(saved.read_text())
    t, v = simulate(deck, step*1e-9, ('tip','signal','srcp','srcn','fx_return'))
    centers = np.arange(CARRIER_US/2,STOP_US,CARRIER_US)
    cycle_edges = np.arange(len(command)+1)*CARRIER_US
    leg_volt_seconds = []
    for wave in edges.values():
        edges_t, edges_v = wave.T
        integral = np.r_[0., np.cumsum(np.diff(edges_t)*(edges_v[1:]+edges_v[:-1])/2)]
        # All carrier boundaries are in the zero interval between pulses.
        leg_volt_seconds.append(np.diff(np.interp(cycle_edges,edges_t,integral)))
    area_error = float(max(abs((leg_volt_seconds[0]-leg_volt_seconds[1])/CARRIER_US-command)))
    sample_error = float(max(abs(10*np.interp(centers,t,v['signal'])-command)))
    result = dict(cap_pF=cap, gate_bias_magnitude_V=bias, added_shunt_ohm=extra or None,
                  max_step_ns=step, deck_sha256=deck_hash, simulation_end_us=float(t[-1]),
                  tip_Vpk=fundamental(t,v['tip']), switched_bridge_fundamental_Vpk=fundamental(t,v['srcp']-v['srcn']),
                  receiver_fundamental_Vpk=fundamental(t,v['fx_return']),
                  pulse_area_error_V=area_error, actual_command_sample_error_V=sample_error)
    store(saved,result)
    return result


def main(sic, diode, tlv):
    old = SIM/'return-equalizer-trim.json'
    reference = json.loads(old.read_text())
    models = checked_models(reference,sic,diode,tlv)
    inputs = (Path(__file__),Path(__file__).with_name('check_return_equalizer_trim.py'),
              Path(__file__).with_name('return_playing_stimulus.py'),
              Path(__file__).with_name('return_pedal_reference.py'),sic,diode,tlv,old)
    hashes = {p.name:digest(p) for p in inputs}
    signature = sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    CACHE.mkdir(exist_ok=True)
    sources = {cap:capture(models,cap,reference['rows']) for cap in (91,82)}
    print('Both averaged decks reproduced the original circuit content and levels.',flush=True)
    results = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = {pool.submit(switched_job,models,sources[case[0]],case,step,signature):(case,step)
                for case in CASES for step in (10,5)}
        for future in as_completed(jobs):
            key=jobs[future]
            results[key]=future.result()
            print(key,results[key]['receiver_fundamental_Vpk'],flush=True)
    limits = next(r['target_range_Vpk'] for r in reference['rows'] if r['Hz']==FREQ)
    checks = []
    for case in CASES:
        pair = [results[case,step] for step in (10,5)]
        diff = abs(pair[0]['receiver_fundamental_Vpk']-pair[1]['receiver_fundamental_Vpk'])
        valid = (diff<0.01 and all(r['pulse_area_error_V']<1e-8 and
                 r['actual_command_sample_error_V']<0.001 and
                 abs(r['tip_Vpk']-sources[case[0]]['tip_fundamental_Vpk'])<0.001 for r in pair))
        checks.append(dict(cap_pF=case[0],bias_V=case[1],added_shunt_ohm=case[2] or None,
                           receiver_Vpk=pair[1]['receiver_fundamental_Vpk'],step_delta_V=diff,
                           fixture_verified=valid,within_target=all(limits[0]<=r['receiver_fundamental_Vpk']<=limits[1] for r in pair)))
    store(SIM/'return-pedal-pwm.json',dict(checkpoint='CB-415',hardware_verified=False,
          source_sha256=hashes,pedal_source_Vpk=1.35,source_ohm=100,frequency_Hz=FREQ,
          carrier_Hz=1e6/CARRIER_US,cycles=CYCLES,rail_V=SUPPLY,receiver_target_Vpk=limits,
          captures=list(sources.values()),rows=[results[c,s] for c in CASES for s in (10,5)],checks=checks,
          scope='Each pulse uses the actual open-loop equalizer command at the carrier midpoint, including startup and phase. Centered 400 kHz switching with imposed 4 ns edges. Nominal winding, ideal bias supplies and switch timing. No measured amplifier, driver dead time, hot leakage or sensor delay.'))
    print(checks,flush=True)


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
