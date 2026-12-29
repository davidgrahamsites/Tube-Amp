"""Size R616 against forced drive, then check its native mixer, clamp and footprint."""
import importlib.util
from itertools import product
import json
from math import exp, log10
from pathlib import Path
import re

import numpy as np

SIM = Path(__file__).resolve().parents[1]/'simulation'
AMP = SIM.parent
LEGACY = AMP/'reverb-600/wet-protection'
CIRCUIT = AMP/'reverb-600/circuit.json'
BOARD = AMP/'three-board-layout/boards/Renegade_Reverb.kicad_pcb'
PART = 'PR01000105600JA500'


def mixer_model():
    # Reuse the earlier nodal and clamp equations. Read the current component
    # contract separately because its board revision advanced after VAL-067.
    spec = importlib.util.spec_from_file_location('wet_protection_analysis', LEGACY/'tools/analyze.py')
    analysis = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(analysis)
    parts = {row['reference']: row for row in json.loads(CIRCUIT.read_text())['components']}
    values = {}
    for ref, nodes in {
        'R7':('B_EARLY','CL_P2'), 'R43':('CLEAN_OUT','GND'), 'R24':('MIX_OUT','GND'),
        'R612':('FX_RETURN','MIX_OUT'), 'R618':('WET_AC','MIX_OUT'), 'R617':('WET_AC','GND'),
        'R616':('OUT_BUF','OUT_AC'), 'C607':('OUT_AC','WET_AC'), 'C601':('FX_RETURN','IN_AC'),
        'R601':('IN_AC','SEND_IN'), 'R602':('SEND_IN','GND'),
    }.items():
        row = parts[ref]
        assert (row['pins']['1'],row['pins']['2']) == nodes
        number, unit = re.fullmatch(r'([\d.]+)([Mkun]?)', row['value']).groups()
        values[ref] = float(number)*{'':1, 'M':1e6, 'k':1e3, 'u':1e-6, 'n':1e-9}[unit]
    for ref, node in (('D603','WET_AC'),('D604','GND')):
        assert parts[ref]['value']=='BZX55C27' and parts[ref]['pins']=={'1':node,'2':'WET_Z_JOIN'}
    assert values['R616']==100 and values['C607']==1e-6
    return analysis, values


def footprint():
    matches = [s for s in BOARD.read_text().split('\n\t(footprint "')[1:]
               if '(property "Reference" "R616"' in s]
    entry, = matches
    name = entry.split('"',1)[0]
    assert name=='Renegade_Selected:Vishay_PR01_P12.7'
    pads = re.findall(r'\(pad "([12])" thru_hole \w+\s+\(at ([.\d]+) 0[^)]*\)\s+'
                      r'\(size ([.\d]+) ([.\d]+)\)\s+\(drill ([.\d]+)\)',entry)
    assert pads==[('1','0','1.8','1.8','0.9'),('2','12.7','1.8','1.8','0.9')]
    return dict(name=name, pitch_mm=12.7, hole_mm=.9, pad_mm=1.8, maximum_lead_mm=.63,
                max_body_length_mm=6.5, max_diameter_mm=2.5, max_length_including_caps_mm=8.)


def audio(analysis, values, bounds, contract):
    freqs = sorted({20., 82.4, 1000., 20000., *np.geomspace(20.,20000.,31).tolist()})
    extremes = {}
    trials = 0
    peak_wet = 0.
    for hz, source, cap, coupling, added_load, wet_drive, r in product(
            freqs, (1000.,2724.,40000.,200000.), contract['candidate']['pair_capacitance_screen_F'],
            (.9e-6,1.1e-6), (None,100000.), (False,True), bounds):
        components = values.copy()
        if added_load:
            components['R24'] = 1/(1/values['R24']+1/added_load)
        original = analysis.ac(components,hz,source,cap,wet_drive,coupling)[1]
        original_bare = analysis.ac(components,hz,source,0,wet_drive,coupling)[1]
        revised = dict(components,R616=r)
        response = analysis.ac(revised,hz,source,cap,wet_drive,coupling)
        changed = response[1]
        if wet_drive:
            dry = analysis.ac(revised,hz,source,cap,False,coupling)
            peak_wet = max(peak_wet,abs(response[2])*contract['ac']['wet_peak_V']+
                           abs(dry[2])*contract['ac']['dry_peak_V'])
        for label,reference in (('installed_clamp',original),('without_clamp_capacitance',original_bare)):
            delta = 20*log10(abs(changed/reference))
            if label not in extremes or abs(delta)>abs(extremes[label]['delta_dB']):
                extremes[label] = dict(delta_dB=delta,frequency_Hz=hz,source_ohm=source,
                    extra_mixer_load_ohm=added_load,wet_drive=wet_drive,clamp_F=cap,C607_F=coupling,R616_ohm=r)
        trials += 1
    # Vary the other passive resistor values independently at the limiting frequency,
    # source and load for each comparison. Change the same parts in both networks.
    resistor_refs = ('R24','R612','R617','R618','R601','R602')
    corners = {}
    for label, row in extremes.items():
        for signs in product((-.01,.01),repeat=len(resistor_refs)):
            components = dict(values,**{ref:values[ref]*(1+e) for ref,e in zip(resistor_refs,signs)})
            if row['extra_mixer_load_ohm']:
                components['R24'] = 1/(1/components['R24']+1/row['extra_mixer_load_ohm'])
            hz, source, cap = row['frequency_Hz'], row['source_ohm'], row['clamp_F']
            drive, coupling = row['wet_drive'], row['C607_F']
            reference_cap = cap if label=='installed_clamp' else 0
            before = analysis.ac(components,hz,source,reference_cap,drive,coupling)[1]
            after = analysis.ac(dict(components,R616=row['R616_ohm']),hz,source,cap,drive,coupling)[1]
            delta = 20*log10(abs(after/before))
            if label not in corners or abs(delta)>abs(corners[label]['delta_dB']):
                corners[label] = dict(delta_dB=delta,resistor_fractions=dict(zip(resistor_refs,signs)))
    return dict(trials=trials,worst_by_reference=extremes,limiting_point_tolerance_trials=128,
                limiting_point_worst=corners,maximum_play_WET_AC_peak_V=peak_wet,
                limit_dB=contract['ac']['gain_change_limit_dB'])


