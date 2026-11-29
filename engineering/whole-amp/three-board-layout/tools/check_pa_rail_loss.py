"""Replay the hot PA input fault with the loaded receiver and its two input capacitors."""
import argparse
from hashlib import sha256
import json
import re
from pathlib import Path
from unittest.mock import patch

import numpy as np

import check_pedal_headroom as pedal

MODULE = Path(__file__).resolve().parents[1]


def replace_line(netlist, old, new):
    assert netlist.splitlines().count(old) == 1, old
    return netlist.replace(old + '\n', new + '\n')


def network(base, circuit):
    netlist = replace_line(base, 'VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 1000)', 'VINPUT input6 0 0')
    if circuit == 'film22':
        netlist = replace_line(netlist, 'CG cg 0 47u', 'CG cg 0 22u')
    if circuit == 'split47':
        # DC gain of six. At audio frequencies the second leg sets the gain near 25.
        netlist = replace_line(netlist, 'RB1 supply plus 470k', 'RB1 supply tap 1.41meg\nRB3 tap plus 1.41meg')
        netlist = replace_line(netlist, 'RB2 plus 0 470k', 'RB2 plus 0 256.4k')
        netlist = replace_line(netlist, 'RG minus cg 2k', 'RG minus cg 2.526k\nRGDC minus 0 9.6k')
    return netlist


def replay(base, circuit, fall_ms):
    fall_end = 0.001 + fall_ms / 1000
    netlist = replace_line(network(base, circuit), 'VREC supply 0 300',
                           f'VREC supply 0 PWL(0 320 1m 320 {fall_end} 0)')
    spice = pedal.gain.sp
    spice.load(netlist)
    names = ('v(plus)', 'v(minus)', 'v(chiprail8)', 'v(cg)', 'v(fx_return)')
    spice.cmd('save ' + ' '.join(names))
    stop = fall_end + 0.006
    step = fall_ms / 500000
    spice.cmd(f'tran {step} {stop} 0 {step}')
    times = spice.vector('time')
    assert times[-1] >= stop * 0.999999 and np.all(np.diff(times) > 0)
    plus, minus, rail, cap, dry = [np.array(spice.vector(n), copy=True) for n in names]
    assert all(np.isfinite(v).all() for v in (plus, minus, rail, cap, dry))
    assert abs(rail[0] - 320) < .001 and abs(rail[-1]) < .001
    capacitance = 22 if circuit == 'film22' else 47
    diff = np.abs(plus - minus)
    cm_upper = (plus + minus)/2 - rail
    row = dict(network=circuit, fall_ms=fall_ms, initial_cap_V=float(cap[0]),
               stored_gain_cap_J=float(.5*capacitance*1e-6*cap[0]**2),
               peak_plus_above_rail_V=float(max(plus-rail)), peak_minus_above_rail_V=float(max(minus-rail)),
               peak_absolute_diff_V=float(max(diff)), peak_common_mode_above_rail_V=float(max(cm_upper)),
               dry_min_V=float(min(dry)), dry_max_V=float(max(dry)), trace_end_s=float(times[-1]),
               differential_rating_exceeded=bool(max(diff)>16), common_mode_rating_exceeded=bool(max(cm_upper)>0),
               deck_sha256=sha256(netlist.encode()).hexdigest())
    spice.cmd('destroy all')
    return row


