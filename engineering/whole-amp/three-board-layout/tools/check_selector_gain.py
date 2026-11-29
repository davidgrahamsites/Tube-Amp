"""Replay normal-return and shorted-jack gain against the exported Main schematic."""
import hashlib
from itertools import product
import json
from pathlib import Path
import subprocess
import tempfile

from check_pedal_loop import CLI, MODULE, MODEL, circuit, simulate
from main_selector import BIAS_MPN, CHANNELS


def replace_values(source, overrides):
    """Edit the value field only. Preserve devices and connectivity from the XML export."""
    changed = {}
    devices = []
    for line in source['devices']:
        words = line.split()
        ref = words[0]
        if ref in overrides:
            changed[ref] = words[-1]
            words[-1] = overrides[ref]
        devices.append(' '.join(words))
    assert changed.keys() == overrides.keys(), changed
    return dict(source, devices=devices)


def bounds(c, temperature):
    rows = [simulate(c, ch, 'normal', hz, rs, temperature=temperature)
            for ch, hz, rs in product(CHANNELS, (1000, 20000), (1, 100000))]
    return dict(temperature_C=temperature, cases=rows,
                min_Vpk=min(r['low_gain_out_Vpk'] for r in rows),
                max_Vpk=max(r['low_gain_out_Vpk'] for r in rows),
                failures=[r for r in rows if not 6.4 < r['low_gain_out_Vpk'] < 6.6])


def run():
    src = MODULE/'boards/Renegade_Main.kicad_sch'
    with tempfile.TemporaryDirectory() as scratch:
        xml = Path(scratch)/'selector.xml'
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(src)],check=True)
        active = circuit(xml)
    assert active['checkpoint'] == 'CB-152'
    bias = [ch['bias'] for ch in CHANNELS.values()]
    upper = [ref for ch in CHANNELS.values() for ref in ch['upper']]
    normal = [bounds(active, t) for t in (25, 85)]
    old = bounds(replace_values(active, dict.fromkeys(bias, '1meg')), 25)
    assert len(old['failures']) == 3 and not any(r['failures'] for r in normal)
    deviations = []
    for delta in (-.01,.01):
        change = {ref: str(3.3e6*(1+delta)) for ref in upper}
        corner = bounds(replace_values(active, change), 85)
        assert corner['failures'], (delta, corner)
        deviations.append(dict(upper_deviation_pct=100*delta, **corner))
    pedal = [simulate(active, ch, mode, hz, 100000, temperature=85)
             for ch, mode, hz in product(CHANNELS, ('return_plug','send_short'), (1000,20000))]
    for r in pedal:
        if r['mode']=='return_plug':
            assert 4.75 < r['low_gain_out_Vpk'] < 4.86, r
        else:
            assert r['send_Vpk'] < .001 and 6.4 < r['low_gain_out_Vpk'] < 6.6,r
    parts = 'https://www.yageogroup.com/component-documentation/download/specsheet/'+BIAS_MPN
    return dict(checkpoint='CB-152',bias_part=BIAS_MPN,manufacturer_sheet=parts,
                model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                schematic_sha256=hashlib.sha256((MODULE/'main-sheets/main_pedal_loop.kicad_sch').read_bytes()).hexdigest(),
                nominal=normal, previous_bias_control=old, upper_resistance_limits=deviations,
                hot_jack_modes=pedal, tolerance_window_met=False, hardware_verified=False,
                limits='Nominal ±15 V; 135 V peak, selected source only; macromodel temperature, nominal passives. '
                       'Each tolerance control changes only the six upper resistors. Other component variation, drift, '
                       'stray capacitance, physical wiring and the proposed transfer mute remain outside this test.')


if __name__ == '__main__':
    (MODULE/'review/selector-gain.json').write_text(json.dumps(run(),indent=2)+'\n')
