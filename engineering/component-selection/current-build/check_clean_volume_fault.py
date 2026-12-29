"""Check the clean channel's settled pot voltage for distinct C6 and C2 shorts."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
AMP = HERE.parents[1] / 'whole-amp'
SIM = AMP / 'simulation'
DECK = AMP / 'effects-loop/results/guard-heavy-clean-320-5000.cir'
MODEL = SIM / 'models/dm12ax7s.inc'
BOARD = AMP / 'three-board-layout/boards/Renegade_Main.kicad_sch'
PANEL = AMP / 'mechanical/review/panel-pot-interface.csv'
PASS = SIM / 'preamp-start-pass.json'
GUARD = SIM / 'preamp-cut-driver.json'
HISTORICAL = SIM / 'mixer-fault-paths.json'
sys.path.insert(0, str(AMP / 'tools'))


def check_native():
    with TemporaryDirectory() as temp:
        output = Path(temp) / 'main.xml'
        subprocess.run(['/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli', 'sch',
                        'export', 'netlist', '--format', 'kicadxml', '-o', str(output),
                        str(BOARD)], check=True)
        tree = ET.parse(output)
    pins = {(p.get('ref'), p.get('pin')): net.get('name') for net in tree.findall('.//nets/net')
            for p in net.findall('node')}
    expected = {'C6': ('CL_P2', 'CLEAN_OUT'), 'R7': ('B_EARLY', 'CL_P2'),
                'C2': ('CL_P1', 'CL_TREBLE_TOP'), 'R4': ('B_EARLY', 'CL_P1'),
                'R5': ('CL_P1', 'CL_TONE'),
                'C3': ('CL_TONE', 'CL_BASS_TOP'), 'C4': ('CL_TONE', 'CL_BASS_BOTTOM'),
                'R6': ('CL_BASS_BOTTOM', 'GND'), 'R43': ('CLEAN_OUT', 'GND'),
                'R901': ('CLEAN_OUT', 'CLN_DIV_N1'), 'R902': ('CLN_DIV_N1', 'CLN_DIV_N2'),
                'R903': ('CLN_DIV_N2', 'CLN_TAP'), 'R904': ('CLN_TAP', 'GND'),
                'R905': ('CLN_TAP', 'GND')}
    assert all(tuple(pins[ref, pin] for pin in ('1', '2')) == nets for ref, nets in expected.items())
    values = {c.get('ref'): c.findtext('value') for c in tree.findall('.//components/comp')}
    assert [values[r] for r in ('R4','R6','R7','R43','R901','R902','R903','R904','R905')] == [
        '100k','15k','100k','10M','3.3M','3.3M','3.3M','221k','221k']
    with PANEL.open() as stream:
        controls = {ref: {} for ref in ('RV1', 'RV2', 'RV3')}
        for row in csv.DictReader(stream):
            if row['reference'] in controls:
                controls[row['reference']][row['terminal_number']] = row['net']
    assert controls['RV3'] == {'1':'CL_TREBLE_W','2':'CL_G2','3':'GND'}
    return controls


def c6_operating_point(rail, fault):
    import spice_runtime as sp
    source = DECK.read_text().splitlines()
    section = source[source.index('XV1_1 CL_P1 CL_IN CL_K1 12AX7A'):
                     source.index('C6 CL_P2 CLEAN_OUT 4.7000000000000004e-08')+1]
    assert 'XV1_6 CL_P2 CL_G2 CL_K2 12AX7A' in section
    resistors = [line.split() for line in section if line.startswith(('RV1','RV2','RV3'))]
    lines = ['Clean channel settled voltage', f'.include "{MODEL}"',
             f'Vearly B_EARLY 0 {rail}', 'Vinput CL_IN 0 0', *section,
             'R43 CLEAN_OUT 0 10meg','R901 CLEAN_OUT n1 3.3meg','R902 n1 n2 3.3meg',
             'R903 n2 tap 3.3meg','R904 tap 0 221k','R905 tap 0 221k']
    if fault:
        lines.append('Rshort CL_P2 CLEAN_OUT 0.1')
    sp.load('\n'.join(lines+['.end']))
    sp.cmd('op')

    def voltage(node):
        return 0.0 if node == '0' else float(sp.vector(f'v({node.lower()})')[-1])

    power = {ref: 0.0 for ref in ('RV1', 'RV2', 'RV3')}
    for name, left, right, value in resistors:
        power[name[:3]] += (voltage(left)-voltage(right))**2 / float(value)
    assert voltage('CL_G2')-voltage('CL_K2') < -.2
    assert max(power.values()) < 1e-15
    return {'C6_short':fault, 'early_V':rail, 'CL_P2_V':voltage('CL_P2'),
            'CLEAN_OUT_V':voltage('CLEAN_OUT'), 'V1B_grid_to_cathode_V':voltage('CL_G2')-voltage('CL_K2'),
            'RV3_end_to_end_V':voltage('CL_TREBLE_W'), 'pot_track_W':power}


def c2_cold(rail, plate_feed=100000., treble=250000., bass=1e6, volume=1e6, foot=15000.):
    ground_branch = treble+bass+foot
    track_v = rail/(1+plate_feed*(1/volume+1/ground_branch))
    assert abs((rail-track_v)/plate_feed - track_v/volume - track_v/ground_branch) < 1e-15
    return {'early_V':rail, 'R4_ohm':plate_feed, 'RV1_ohm':treble, 'RV2_ohm':bass,
            'RV3_ohm':volume, 'R6_ohm':foot, 'RV3_end_to_end_V':track_v, 'RV3_track_W':track_v**2/volume}


def main():
    controls = check_native()
    startup = json.loads(PASS.read_text())
    rails = {r['name']:r['pass']['end_early_V'] for r in startup['runs'] if 'to regulation' in r['name']}
    rail = max(rails.values())
    guard = json.loads(GUARD.read_text())['bounded_pre_peak_V']
    old = json.loads(HISTORICAL.read_text())
    rows = [c6_operating_point(rv, fault) for rv in (rail,guard) for fault in (False, True)]
    c2 = {'CB482_highest_of_two_endpoints':c2_cold(rail),'CB338_precautionary_envelope':c2_cold(guard),
          'envelope_voltage_tolerance_sensitivity':c2_cold(guard,96800,325000,1300000,1300000,15480),
          'envelope_power_tolerance_sensitivity':c2_cold(guard,96800,325000,1300000,700000,15480)}
    data = {'checkpoint':'CB-493', 'hardware_verified':False, 'panel_terminals':controls,
            'CB482_regulated_start_endpoints_early_V':rails,'CB338_B_PRE_bounded_peak_V':guard,
            'old_CB334':{'assumed_B_EARLY_V':old['C6_rail_trial_V'],
                         'cold_CLEAN_OUT_V':old['clean_divider'][0]['raw_clean_V'],
                         'scope':'Earlier high-line parked source with tube current omitted. This voltage belonged to the output of C6.'},
            'C6_settled_DC':rows,
            'C6_interpretation':'C6 connects V1B plate to the raw SEND divider. The panel controls feed V1B grid. With healthy C2/C3/C4 open at DC, the passive pot network terminates at ground. The model grid current is zero when grid-to-cathode voltage is below −0.2 V, as the operating points confirm. With a cold non-emitting valve the network also has no DC source. These conclusions apply across pot settings because changing resistance cannot inject a voltage. Plate-to-grid capacitance can carry a transient. Physical valve grid leakage, cap leakage and audio waveform heating are outside this settled-DC calculation.',
            'C2_separate_fault':c2,
            'tolerance_and_heat':'Under these cold, full-treble conditions voltage rises as RV3 and the parallel ground branch increase and R4 falls. For fixed ground branch, the Thevenin source resistance is R4 in parallel with that branch, below 100 kΩ. All trial RV3 values exceed this resistance, so the greatest RV3 watts occur at the smallest RV3. The higher-voltage and higher-power corners are separate rows. The 30% track sensitivity covers the ±20% distributor field and the ±30% Alpha A1M customer drawing. That customer sheet lists 0.25 W at 0–50 °C and a 10–25% resistance fraction at mechanical mid-travel. Check the supplied 3LA rating, temperature derating and partial-track/wiper limits at actual cabinet temperature. Whole-track watts, voltage withstand, and allowable DC operating voltage are separate checks.',
            'C2_conditions':'C2 alone shorted. At maximum treble the volume top is strapped to V1A plate through the treble wiper. Maximum bass resistance gives the lightest ground load. Omit valve plate and grid currents for a cold upper-voltage screen, with intact other capacitors. R4 feeds RV3 in parallel with RV1 + RV2 + R6. A fixed early voltage omits droop across R17. The higher scenario applies the CB-338 conditional B_PRE guard ceiling to B_EARLY, assuming a cold discharged start, the passive R17/C12 branch and no independent early-rail energy source. The two CB-482 startup endpoints do not establish an installed maximum. Sensitivity uses ±30% pot tracks and ±3.2% fixed resistors, not guaranteed supplied tolerances. This cold calculation does not bound heating at a conducting wiper or establish a tube-amp DC rating.',
            'decision':'C6 short alone does not place plate DC across RV3, RV1 or RV2. A sample can be used for fit and a low-voltage control check. C2 short can exceed 250 V DC across the nominal RV3 at the conditional rail envelope. The Alpha sheet specifies 250 V AC operation and 500 V AC dielectric test. Confirm actual DC track and insulation limits and the fitted stress before approving the installed clean control. Other independent faults and short transients remain outside this test.',
            'manufacturer':'https://www.taiwanalpha.com/downloads?id=104&target=products',
            'A1M_customer_sheet':'https://cdnimages.opentip.com/Docs/CED/r-va1ma_specification_sheet.pdf',
            'source_sha256':{str(p.relative_to(AMP.parent.parent)):sha256(p.read_bytes()).hexdigest() for p in (DECK,MODEL,BOARD,PANEL,PASS,GUARD,HISTORICAL)}}
    (HERE/'clean-volume-fault-screen.json').write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
