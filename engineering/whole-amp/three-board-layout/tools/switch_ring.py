"""Replay bridge-ring pickup in a Schmitt input using extracted board geometry."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'aux-supply/tools'))
from check_u4_foldback import solve_deck

CAPACITANCES_PF = (0.5, 1, 1.5, 2, 3, 10)


def measure(job):
    candidate, channel, cap, resistance, row, executable = job
    loop = row['loop']
    inductance = loop['L_nH'] * 1e-9
    mutual = row['M_summary_nH']['old_style_sum_of_all_rectifier_track_abs'] * 1e-9
    k = mutual / sqrt(1e-6 * inductance)
    probes = {
        'pickup_pp_V': 'PP V(pin) FROM=.30u TO=.50u',
        'initial_logic_V': 'FIND V(observer) AT=.5u',
        'end_logic_V': 'FIND V(observer) AT=5.4u',
        'absolute_charge_C': 'INTEG abs(I(Cobs)) FROM=.5u TO=5.4u',
    }
    deck = f'''20 MHz rectifier-current stress on a slowly switching logic input
Ibridge 0 aggressor SIN(0 .6 20Meg)
Lbridge aggressor 0 1u
Vcommand command 0 PWL(0 0 .55u 0 5.05u 4.5 5.5u 4.5)
Lv induced command {inductance:.14g}
Kbridge Lbridge Lv {k:.14g}
Lfilm induced resistor 10n
Rseries resistor pin {resistance+loop['R_dc20_mohm']/1000:.10g}
Cin pin 0 {cap}p
Vlogic vdd 0 4.5
Sgate vdd out pin 0 HYST
.model HYST SW(Ron=1 Roff=1G Vt=2.25 Vh=.2)
Rload out 0 1k
Robs out observer 100
Cobs observer 0 3p
.options plotwinsize=0 numdgt=10 method=gear
.tran 0 5.5u 0 .1n
.save V(pin) V(observer) I(Cobs)
'''
    deck += ''.join(f'.meas tran {name} {expr}\n' for name,expr in probes.items())+'.end\n'
    result = solve_deck(deck, probes, executable, dict(board=candidate, channel=channel,
                        capacitance_pF=cap, series_resistance_ohm=resistance,
                        deck_sha256=sha256(deck.encode()).hexdigest()))
    assert result['completed'], result
    result['equivalent_output_swings'] = result['absolute_charge_C'] / (3e-12*4.5*1000/1001)
    return result


def simulate(receipt, executable):
    cases = [(board, ch, cap, resistance, row, executable)
             for board, channels in receipt['boards'].items()
             for ch, row in channels.items()
             for resistance in (9800, 10000)
             for cap in CAPACITANCES_PF]
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(measure, cases))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geometry', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--ltspice', default='/Applications/LTspice.app/Contents/MacOS/LTspice')
    args = parser.parse_args()
    rows = simulate(json.loads(args.geometry.read_text()), args.ltspice)
    args.output.write_text(json.dumps(rows,indent=2)+'\n')
