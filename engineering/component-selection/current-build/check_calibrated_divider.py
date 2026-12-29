"""Recalculate the four 1 kHz Mable divider limits in upper-divider-response.json."""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODULE = ROOT / 'engineering/whole-amp/three-board-layout'
SIM = MODULE.parent / 'simulation'
sys.path.insert(0, str(MODULE / 'tools'))
from check_pedal_loop import CLI, circuit, simulate, sp
from check_selector_gain import replace_values
from check_return_output_feedback import loaded_winding_drive
from main_selector import CHANNELS

SCHEMATIC = MODULE / 'boards/Renegade_Main.kicad_sch'
SOURCE = SIM / 'mable-return-gain-trim.json'
PEDAL = SIM / 'return-bridge-gain-trim.json'
WINDOW = SIM / 'transformer-return-window.json'
RECEIPT = HERE / 'upper-divider-response.json'
HOT_C = 85


def read(path):
    return json.loads(path.read_text())


def limits(nominal, signed_direction, tolerance, ppm, reference_C):
    return (nominal * (1 + signed_direction * tolerance)
            * (1 + signed_direction * ppm * 1e-6 * (HOT_C - reference_C)))


def corner_values(direction, upper_tolerance, upper_ppm, upper_reference_C, ground_leg):
    upper = limits(3.30e6, -direction, upper_tolerance, upper_ppm, upper_reference_C)
    lower = limits(221e3, direction, 0.001, 25, 25)
    bias = limits(1.18e6, direction, 0.01, 100, 25)
    changes = {'R909': str(ground_leg)}
    for channel in CHANNELS.values():
        changes.update(dict.fromkeys(channel['upper'], str(upper)))
        changes.update(dict.fromkeys(channel['lower'], str(lower)))
        changes[channel['bias']] = str(bias)
    return changes


def run_pair(model, channel, source_ohm):
    # Reuse the frozen selector simulator and change only its pedal stimulus amplitude.
    # The normal jack uses a 0.10 Ω contact. The external source has 100 Ω in series.
    original_load = sp.load

    def load_with_calibration_source(deck):
        original = 'Vpedal pedal 0 DC 0 AC 0 SIN(0 1 1000)'
        assert deck.count(original) == 1
        original_load(deck.replace(original, 'Vpedal pedal 0 DC 0 AC 0 SIN(0 1.35 1000)'))

    with patch.object(sp, 'load', load_with_calibration_source):
        normal = simulate(model, channel, 'normal', 1000, source_ohm, temperature=HOT_C)
        pedal = simulate(model, channel, 'return_plug', 1000, source_ohm, temperature=HOT_C)
    return normal, pedal


def calibrated_rows():
    pedal_reference = read(PEDAL)
    trim = read(SOURCE)
    target = trim['Mable_targets']['midpoint']
    midpoint = target['JR1_Vpk']
    floor, ceiling = pedal_reference['full_JR1_limits_Vpk']
    load, = (r for r in read(WINDOW)['loads'] if r['state'] == 'active' and r['Hz'] == 1000)
    reference, = (r for r in pedal_reference['runs'] if r['component_pattern'] is None
                  and r['reverb'] == 'active' and r['bridge_db'] == 20)
    loaded_pedal_tip = reference['strong_level']['fundamentals_Vpk']['tip']
    winding = trim['model']
    bridge_at_one_volt, *_ = loaded_winding_drive(
        1000, 1., complex(*load['transfer']), complex(*load['admittance_S']), winding['ratio'],
        winding['high_r_ohm'], winding['low_r_ohm'], winding['assumed_low_H'], winding['leakage_low_uH'] * 1e-6)
    transfer = 1 / bridge_at_one_volt
    assert math.isclose(abs(transfer), trim['Mable_JR1_per_bridge_differential_V_per_V'], rel_tol=1e-12)
    with tempfile.TemporaryDirectory() as work:
        xml = Path(work) / 'native.xml'
        subprocess.run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', xml, SCHEMATIC], check=True)
        native = circuit(xml)
    assert native['checkpoint'] == 'CB-152'
    routes = []
    for name, tolerance, ppm, reference_C in [('precision_0.1pct_25ppm', .001, 25, 25),
                                              ('native_Vishay_1pct_100ppm', .01, 100, 20)]:
        cases = []
        for side, channel, source_ohm, direction in [('low', 'clean', 100000, -1), ('high', 'dirty', 1, 1)]:
            changes = corner_values(direction, tolerance, ppm, reference_C, target['required_ground_leg_ohm'])
            normal, pedal = run_pair(replace_values(native, changes), channel, source_ohm)
            ratio = normal['low_gain_out_Vpk'] / pedal['low_gain_out_Vpk']
            predicted = midpoint * ratio
            independent = midpoint * normal['return_Vpk'] / loaded_pedal_tip
            assert abs(predicted - independent) < .015
            cases.append(dict(output_corner=side, channel=channel, source_ohm=source_ohm,
                              upper_ohm=float(changes['R901']), lower_ohm=float(changes['R904']), bias_ohm=float(changes['R906']),
                              normal_J4_tip_Vpk=normal['return_Vpk'], matched_pedal_J4_tip_Vpk=pedal['return_Vpk'],
                              normal_U901_Vpk=normal['low_gain_out_Vpk'], matched_pedal_U901_Vpk=pedal['low_gain_out_Vpk'],
                              ratio_normal_to_pedal_at_U901=ratio, predicted_bridge_differential_Vpk=predicted/abs(transfer),
                              predicted_JR1_Vpk=predicted, JR1_from_archived_loaded_tip_reference_Vpk=independent,
                              margin_to_nearest_limit_Vpk=min(predicted-floor, ceiling-predicted)))
        ratios = [row['ratio_normal_to_pedal_at_U901'] for row in cases]
        calibration_band = [floor / min(ratios), ceiling / max(ratios)]
        routes.append(dict(upper_grade=name, upper_tolerance_pct=100*tolerance, upper_TCR_ppm_per_C=ppm,
                           upper_reference_C=reference_C, lower_and_bias_reference_C=25, cases=cases,
                           pedal_JR1_setting_permitting_both_normalled_limits_Vpk=calibration_band))
    return routes


if __name__ == '__main__':
    receipt = read(RECEIPT)
    receipt['current_Mable_1kHz']['routes'] = calibrated_rows()
    for path in (SOURCE, WINDOW, PEDAL, Path(__file__).resolve(), MODULE.parent / 'tools/check_return_output_feedback.py',
                 MODULE.parent / 'tools/check_mable_return_gain_trim.py',
                 MODULE / 'tools/main_selector.py', MODULE / 'tools/check_pedal_loop.py', MODULE / 'tools/check_selector_gain.py'):
        receipt['source_sha256'][str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