def clamp_and_pulse(analysis, values, bounds, contract):
    # A shorted C6 feeds the existing, high-impedance dry path. C607 is open at DC.
    refs = ('R7','R43','R612','R24','R618','R617')
    groups = []
    for band, supply in product((.01,.032), (267.11,400.,450.)):
        rows = []
        for signs, threshold in product(product((-band,band),repeat=len(refs)),
                                        contract['candidate']['clamp_threshold_screen_V']):
            corner = dict(values,**{ref:values[ref]*(1+error) for ref,error in zip(refs,signs)})
            rows.append(analysis.dc(corner,supply,threshold,contract['candidate']['slope_screen_ohm']))
        groups.append(dict(supply_V=supply, resistor_fraction=band,cases=len(rows),
                           **{k:max(row[k] for row in rows) for k in ('wet_V','R618_V','R618_W','pair_W')}))
    initial_tolerances = [row for row in groups if row['resistor_fraction']==.01]
    wet = max(row['wet_V'] for row in groups)
    # The wet node can be charged to the clamp limit while OUT_BUF is at one extreme.
    # Then the output can change polarity as K3 closes. Hold the new level for this pulse.
    step = wet+2*20.
    dry = 450/(values['R618']*(1-.032))
    step += dry*1.  # 1 ohm contact, residual contribution from the dry branch
    rlow, rhigh = bounds
    tau = (rhigh+1)*1.1e-6
    initial = step**2/rlow
    return dict(dc_cases=sum(row['cases'] for row in groups),dc_groups=groups,DC_max_WET_AC_V=wet,
                initial_tolerance_R618_V=max(r['R618_V'] for r in initial_tolerances),
                DC_max_R618_V=max(r['R618_V'] for r in groups),DC_max_R618_W=max(r['R618_W'] for r in groups),
                DC_max_zener_pair_W=max(r['pair_W'] for r in groups),
                step_bound_V=step,capacitor_branch_peak_A=step/rlow,added_dry_A=dry,
                initial_resistor_W=initial,max_time_constant_s=tau,resistor_W_after_1ms=initial*exp(-2*.001/tau),
                isolated_event_J=.5*1.1e-6*step**2,max_direct_clamp_capacitive_J=.5e-9*wet**2,
                curve_trial=dict(max_pulse_W=50.,duration_s=.001,period_s=1.,local_ambient_C=70.))


def main():
    analysis, values = mixer_model()
    contract = json.loads((LEGACY/'contract.json').read_text())
    bounds = [(560*.95*(1-250e-6*180)*.95)-.1, (560*1.05*(1+250e-6*180)*1.05)+.1]
    # 205 °C is the PR01 hot-spot limit. The drift term is the manufacturer's 1000 h test allowance.
    allowed = (200-85)/(200-70)
    heat = []
    for voltage in (16.,18.,20.):
        # Unit-gain upper bound for the series RC high-pass with K3 closed.
        # Reserve 1 mV for the independent high-impedance dry feed across 1 ohm.
        power = (voltage+.001)**2/bounds[0]
        heat.append(dict(peak_drive_V=voltage,any_periodic_waveform_W=power,
                         sine_W=(voltage/2**.5+.001)**2/bounds[0],room_at_85C_W=allowed-power,
                         estimated_hotspot_at_85C_C=85+135*power))
    report = dict(checkpoint='CB-332', hardware_verified=False, resistor=PART,
        resistance_bounds_ohm=bounds, power_rating_W_at_85C=allowed, heat=heat,
        footprint=footprint(),audio=audio(analysis,values,bounds,contract),
        clamp=clamp_and_pulse(analysis,values,bounds,contract),
        sources=['https://www.vishay.com/docs/28729/pr010203.pdf', 'reverb-600/wet-protection/contract.json'],
        input_sha256={str(p.relative_to(AMP)):analysis.sha(p) for p in
                      (CIRCUIT, BOARD, LEGACY/'tools/analyze.py', LEGACY/'contract.json', LEGACY/'sources/Vishay-PR01.pdf')},
        scope='Closed final wet contact and bounded OUT_BUF drive. Installed pad/lead cooling and contact bounce/life '
              'need a prototype. The optional 450 V C6-short case extends the historical 400 V envelope. '
              'The 1000 h drift allowance is a sensitivity, not a lifetime limit.')
    assert all(row['room_at_85C_W']>0 for row in heat)
    assert report['clamp']['initial_tolerance_R618_V']<350<report['clamp']['DC_max_R618_V']
    assert report['clamp']['DC_max_R618_W']<.6
    assert all(abs(row['delta_dB'])<report['audio']['limit_dB'] for row in report['audio']['worst_by_reference'].values())
    assert all(abs(row['delta_dB'])<report['audio']['limit_dB'] for row in report['audio']['limiting_point_worst'].values())
    assert report['audio']['maximum_play_WET_AC_peak_V']<contract['candidate']['normal_voltage_peak_allocation_V']
    (SIM/'wet-resistor-part.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
