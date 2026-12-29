"""CB-361. Trace T2 into S3 and screen a three-tap output-transformer reference."""
import cmath
from hashlib import sha256
import json
import math
from pathlib import Path
from xml.etree import ElementTree

import spice_runtime as sp

AMP = Path(__file__).resolve().parents[1]
SIM = AMP / 'simulation'
NETLIST = AMP / 'reverb-600/review/grounding-native.xml'
PRIMARY = 6600.
LOAD = 8.
RS = 6600.  # Total differential source resistance in Hammond's response test.
RP = 146.5
R8 = .259
TAPS = (4, 8, 16)
TEST_HZ = (20, 30, 100, 1000, 5000, 10000, 20000, 30000, 50000)


def pin_map():
    nets = ElementTree.parse(NETLIST).findall('nets/net')
    pins = {(node.get('ref'), node.get('pin')): net.get('name') for net in nets for node in net}
    paths = {
        'plate_A': [('T2', 'PA'), ('V5', '3')],
        'plate_B': [('T2', 'PB'), ('V6', '3')],
        'centre_tap': [('T2', 'CT'), ('S2', '2'), ('L1', '1')],
        'common': [('T2', 'COM'), ('J5', 'S')],
        '4_ohm': [('T2', '4'), ('S3', '1'), ('JOT1', '1'), ('R31', '1')],
        '8_ohm': [('T2', '8'), ('S3', '2'), ('JOT1', '2')],
        '16_ohm': [('T2', '16'), ('S3', '4'), ('JOT1', '3')],
        'speaker': [('S3', '3'), ('J5', 'T')],
        'feedback': [('R31', '2'), ('C20', '2'), ('C21', '1'), ('R28', '2'), ('R32', '1')],
    }
    result = {}
    for name, group in paths.items():
        net, = {pins[pin] for pin in group}
        result[name] = dict(net=net, pins=['.'.join(pin) for pin in group])
    assert len({row['net'] for row in result.values()}) == len(paths)
    return result


def response(frequency, lm, leakage):
    jw = 2j * math.pi * frequency
    n = math.sqrt(PRIMARY / LOAD)
    referred_load = n*n*(LOAD + R8)
    core = 1 / (1 / referred_load + 1 / (jw * lm))
    return core / (RS + RP + jw*leakage + core) * LOAD / (LOAD + R8) / n


def compare(lm, leakage):
    # Separate check using two coupled SPICE inductors and an actual 8-ohm load.
    deck = f'''CB-361 reduced transformer, small-signal differential test
Vin src 0 AC 1
Rs src blue {RS}
Rp blue series {RP}
Lleak series core {leakage:.16g}
Lmag core 0 {lm:.16g}
Ls yellow 0 {lm*LOAD/PRIMARY:.16g}
Kwind Lmag Ls 1
Rsec yellow load {R8}
Rload load 0 {LOAD}
.end
'''
    sp.load(deck)
    data = []
    h1 = response(1000, lm, leakage)
    for f in TEST_HZ:
        sp.cmd(f'ac lin 1 {f} {f}')
        observed, = sp.vector('v(load)')
        expected = response(f, lm, leakage)
        assert abs(observed/expected - 1) < 1e-6
        data.append(dict(Hz=f, normalized_gain_dB=20*math.log10(abs(observed/h1)),
                         phase_deg=math.degrees(cmath.phase(observed)),
                         relative_complex_error=abs(observed/expected - 1)))
        sp.cmd('destroy all')
    return dict(magnetizing_H=lm, leakage_H=leakage, curve=data)


def main():
    source = 'https://www.hammfg.com/files/parts/pdf/1650HA.pdf'
    supplier = 'https://www.mableaudio.com/en/productview.asp?sid=8762'
    taps = []
    for tap in TAPS:
        turns = math.sqrt(PRIMARY/tap)
        taps.append(dict(tap_ohm=tap, full_primary_to_tap_turns=turns,
                         reflected_with_matched_load_ohm=turns**2*tap,
                         reflected_with_fixed_8ohm_ohm=turns**2*LOAD,
                         matched_load_at_25W_Vrms=math.sqrt(25*tap),
                         feedback_at_25W_Vrms=math.sqrt(25*tap)*math.sqrt(4/tap)))
    # Rough readings of the dashed 8-ohm curve, at the graph's stated level.
    # Fit each end using its asymptote. Hold out 100 Hz and 20 kHz.
    r = RS + RP
    z = PRIMARY / LOAD * (LOAD + R8)
    lm = (r*z/(r+z)) / (2*math.pi*20*math.tan(math.radians(4)))
    leak = (r+z)*math.tan(math.radians(20))/(2*math.pi*50000)
    table = compare(11.3, .2977)
    fitted = compare(lm, leak)
    holdouts = {100: (0., 4.), 20000: (-11., -5.)}
    for row in fitted['curve']:
        f = row['Hz']
        if 30 <= f <= 30000:
            assert abs(row['normalized_gain_dB']) <= 1.
        if f in holdouts:
            lo, hi = holdouts[f]
            assert lo <= row['phase_deg'] <= hi
    rejected = [r['Hz'] for r in table['curve']
                if 30 <= r['Hz'] <= 30000 and abs(r['normalized_gain_dB']) > 1]
    assert 30 in rejected and 30000 in rejected
    data = dict(checkpoint='CB-361', hardware_verified=False, netlist_sha256=sha256(NETLIST.read_bytes()).hexdigest(),
                pins=pin_map(), transformer_secondary_colour_by_tap={'COM':'black','4':'green','8':'yellow','16':'white'},
                primary='Red centre tap. Blue and brown plate ends. Verify feedback sign with the actual part. '
                        'The selected pentode circuit uses independent screen feeds.',
                taps=taps, reference_part='Hammond 1650HA', reference_drawing=source,
                reference_drawing_sha256='1e1f64664ec7f76debb685d68d05338875e73b2cf9e31e0d85b81fa03ba07e6c',
                china_listing='https://item.szlcsc.com/18312612.html', china_sku='C17183580',
                domestic_comparison=dict(part='Mable MATR0233', url=supplier, advertised_taps_ohm=[4,8],
                                         missing_selector_taps_ohm=[16]),
                test_conditions=dict(primary_source_ohm=RS, primary_DCR_ohm=RP, secondary_DCR_ohm=R8,
                                     test_level_dBu=20, matched_secondary_ohm=LOAD,
                                     graph_fit_phase_deg={'20_Hz':4,'50000_Hz':-20},
                                     visual_holdout_phase_ranges_deg=holdouts,
                                     nominal_primary_ohm=PRIMARY),
                tabulated_single_frequency_elements=table, rejected_gain_points_Hz=rejected,
                response_based_small_signal_screen=fitted,
                scope='The two fitted elements represent the plotted 8-ohm transfer with 6.6k total source '
                      'resistance. The curve does not identify winding parameters, polarity in the amp, biased '
                      'or high-level core response, or a 25 W result. The one-unit landed cost and physical fit are open.')
    (SIM / 'output-tap-interface.json').write_text(json.dumps(data, indent=1, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
