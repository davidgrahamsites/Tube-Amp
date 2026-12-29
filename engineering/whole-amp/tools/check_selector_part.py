"""Trace a numbered Kraus & Naimer A372 through the two transformer and fuse circuits."""
from collections import Counter
import json
from pathlib import Path

from check_mains_selector import HAMMOND, TRIAD, connected, winding

SIM = Path(__file__).resolve().parents[1] / 'simulation'

# Manufacturer's 8-pole connection figure, in the order common / position 1 / position 2.
CONTACTS = ((2, 1, 5), (4, 3, 7), (10, 9, 13), (12, 11, 15),
            (18, 17, 21), (20, 19, 23), (26, 25, 29), (28, 27, 31))
# The assignment is a proposed harness. Terminal labels use branch-local L and N.
TERMINALS = {
    'T1': {2: 'B0', 1: 'N', 5: 'A110', 4: 'L', 3: 'A120', 7: 'B110',
           10: 'B120', 9: 'L'},
    'T2': {12: 'B0', 11: 'N', 15: 'A115', 18: 'A115', 17: 'L'},
    'fuses': {20: 'supply', 19: 'F120_in', 23: 'F220_in',
              26: 'load', 25: 'F120_out', 29: 'F220_out'},
}
TYPES = ('position_1', 'position_2', 'open', 'bridge')
CATALOG = 'https://www.krausnaimer.com/fileadmin/user_upload/Kraus_u_Naimer/Pdfcat/'


def terminal_edges(states):
    pairs = []
    for (common, one, two), state in zip(CONTACTS, states, strict=True):
        if state in ('position_1', 'bridge'):
            pairs.append((common, one))
        if state in ('position_2', 'bridge'):
            pairs.append((common, two))
    return pairs


def group_edges(edges, group):
    terminals = TERMINALS[group]
    return [(terminals[a], terminals[b]) for a, b in edges if a in terminals and b in terminals]


def fuse_path(edges):
    wires = group_edges(edges, 'fuses')
    ends = {f'F{v}': (f'F{v}_in', f'F{v}_out') for v in (120, 220)}
    return dict(
        supply_side=sorted(connected('supply', wires) - {'supply'}),
        load_side=sorted(connected('load', wires) - {'load'}),
        conducts_with_one_cartridge={name: 'load' in connected('supply', wires+[pair])
                                     for name, pair in ends.items()},
        conducts_with_no_cartridge='load' in connected('supply', wires),
    )


def assembly(states):
    pairs = terminal_edges(states)
    result = {'closed_terminal_pairs': pairs, 'fuses': fuse_path(pairs)}
    for name, design in (('T1', HAMMOND), ('T2', TRIAD)):
        wires = design['fixed']+group_edges(pairs, name)
        net = {'turns': design['turns'], 'fixed': wires, 'poles': []}
        trial = winding(net, ())
        result[name] = {k: v for k, v in trial.items() if k != 'positions'}
        suffix = '120' if name=='T1' else '115'
        line, neutral = connected('L',wires), connected('N',wires)
        result[name]['full_windings_across_line'] = [w for w in ('A','B')
            if w+'0' in neutral and w+suffix in line]
    return result


def classify(row, setting):
    if any(t['inconsistent_energized_turns'] for t in (row['T1'],row['T2'])):
        return 'incompatible winding connections if supplied'
    fuses = row['fuses']
    fuse_name = f'F{setting}'
    other_fuse = 'F220' if setting==120 else 'F120'
    if fuses['conducts_with_no_cartridge'] or fuses['conducts_with_one_cartridge'][other_fuse]:
        return 'wrong fuse path'
    if not fuses['conducts_with_one_cartridge'][fuse_name]:
        return 'open fuse path'
    if fuses['supply_side']!=[fuse_name+'_in'] or fuses['load_side']!=[fuse_name+'_out']:
        return 'unselected cartridge end connected'
    if not all(row[k]['has_primary_current_path'] for k in ('T1','T2')):
        return 'transformer circuit open'
    expected = (setting, 115 if setting==120 else 230)
    if tuple(row[k]['effective_primary_V'] for k in ('T1','T2')) != expected:
        return 'incorrect effective turns'
    if setting==120 and any(len(row[k]['full_windings_across_line'])!=2 for k in ('T1','T2')):
        return 'one parallel winding disconnected'
    return 'nominal winding and fuse paths'


