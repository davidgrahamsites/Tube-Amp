"""Check the driven response and release of the limiting CB-365 winding/load models."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_candidate_feedback import (SIM, SP, baseline, change, load_circuit, receiver_fixture,
                                      replay_winding, run_ac, winding_element, with_winding, append_elements,
                                      RE, RM, LM, CM)


def load_effects(matched, loaded, reference, speakers, burst_hz):
    # Independently predict the loaded terminal voltage from a resistor-drive
    # measurement and a one-amp small-signal current injection at the output.
    tap = reference['tap']
    zero = change(matched,'Vdry test_in 0 DC 0 AC 1','Vdry test_in 0 DC 0 AC 0')
    probe = append_elements(zero,['Iport 0 SPEAKER DC 0 AC 1'])
    rows = []
    for hz in sorted({1000.,5000.,10000.,20000.,burst_hz}):
        def response(deck):
            _, port, _ = run_ac(deck,['speaker'],sweep=f'lin 1 {hz} {hz}')
            SP.cmd('remcirc')
            return port['speaker'][-1]
        resistor_gain = response(matched)
        loaded_gain = response(loaded)
        z_shunted = response(probe)
        z_out = 1/(1/z_shunted-1/tap)
        jw = 2j*np.pi*hz
        z_load = tap
        if reference['load'].startswith('speaker_'):
            model = speakers[int(reference['load'].split('_')[1])]
            z_load = RE + 1/(1/RM + 1/(jw*LM) + jw*CM)
            for branch in model['branches']:
                z_load += 1/(1/branch['R_ohm']+1/(jw*branch['L_H']))
        assert reference['load']=='rated_cable' or reference['load'].startswith('speaker_')
        z_load = 1/(1/z_load+jw*2e-9)
        predicted = resistor_gain*(z_load/(z_out+z_load))/(tap/(z_out+tap))
        error = abs(predicted/loaded_gain-1)
        assert error < .0001, (hz,error)
        rows.append(dict(hz=hz,output_impedance_re_im_ohm=[z_out.real,z_out.imag],
                         terminal_load_re_im_ohm=[complex(z_load).real,complex(z_load).imag],
                         resistor_gain_V_per_V=abs(resistor_gain),loaded_gain_V_per_V=abs(loaded_gain),
                         complex_prediction_relative_error=error))
    for row in rows:
        row['resistor_dB_vs_1k'] = 20*np.log10(row['resistor_gain_V_per_V']/rows[0]['resistor_gain_V_per_V'])
        row['loaded_dB_vs_1k'] = 20*np.log10(row['loaded_gain_V_per_V']/rows[0]['loaded_gain_V_per_V'])
        row['change_due_to_load_dB'] = row['loaded_dB_vs_1k']-row['resistor_dB_vs_1k']
    return rows


def burst(deck, hz, samples):
    # Two quiet cycles, 16 complete sine cycles, then silence. Start and stop at zero.
    period = 1 / hz
    start, stop = 2 * period, 18 * period
    step = period / samples
    end = stop + .010
    _, ac, idle = run_ac(deck, ['speaker'], sweep=f'lin 1 {hz} {hz}')
    SP.cmd('remcirc')
    amplitude = .020
    replacement = (f'Bpacket test_in 0 V={amplitude}*sin({2*np.pi*hz:.16g}*(time-{start:.16g}))'
                   f'*(time>{start:.16g})*(time<{stop:.16g})')
    trial = change(deck, 'Vdry test_in 0 DC 0 AC 1', replacement)
    SP.load(trial)
    SP.cmd('save v(test_in) v(speaker)')
    SP.cmd(f'tran {step} {end} 0 {step}')
    t = np.asarray(SP.vector('time'))
    v = np.asarray(SP.vector('v(speaker)')) - idle['speaker']
    vin = np.asarray(SP.vector('v(test_in)'))
    SP.cmd('destroy all')
    SP.cmd('remcirc')
    assert t[-1] >= end-1e-10 and np.isfinite(v).all() and np.isfinite(vin).all()
    phase = 2 * np.pi * np.arange(256) / 256
    def cycle(start_time):
        data = np.interp(start_time + period*np.arange(256)/256, t, v)
        return float(2*abs(np.mean(data*np.exp(-1j*phase))))
    driven = cycle(stop-period)
    ac_peak = amplitude*abs(ac['speaker'][-1])
    assert driven > 0 and np.max(np.abs(vin[t > stop+step])) == 0
    return dict(samples_per_period=samples,deck_sha256=sha256(trial.encode()).hexdigest(),
                reached_s=float(t[-1]),speaker_idle_V=idle['speaker'],input_Vpk=amplitude,
                last_driven_cycle_Vpk=driven,linear_prediction_Vpk=float(ac_peak),
                release_cycle_Vpk=[cycle(stop+i*period) for i in (0,1,3,7,15)],
                peak_from_idle_at_2ms_V=float(np.max(abs(v[(t >= stop+.00175) & (t <= stop+.002)]))),
                peak_from_idle_at_10ms_V=float(np.max(abs(v[t >= end-.00025]))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    models = tuple(vars(parser.parse_args()).values())
    files = [SIM / name for name in ('candidate-feedback.json','candidate-feedback-comparison.json',
                                      'speaker-impedance-band.json','preamp-winding-restart.json')]
    ac, comparison, speaker_data, originals = [json.loads(p.read_text()) for p in files]
    speakers = {round(m['high_pole_Hz']): m for m in speaker_data['models']}
    selected, = [p for p in comparison['profiles'] if p['label']=='PI 100 lead 12']
    original, = [r for r in originals['rows'] if r['mains_V']==198 and r['params']['preload_ohm']==96900]
    source_rows = ac['rows']
    limits = [
        min((r for r in source_rows if r['tap']==4 and r['min_gain_margin_dB'] is not None),
            key=lambda r: r['min_gain_margin_dB']),
        max((r for r in source_rows if r['tap']==8), key=lambda r: r['peak_dB_1k_to_100k']),
    ]
    alternative_peak = max((r for r in selected['cases'] if r[0]==8),key=lambda r:r[6])
    witness, = [r for r in source_rows if [r[k] for k in ('tap','cap_pF','presence','load')]==alternative_peak[:4]]
    tests = [(r,r['peak_Hz']) for r in limits]+[(witness,alternative_peak[-1])]
    def capture(base, end, *_):
        rows = []
        for reference, hz in tests:
            fit, = [f for f in ac['families'] if f['accepted'] and
                    (f['tap'], f['cap_pF'])==(reference['tap'],reference['cap_pF'])]
            for pi, fb in ((47,0),(100,12)):
                deck = with_winding(receiver_fixture(base,ac['held_idle_rails_V'],pi,fb),fit)
                deck = winding_element(deck,'RV9A',max(1,25000*(1-reference['presence'])))
                matched = deck
                deck = load_circuit(matched,fit['tap'],reference['load'],speakers)
                digest = sha256(deck.encode()).hexdigest()
                if pi==47:
                    assert digest==reference['deck_sha256']
                result = [burst(deck,hz,n) for n in (64,128)]
                rows.append(dict(tap_ohm=fit['tap'],cap_pF=fit['cap_pF'],load=reference['load'],
                                 presence=reference['presence'],hz=hz,pi_pF=pi,feedback_pF=fb,
                                 ac_deck_sha256=digest,runs=result,
                                 load_effects=load_effects(matched,deck,reference,speakers,hz)))
        return dict(rows=rows)
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        trace = replay_winding(original,'drawing_copper',models,xml,capture)['trace']
    record = dict(checkpoint='CB-367',hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
                  scope='20 mV peak at the recovery source, powered idle rails held, published winding resistance. '
                  'Six stimulus/configuration pairs at two time steps. Release bins start 0, 1, 3, 7 and 15 periods after turnoff.',
                  **trace)
    (SIM/'feedback-burst-decay.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
