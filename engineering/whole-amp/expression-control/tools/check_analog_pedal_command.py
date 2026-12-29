"""Run the control-only four-amplifier DC candidate against the settled wet cell."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

MODULE = Path(__file__).resolve().parents[1]
RESULTS = MODULE / 'results'
RUNTIME = MODULE.parent / 'tools'
BASE = RESULTS / 'settled-15-5.cir'
PORT = RESULTS / 'pedal-port-validation.json'
MODEL_URL = 'https://www.ti.com/lit/zip/sbomag1'
MODEL_HASH = '94f6ec5479e928f03403c107df2b67c46a780cc541a2eac5c5e5e923230e2b90'
SUPPLIES = {'nominal': 5, 'lower_gain': 4.75, 'upper_gain': 5.25}
VECTORS = ['v(drive)', 'v(ring)', 'v(tip)', 'v(br)', 'v(bt)', 'v(command)', 'v(target)',
           'v(be)', 'v(bo)', 'v(out)', '@qbi[ic]', 'i(vload)']


def cell(supply):
    # At stationary DC both the audio input coupler and command-smoothing capacitor are open.
    lines = BASE.read_text().splitlines()[1:]
    required = {'VREF ref 0 5', 'VCTRL target 0 5', 'CIN in acin 1u', '.end'}
    assert required.issubset(lines)
    body = [line for line in lines if line not in required]
    return '\n'.join(body) + f'\nVREF ref 0 {supply:g}\n'


def physical_case(pot, x, state='healthy', corner='nominal'):
    return dict(kind='pedal', pot_ohm=pot, position=x, state=state, corner=corner)


def build(case, model, gain):
    kind = case['kind']
    if kind == 'swing':
        polarity = case['polarity']
        # DC differential overdrive, common mode 2.75 V, 10 k to mid-supply.
        ip, im = (2.8, 2.7) if polarity == 'high' else (2.7, 2.8)
        return f'''TLV9062 output swing crosscheck
.include "{model}"
.temp 25
VP rail 0 5.5
VC mid 0 2.75
VPLUS p 0 {ip}
VMINUS m 0 {im}
XAMP p m rail 0 vo TLV9062
RL vo mid 10000
.end
''', ['v(vo)']
    corner = case.get('corner', 'nominal')
    supply = SUPPLIES[corner]
    if kind == 'cell_reference':
        fixed = case['fraction'] * supply
        return 'Ideal DC control endpoint at loaded cell\n' + cell(supply) + f'VCTRL target 0 {fixed}\n.end\n', ['v(target)', '@qbi[ic]', 'v(out)']
    # End resistance applies at each end, cable resistance in all three conductors.
    variant = {'nominal': (0., .1, 0., 2., 1., 1., 1000.),
               'lower_gain': (-.001, 5., 100., 4.5, .99, .999, 1010.),
               'upper_gain': (.001, .1, 0., .1, 1.01, 1.001, 990.)}
    tol, lead, end, ron, pull_factor, excite_factor, feed = variant[corner]
    pot, x, state = case['pot_ohm'], case['position'], case['state']
    # Fixed gain setpoint is explicit. Tracking corners choose opposite signs on each ratio.
    in_r = 10000 * (1-tol)
    out_r = 10000 * gain * (1+tol)
    parts = ['Analog DC pedal command into OPAx134 wet-bias servo', f'.include "{model}"', cell(supply),
             f'RDIVP ref mid {10000*(2-excite_factor)}', f'RDIVN mid 0 {10000*excite_factor}',
             'XEX mid drive ref 0 drive TLV9062', f'RFEED drive rint {feed}',
             f'RSW1 rint ring {ron}', f'RPD tip 0 {47000*pull_factor}', f'RSW2 tip ts {ron}',
             'RPROT ts ti 4700', 'XRING rint br ref 0 br TLV9062', 'XTIP ti bt ref 0 bt TLV9062',
             f'RDIFFP br np {in_r}', f'RPLUSG np 0 {out_r}', f'RDIFFN bt nm {in_r}',
             f'RFB command nm {out_r}', 'XDIFF np nm ref 0 command TLV9062',
             'RFILT command targ 47k', 'VLOAD targ target 0',
             f'RTRACKH high wiper {max(.0005,(1-x)*pot+end)}',
             f'RTRACKL wiper low {max(.0005,x*pot+end)}']
    # Sense the protected internal side of the ring channel, so there is no route around its off isolation.
    for name, a, b, open_fault in [('RLEADH', 'ring', 'high', 'open_ring'),
                                   ('RLEADL', 'low', '0', 'open_sleeve'),
                                   ('RLEADT', 'tip', 'wiper', 'open_tip')]:
        if state != open_fault:
            parts.append(f'{name} {a} {b} {lead}')
    if state.startswith('short_'):
        nodes = {'short_tip_ring': 'tip ring', 'short_tip_sleeve': 'tip 0', 'short_ring_sleeve': 'ring 0'}[state]
        parts.append(f'RFAULT {nodes} .05')
    return '\n'.join(parts + ['.end'])+'\n', VECTORS


def measure(case, model, gain):
    sys.path.insert(0, str(RUNTIME))
    import spice_runtime as sp
    circuit, vectors = build(case, model, gain)
    sp.load(circuit.replace('.end\n', '.options method=gear maxord=2\n.end\n'))
    sp.cmd('save ' + ' '.join(vectors))
    step = case.get('step_s', 1e-5)
    sp.cmd(f'tran {step:g} 0.012 0 {step:g}')
    time = sp.vector('time')
    assert time and time[-1] >= .012*(1-1e-8), sp.logs[-5:]
    start = next(i for i, t in enumerate(time) if t >= .011)
    values = {}
    ripple = {}
    for name in vectors:
        v = sp.vector(name)[start:]
        assert all(math.isfinite(y) for y in v)
        values[name] = v[-1]
        ripple[name] = max(v)-min(v)
    # Test the last millisecond of the zero-input DC equivalent including the downstream bias current.
    assert all(v < (1e-8 if name.startswith(('@','i(')) else 1e-4) for name, v in ripple.items()), ripple
    if case['kind'] == 'pedal':
        rail = SUPPLIES[case['corner']]
        assert -.001 <= values['v(target)'] <= rail+.001
        assert -15 < values['v(bo)'] < 15 and -15 < values['v(out)'] < 15
    return dict(**case, values=values, last_ms_peak_to_peak=ripple, duration_s=time[-1])


def run_case(args):
    case, model, gain = args
    child = subprocess.run([sys.executable, __file__, '--case',json.dumps(case),'--model',str(model),
                            '--gain',str(gain)],capture_output=True, text=True, timeout=40)
    if child.returncode:
        raise RuntimeError(f'{case}\n{child.stderr[-1300:]}')
    return json.loads(child.stdout)


def main(model_archive):
    baseline = json.loads(PORT.read_text())
    gain = baseline['analog_comparison']['gain_V_per_V']
    archive = Path(model_archive).read_bytes() if model_archive else urlopen(MODEL_URL, timeout=30).read()
    raw = ZipFile(BytesIO(archive)).read('tlv9062.lib')
    assert sha256(raw).hexdigest()==MODEL_HASH, 'Unreviewed TI model revision'
    cases = [physical_case(pot,x,corner=corner) for corner in SUPPLIES for pot in (8000,10000,12000) for x in (0,.5,1)]
    for fault in ('open_tip','open_ring','open_sleeve','short_tip_ring','short_tip_sleeve','short_ring_sleeve'):
        cases.extend(physical_case(10000,x,fault) for x in (0,.5,1))
    cases += [dict(kind='cell_reference',corner=corner,fraction=fraction) for corner in SUPPLIES for fraction in (0,1)]
    cases += [dict(kind='swing',polarity=polarity) for polarity in ('high','low')]
    cases += [dict(**physical_case(10000,x),step_s=5e-6) for x in (0,.5,1)]
    with tempfile.TemporaryDirectory() as folder:
        model = Path(folder)/'tlv9062.lib'
        model.write_bytes(raw)
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(run_case, [(c,model,gain) for c in cases]))
    for x in (0,.5,1):
        first, refined = [r for r in rows if r['kind']=='pedal' and r['state']=='healthy' and r['corner']=='nominal' and r['pot_ohm']==10000 and r['position']==x]
        assert abs(first['values']['v(target)']-refined['values']['v(target)']) < 1e-4
    refs = {(r['corner'], r['fraction']):abs(r['values']['@qbi[ic]']) for r in rows if r['kind']=='cell_reference'}
    for r in rows:
        if r['kind']=='pedal':
            low, high = refs[(r['corner'],1)], refs[(r['corner'],0)]
            r['wet_bias_fraction_of_same_rail_endpoints']=(abs(r['values']['@qbi[ic]'])-low)/(high-low)
    swing = [r for r in rows if r['kind']=='swing']
    headroom = [5.5-r['values']['v(vo)'] if r['polarity']=='high' else r['values']['v(vo)'] for r in swing]
    receipt = dict(checkpoint='CB-450 analog follow-up', bench_verified=False, native_adoption=False,
        circuit='Two dual TLV9062 packages on the shared VREF, four channels for 10k/10k buffered excitation, protected ring and tip followers, and differential amplifier. 1k excitation limiter, two powered TMUX1511 S channels (resistive approximation), jack-side 47k tip pulldown, 4.7k protected-tip input series resistor; sense ring on protected internal D side. Actual matched gain uses 10k and 22.50522594k (ratio target for a matched network/trim). The 47k smoothing resistor connects the output to the existing OPAx134 XBI input; a 1uF smoothing capacitor is open at stationary DC. Only DC control leaves the chassis. The subsequent wet gain applies within the amp.',
        method='ngspice 45.2, intact TI TLV9062 single-channel Rev D macro (four instances), project OPAx134, Diodes MMBT3906 and TI LM13700 models. Wet rails +/-15 V, the TLV supply and wet reference share 4.75, 5 or 5.25 V. Zero audio; DC-open command smoothing and audio input capacitors. 12 ms numerical transient verifies settling after removal of these two slow DC-open branches; last-ms excursions must be below 100 microvolts and 10 nA (each ~0.002% of nominal span); measured excursions stored. Nominal 10k heel/mid/toe rerun at half timestep and compared to 100 microvolts. No physical startup, bandwidth, noise, transient muting or wet-audio dB claim.',
        gain=gain, model_source=MODEL_URL, model_sha256=MODEL_HASH,
        source_urls={'opamp':'https://www.ti.com/lit/ds/symlink/tlv9061.pdf','protecting_switch':'https://www.ti.com/lit/ds/symlink/tmux1511.pdf','pedal':baseline['sources']['pedal']},
        source_hashes={str(p.relative_to(MODULE.parent.parent.parent)):sha256(p.read_bytes()).hexdigest() for p in [Path(__file__), BASE, PORT, MODULE/'models/LM13700.MOD', MODULE/'models/MMBT3906.spice.txt', MODULE.parent.parent/'solid-state-reverb/simulation/models/OPAx134.LIB',RUNTIME/'spice_runtime.py']},
        assumed_corners='8/10/12k are engineering values, not pedal tolerance. Nominal 0.1 ohm/lead, zero added track-end resistance, 2 ohms per switch. Low: 4.75 V, 1010 ohm feed, 4.5 ohm switch, 5 ohm leads, 100 ohm each track end, -1% tip pulldown, division ratio .4995 and matched gain ratios with low 0.1% feedback/high 0.1% inputs. High: 5.25 V, 990 ohm feed, 0.1 ohm switch, 0.1 ohm leads, zero track ends, +1% pulldown, divider .5005 and opposite matching corner. Three selected assemblies, nominal model offsets and ambient 27 C; these are not all independent extreme combinations. Stationary endpoint references at each rail use the same physical downstream models.',
        swing_validation=dict(fixture='5.5 V, 25 C, load 10k to midrail, common-mode 2.75 V, 100 mV differential DC overdrive. TI TLV906x SBOS839N Table 6.10 p.13 lists maximum 20 mV from rails at 10k, 60 mV at 2k.',headroom_high_low_V=headroom,meets_20mV_fixture=all(0<=v<=.020 for v in headroom)),
        powered_off={'opamp_min_operating_supply_V':1.8,'settled_passive_pedal_external_current_A':0,'tmux1511_max_off_leakage_uA_per_protected_S':2,'two_channels_arithmetic_uA':4,'conditions':'Unpowered with both protected TMUX1511 S pins between 0 and 3.6 V and D at 0 V. No intentional independent source in a passive pedal. TI limit is per switch, not measured VREF injection. 5 V externally driven, floating rail, negative transients and power-loss sequencing are outside this bound. TLV9062 macro is outside its 1.8–5.5 V operating domain at 0 V. No dry command can be guaranteed by the difference amp when VREF dies with wet analog rails still energized. K3 must override during supply transition; no measured K3 timing.'},
        limitations='Protected input power-off specification is not an ESD qualification. Ring validity, unplugged panel selection, wet mute, physical cable endpoints and insertion timing are not implemented in this candidate. Open return or grounded ring can request a wet command. A tip–ring short can coincide with legal toe. Wet-bias fraction compares collector currents and does not establish actual audio gain, silence or speaker attenuation.',
    )
    nominal = [r for r in rows if r['kind']=='pedal' and r['corner']=='nominal' and 'step_s' not in r]
    receipt['interpretation'] = {
        'healthy_5V': [dict(pot_ohm=pot,
            heel_mid_toe_loaded_target_V=[r['values']['v(target)'] for r in nominal if r['state']=='healthy' and r['pot_ohm']==pot],
            heel_mid_toe_wet_bias_fraction=[r['wet_bias_fraction_of_same_rail_endpoints'] for r in nominal if r['state']=='healthy' and r['pot_ohm']==pot]) for pot in (8000,10000,12000)],
        'nominal_mid_fault_targets_V': {r['state']:r['values']['v(target)'] for r in nominal if r['pot_ohm']==10000 and r['position']==.5 and r['state']!='healthy'},
        'endpoint_disposition': 'All three 5 V model cases retain wet bias at heel and fall short of the direct 0 V full-wet bias at toe. The 8k pedal has the largest heel error. Fixed gain and op-amp rail saturation do not meet an exact endpoint requirement. No ring-valid override has been implemented: an open sleeve can request substantial wet and a ring-to-sleeve short can request almost full wet.',
        'model_disposition': 'The simulation gives about 51 mV of headroom at both rails in the separate 5.5 V fixture, exceeding the current data sheet 20 mV limit. Interpretation is limited to this historical macro and simulator. Actual rail distance and wet audio attenuation need measurement; the modeled current residual is not a production guarantee.'}
    receipt['cases'] = rows
    receipt['case_count'] = len(rows)
    out = RESULTS/'analog-pedal-command.json'
    tmp = out.with_suffix('.partial')
    tmp.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    tmp.replace(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-archive',help='Optional local TI SBOMAG1 zip')
    parser.add_argument('--case',help=argparse.SUPPRESS)
    parser.add_argument('--model',help=argparse.SUPPRESS)
    parser.add_argument('--gain',type=float,help=argparse.SUPPRESS)
    flags = parser.parse_args()
    if flags.case:
        print(json.dumps(measure(json.loads(flags.case),flags.model,flags.gain),allow_nan=False))
    else:
        main(flags.model_archive)