def main():
    all_pins = [n for pole in CONTACTS for n in pole]
    assert len(set(all_pins))==len(all_pins)==24
    assigned = [n for group in TERMINALS.values() for n in group]
    assert len(set(assigned))==len(assigned)
    assert set(all_pins)-set(assigned)=={13,21,27,28,31}
    legal, faults = {}, []
    for pos, setting in zip(TYPES[:2], (120,220), strict=True):
        states = [pos]*len(CONTACTS)
        legal[setting] = assembly(states)
        assert classify(legal[setting],setting)=='nominal winding and fuse paths'
        for i in range(7):
            for stuck in (s for s in TYPES if s!=pos):
                changed = states.copy()
                changed[i]=stuck
                row = assembly(changed)
                faults.append(dict(setting_V=setting,pole=i+1,injected=stuck,
                                   outcome=classify(row,setting),**row))
    assert any(row['outcome']=='incompatible winding connections if supplied' for row in faults)
    assert all(not row['fuses']['conducts_with_no_cartridge'] for row in faults)
    opened = assembly(['open']*8)
    assert not any(opened[k]['has_primary_current_path'] for k in ('T1','T2'))

    # Model-independent RMS triangle inequality applied to the available load figures.
    # RS-35 values are typical full load data. T2 lacks magnetizing current.
    loads = []
    for mode in json.loads((SIM/'inlet-fuse-screen.json').read_text())['modes']:
        setting = mode['selector_V']
        control = .80 if setting==120 else .55
        t1 = max(mode['T1_rated_low_line_Arms'],mode['T1_overdrive_high_line_Arms'])
        t2 = mode['T2_reflected_load_screen_Arms']
        rated_loss_per_pole = .90
        resistance = rated_loss_per_pole/20**2
        inlet = t1+t2+control
        # Two fuse poles carry total input. Bound all active winding poles by the
        # respective branch current for a nominal, aiding winding connection.
        loss = resistance*(2*inlet**2 + 3*t1**2 + 2*t2**2)
        loads.append(dict(setting_V=setting,T1_A=t1,T2_load_component_A=t2,
                          RS35_typical_full_load_A=control,inlet_component_sum_A=inlet,
                          inferred_per_pole_ohm=resistance,estimated_seven_pole_loss_W=loss))
    report = dict(checkpoint='CB-325',hardware_verified=False,part='Kraus & Naimer CA10 A372-600 E',
                  contacts_common_1_2=CONTACTS,assigned_terminals=TERMINALS,
                  unused_terminals=[13,21,27,28,31],normal=legal,single_contact_states=faults,
                  outcome_counts=dict(Counter(r['outcome'] for r in faults)),load_screen=loads,
                  dimensions_mm=dict(face_square=48,body_width_B=43,L_at_eight_stages=98.2,M=4.5,
                                     panel_to_rear_end=98.2+4.5,max_panel_thickness=4),
                  sources=dict(contacts=CATALOG+'Switch_wiring_diagrams_pocketbook/Schaltungsbuch.pdf#page=58',
                               part=CATALOG+'Local/AUS/Short_form_catalogue.pdf#page=8',
                               dimensions=CATALOG+'Local/AUS/Short_form_catalogue.pdf#page=34',
                               ratings=CATALOG+'Local/GB/Control_Load_Switches_Cat.pdf#page=6'),
                  limits='Unpowered static topology and load components only. Failed pole classification uses equal volts per turn; the 120 V paths also need both full windings across the line. No internal bridge, arc, load sharing, fault clearing, terminal guarding or installed recess proof.')
    (SIM/'mains-selector-part.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