def open_feed(base, circuit, rail_uF, bleeder_connected=True):
    # Switch opens after .01 s. Only the PA rail loses its source; +/-15 V remains present.
    feed = f"""VREC src 0 320
Vgate gate 0 PWL(0 1 10m 1 10.001m 0)
Sfeed src supply gate 0 feed_sw
.model feed_sw SW(Ron=0.1 Roff=1e12 Vt=.5 Vh=.01)
Creservoir supply 0 {rail_uF}u
"""
    initial_input = 320/12 if circuit == 'split47' else 160
    feed += (f".nodeset v(supply)=320 v(chiprail8)=320 v(plus)={initial_input} "
             f"v(minus)={initial_input} v(cg)={initial_input} v(preout)=160 v(raw)=160\n")
    if bleeder_connected:
        feed += "Rrailbleed supply 0 360k"
    netlist = replace_line(network(base, circuit), 'VREC supply 0 300', feed)
    spice = pedal.gain.sp
    netlist = netlist.replace('.options method=trap maxord=2', '.options method=gear maxord=2')
    spice.load(netlist)
    names = ('v(plus)', 'v(minus)', 'v(chiprail8)')
    spice.cmd('save ' + ' '.join(names))
    spice.cmd('tran 1m 30 0 1m')
    t = spice.vector('time')
    assert len(t) and t[-1] >= 29.9999, (circuit, rail_uF, t[-1:] , spice.logs[-15:])
    plus, minus, rail = [np.array(spice.vector(n), copy=True) for n in names]
    assert all(np.isfinite(x).all() for x in (plus, minus, rail))
    # Exclude solver initialization before the charged feed is disconnected.
    charged = float(np.interp(.009, t, rail))
    after_open = np.array(t) >= .010001
    assert 319 < charged <= 320 and rail[-1] < charged - 10, (circuit, rail_uF, rail[0], rail[-1], min(rail), max(rail))
    result = dict(network=circuit, reservoir_uF=rail_uF, nominal_bleeder_connected=bleeder_connected, initial_rail_V=charged,
                  stored_rail_J=float(.5*rail_uF*1e-6*charged**2),
                  rail_after_open_V={str(dt):float(np.interp(.010001+dt,t,rail)) for dt in (.001,.1,1,5,10,20)},
                  final_rail_V=float(rail[-1]), peak_common_mode_above_rail_V=float(max(((plus+minus)/2-rail)[after_open])),
                  peak_absolute_diff_V=float(max(abs(plus-minus)[after_open])), trace_end_s=float(t[-1]),
                  deck_sha256=sha256(netlist.encode()).hexdigest())
    spice.cmd('destroy all')
    return result


def run(sic, diode):
    assert sha256(sic.read_bytes()).hexdigest() == pedal.MODEL_SHA
    assert sha256(diode.read_bytes()).hexdigest() == pedal.DIODE_SHA
    with patch.object(pedal.original, 'SPEC', pedal.specification(pedal.PAIR)):
        base = pedal.deck(str(sic), str(diode), pedal.RESISTANCE, pedal.PARTS[3], pedal.PARTS[2],
                          'loaded', 300, 1000, input_caps=pedal.PARTS[:2])
    assert '.temp 85' in base.splitlines()
    rows = [replay(base, circuit, fall_ms) for fall_ms in (1, 10) for circuit in ('original47', 'film22', 'split47')]
    result = dict(checkpoint='CB-159', temperature_C=85, stimulus='320 V charged operating point, silent pedal, stiff rail falls to zero; observe 6 ms beyond the fall. No new protection or internal damage model.',
                  differential_limit_V=16, common_mode_limits='0 V to instantaneous positive rail',
                  base_sha256=sha256(base.encode()).hexdigest(), rows=rows)
    # Cross-check the active four parallel 47 uF footprints, also checked by check_main_capture.py.
    board = (MODULE/'boards/Renegade_Main.kicad_pcb').read_text()
    banks = {}
    for footprint in board.split('(footprint ')[1:]:
        ref = re.search(r'\(property "Reference" "(C80[1-4])"', footprint)
        if ref:
            value = re.search(r'\(property "Value" "(\d+)u ', footprint)
            banks[ref[1]] = int(value[1])
    assert banks == {f'C{i}':47 for i in range(801,805)}, banks
    result['reservoir_components_uF'] = banks
    result['open_feed_scope'] = '30 seconds; silent pedal, switch opens, 360 kohm nominal bleed, retained +/-15 V, no contact arc or capacitor leakage. 44 uF is the historical comparison. The board has 188 uF nominal.'
    result['open_feed'] = [open_feed(base, circuit, cap) for cap in (44,sum(banks.values())) for circuit in ('original47','split47')]
    result['open_feed'].append(open_feed(base, 'split47', sum(banks.values()), bleeder_connected=False))
    assert all(r['common_mode_rating_exceeded'] for r in rows), rows
    assert rows[0]['differential_rating_exceeded'] and rows[2]['stored_gain_cap_J'] < rows[0]['stored_gain_cap_J']/30
    (MODULE/'review/pa-rail-loss.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic_model', type=Path)
    parser.add_argument('diode_model', type=Path)
    args = parser.parse_args()
    run(args.sic_model, args.diode_model)
