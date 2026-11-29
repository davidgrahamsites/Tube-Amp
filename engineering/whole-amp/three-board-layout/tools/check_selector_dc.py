"""Compare channel selection before and after attenuation in the retained tube preamp."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

MODULE = Path(__file__).resolve().parents[1]
WHOLE = MODULE.parent
sys.path.insert(0, str(WHOLE / 'tools'))
import spice_runtime as sp


def preamp(channel):
    fixture = WHOLE / f'effects-loop/results/guard-heavy-{channel}-320-5000.cir'
    lines = fixture.read_text().splitlines()
    start = lines.index('XV1_1 CL_P1 CL_IN CL_K1 12AX7A')
    end = lines.index('R24 MIX_OUT 0 10000000.0')
    circuitry = lines[start:end] + [line for line in lines if line.startswith(('RK1A ', 'RK1B '))]
    assert sum(line.startswith('C6 CL_P2 CLEAN_OUT ') for line in circuitry) == 1
    assert f'RK2 {channel.upper()}_OUT FX_SEND .05' in lines
    return fixture, circuitry


def divider(source, tap):
    return [f'R{tap}upper {source} {tap} 9.9meg', f'R{tap}lower {tap} 0 100k']


def evaluate(parts, model, channel, early, fault, attenuate_first, stray_pf):
    selected = channel + '_out'
    other = ('dirty' if channel == 'clean' else 'clean') + '_out'
    network = []
    if attenuate_first:
        for output in [selected, other]:
            network += divider(output, output+'_tap')
        selected += '_tap'
        other += '_tap'
        network.append('Rinput sense 0 1e12')
        common = 'sense'
    else:
        network += divider('fx_send', 'sense')
        common = 'fx_send'
    network += [f'Rswitch {selected} {common} .05', f'Copen {other} {common} {stray_pf}p',
                'Cinput sense 0 10p']
    if fault:
        network.append('Rfault CL_P2 CLEAN_OUT .1')
    deck = ['K2 channel selector', f'.include "{model}"', f'Vearly B_EARLY 0 {early}', f'Vpre B_PRE 0 {early+35}',
            'Vpickup source 0 DC 0 AC 1', 'Rpickup source INPUT 20k', 'Ccable INPUT 0 470p', *parts, *network, '.end']
    sp.load('\n'.join(deck))
    sp.cmd('op')
    nodes = {node: float(sp.vector('v('+node+')')[-1]) for node in ['cl_p2','clean_out','dirty_out', common, other]}
    voltage = nodes[common] - nodes[other]
    if not fault:
        assert abs(voltage) < .01
    row = dict(channel=channel, early_rail_V=early, C6_short_ohm=.1 if fault else None, nodes_V=nodes,
               open_contact_Vdc=voltage, exceeds_125_Vdc=abs(voltage)>125,
               attenuation_before_switch=attenuate_first, assumed_open_contact_pF=stray_pf)
    if not fault:
        gains = {}
        for frequency in [82.4, 1000, 20000]:
            sp.cmd(f'ac lin 1 {frequency} {frequency}')
            gains[str(frequency)] = abs(sp.vector('v(sense)')[0])
        row['small_signal_V_per_V'] = gains
    sp.cmd('destroy all')
    return row


def run():
    model = WHOLE / 'simulation/models/dm12ax7s.inc'
    sources = {}
    baseline, trial, comparisons = [], [], []
    for channel in ['clean', 'dirty']:
        fixture, parts = preamp(channel)
        sources[fixture.name] = sha256(fixture.read_bytes()).hexdigest()
        for rail in [240, 320]:
            for fault in [False, True]:
                for stray in ([1] if fault else [1, 5]):
                    old = evaluate(parts, model, channel, rail, fault, False, stray)
                    proposed = evaluate(parts, model, channel, rail, fault, True, stray)
                    baseline.append(old)
                    trial.append(proposed)
                    if fault:
                        assert old['exceeds_125_Vdc'] and not proposed['exceeds_125_Vdc']
                        assert abs(proposed['open_contact_Vdc']) < 2.1
                    else:
                        gains = {hz:20*math.log10(value/old['small_signal_V_per_V'][hz])
                                 for hz,value in proposed['small_signal_V_per_V'].items()}
                        comparisons.append(dict(channel=channel, rail_V=rail, open_pF=stray, gain_change_dB=gains))
    return dict(model_sha256=sha256(model.read_bytes()).hexdigest(), fixture_sha256=sources,
                stimulus='Quiet DC and small signal. Nominal 12AX7 model, 20 kohm pickup and 470 pF input cable. 9.9 megohm/100 kohm dividers, ideal K1 and 0.05 ohm closed K2. Assumed 10 pF local input and 1 or 5 pF across open contact. No explicit op amp in either configuration.',
                excludes=['startup','contact switching and bounce','heater warmup','component spread','temperature','layout coupling','clipping'],
                cases=baseline, separate_channel_dividers=trial, audio_comparison=comparisons)


if __name__ == '__main__':
    result = run()
    (MODULE / 'review/selector-dc.json').write_text(json.dumps(result, indent=2)+'\n')
    for name in ['cases','separate_channel_dividers']:
        print(name, [round(r['open_contact_Vdc'],3) for r in result[name] if r['C6_short_ohm']])
    print('Worst absolute level change (dB)', max(abs(v) for row in result['audio_comparison'] for v in row['gain_change_dB'].values()))
