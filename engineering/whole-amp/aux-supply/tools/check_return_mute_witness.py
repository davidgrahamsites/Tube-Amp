"""Replay one CB-401 return-mute branch, cut out at its audio input and return."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

AUX = Path(__file__).resolve().parents[1]
TOOLS = AUX.parent / 'tools'
sys.path.insert(0, str(TOOLS))
import spice_runtime as sp
from return_playing_stimulus import fixture

OUT = AUX / 'results/return-mute-witness.json'
PARTS = """X13A D18a D18b D18c D18d Vhold18 Rlimit18 Rleak18 Cterminal18
Rgate13 Cisol13 Risol13 Vctl13 Rtail13 Rhi18 Rhi018 Rpa18 Dparkp18 Rlo18
Rlo018 Rna18 Dparkn18 Ccharger20a Rcmd23 Ccmd23 Ebuf23 Rtop28 Rbottom28
Csense28 Cready28""".split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def subcircuit(base):
    lines = base.splitlines()
    result = {}
    for name in PARTS:
        found, = [line for line in lines if line.startswith(name + ' ')]
        result[name] = found
    for name in ('bridge18a', 'bridge18b', 'park18'):
        line, = [v for v in lines if v.startswith('.model ' + name + ' ')]
        result[name] = line
    start, = [i for i, line in enumerate(lines) if line.startswith('.func clip13(')]
    stop = lines.index('.ends Cgd_650V', start)
    result['JFET model'] = '\n'.join(lines[start:stop+1])
    return result


def solve(parts, polarity, condition):
    cards = parts.copy()
    if condition == 'held_MUTE' or condition == 'depleted_MUTE':
        cards['Vctl13'] = 'Vctl13 cmd13 island13 0'
    if condition == 'JFET_path_open':
        # Leave diode parking, reserve, terminal capacitance and all leakage paths attached.
        cards['X13A'] = cards['X13A'].replace('plus18 ', 'disconnected_drain ')
        cards['Vctl13'] = 'Vctl13 cmd13 island13 0'
    if condition == 'depleted_MUTE':
        cards['Vhold18'] = 'Vhold18 minus18 rail18 0'
    terminal = 'open_witness' if condition == 'input_open' else 'FX_RETURN'
    deck = '\n'.join(['CB-504 one-branch low-voltage DC witness', *cards.values(),
                     'Vpos15 pos15 0 15', 'Vneg15 neg15 0 -15',
                     f'Vw source 0 {3*polarity}', f'Rw source {terminal} 1000',
                     f'Rprobe {terminal} 0 10meg', '.temp 27', '.end'])
    try:
        sp.load(deck)
        sp.cmd('op')
        assert not any('simulation(s) aborted' in line.lower() for line in sp.logs[-50:])
        v = sp.vector(f'v({terminal})')[-1]
        iw = -1000 * sp.vector('vw#branch')[-1]
        assert abs(iw - (3*polarity-v)) < 1e-8
        return {'polarity':polarity, 'condition':condition, 'source_to_branch_current_mA':iw,
                'branch_voltage_V':v, 'probe_current_uA':v/10,
                'branch_current_after_probe_mA':iw-v/10000,
                'held_source_delivered_mA':-1000*sp.vector('vhold18#branch')[-1],
                'deck_sha256':sha(deck.encode())}
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def run(sic,diode):
    base = fixture(sic,diode)
    circuit = subcircuit(base)
    rows = [solve(circuit,sgn,state) for sgn in (1,-1)
            for state in ('input_open','JFET_path_open','held_PLAY','held_MUTE','depleted_MUTE')]
    for row in rows:
        signed = row['polarity'] * row['source_to_branch_current_mA']
        if row['condition'] == 'held_MUTE':
            assert signed >= 2.4 and abs(row['branch_voltage_V']) < .50
        elif row['condition'] == 'depleted_MUTE':
            assert .25 < signed < 2.4 and abs(row['branch_voltage_V']) > .50
        else:
            assert abs(signed) < .25
    positive = {r['condition']: r for r in rows if r['polarity'] == 1}
    on = positive['held_MUTE']['branch_current_after_probe_mA']
    off = positive['held_PLAY']['branch_current_after_probe_mA']
    current_at_clamp = (3-.5) - .5/10000
    return {'checkpoint':'CB-504', 'hardware_verified':False,
            'nominal_closure_reference':{'absolute_feed_current_at_positive_clamp_mA':2.5,
                'probe_corrected_branch_current_at_positive_clamp_mA':current_at_clamp,
                'fraction_of_forced_current_span_at_0p50V':(current_at_clamp-off)/(on-off),
                'forced_healthy_equivalent_branch_ohm':positive['held_MUTE']['branch_voltage_V']/(on/1000),
                'maximum_static_effective_branch_ohm_at_0p50V':.5/(current_at_clamp/1000),
                'interpretation':'At nominal source, feed and probe, the original 0.50 V window reaches about 83.4% of the forced-PLAY to forced-MUTE current span. Keep the original absolute guards. No new fractional acceptance or transient timing threshold is derived from the nominal model.'},
            'question':'Can the proposed bipolar 3 V / 1 kΩ fixture distinguish an open feed, forced PLAY, and a conducting prebiased bridge?',
            'conditions':'Operating points at 27 °C. One representative electrically isolated CB-401 branch with its native diode parking network, ideal ±15 V parking supplies, 0.47 Ω return and independently fixed 2.16 V forward-bias reserve. Forced gate commands are −18 V for PLAY and 0 V for MUTE. A 10 MΩ probe is included at the sensed terminal. Input-open disconnects the actual audio branch, leaving the probe in place. The separate JFET-path-open control disconnects its drain under forced MUTE and leaves the steering network, bias, leakage, parking and probe connected. Depleted MUTE forces only the separate forward-bias reserve to zero.',
            'reconstruction':'Ifeed = (Vsource − Vbranch) / Rtest, including probe current. Subtract Vbranch / Rprobe to obtain current into the branch, bounding other parallel leakage. In the comparison Vsource is ±3.000 V and Rtest is 1000 Ω.',
            'limitations':'Nominal DC identification only. The manufacturer JFET model omits blocking leakage and self-heating. The roughly 0.300 µA forced-PLAY feed is mostly probe current and gives no guaranteed semiconductor leakage bound. Temperature, component spread, hardware timing, energy storage during loss and full-amplitude JR1 attenuation must be established separately. The fixed bias supplies in this comparison cannot establish real reserve duration or latched performance. No transient closure time is inferred from these operating points.',
            'source_sha256':{'authenticated_full_fixture':sha(base.encode()),'JFET_vendor_file':sha(sic.read_bytes()),
                             'US1G_vendor_file':sha(diode.read_bytes()),'factory':sha(Path(__file__).read_bytes())},
            'rows':rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sic',type=Path,default=Path('/tmp/renegade-sic.cb296'))
    parser.add_argument('--diode',type=Path,default=Path('/tmp/renegade-us1g.cb296'))
    args = parser.parse_args()
    result = run(args.sic,args.diode)
    OUT.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    for row in result['rows']:
        print(row['polarity'], row['condition'], round(row['source_to_branch_current_mA'],6), round(row['branch_voltage_V'],6))
