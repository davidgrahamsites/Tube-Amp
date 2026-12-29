"""Check the primary winding and isolated fuse paths of a proposed two-position selector."""
from itertools import product
import json
from pathlib import Path

import numpy as np

SIM = Path(__file__).resolve().parents[1] / 'simulation'

# Each throw names its terminals at 120 V and at 220 V. A missing throw is open.
# L and N refer to the ends of that branch's supply, downstream of its own cutoff.
HAMMOND = {
    'turns': [('A0','A110',110), ('A110','A120',10),
              ('B0','B110',110), ('B110','B120',10)],
    'fixed': [('N','A0')],
    'poles': [('B0','N','A110'), ('L','A120','B110'), ('B120','L',None)]}
TRIAD = {
    'turns': [('A0','A115',115), ('B0','B115',115)],
    'fixed': [('N','A0'), ('L','B115')],
    'poles': [('B0','N','A115'), ('A115','L',None)]}
FUSES = [('supply','F120_in','F220_in'), ('load','F120_out','F220_out')]


def contact_edges(poles, positions):
    closed = []
    for (common,low,high),state in zip(poles,positions,strict=True):
        if state in ('low','bridge') and low:
            closed.append((common,low))
        if state in ('high','bridge') and high:
            closed.append((common,high))
    return closed


def connected(start, edges):
    nodes = {start}
    while True:
        expanded = nodes | {b for a,b in edges if a in nodes} | {a for a,b in edges if b in nodes}
        if expanded == nodes:
            return nodes
        nodes = expanded


def winding(network, positions):
    closed = network['fixed'] + contact_edges(network['poles'], positions)
    turns = network['turns']
    terminals = sorted({'N','L'} | {name for start,end,_ in turns for name in (start,end)})
    # Impose one volt between L and N. Both windings must support the same
    # induced volts per nominal turn. Include open-ended tapped sections.
    equations = []
    rhs = []
    def eq(terms, value=0, turns_factor=0):
        row = np.zeros(len(terminals)+1)
        for name,multiplier in terms:
            row[terminals.index(name)] += multiplier
        row[-1] = turns_factor
        equations.append(row)
        rhs.append(value)
    eq([('N',1)])
    eq([('L',1)],1)
    for first,second in closed:
        eq([(first,1),(second,-1)])
    for first,second,count in turns:
        eq([(second,1),(first,-1)],turns_factor=-count)
    # Count only windings reached by a complete ohmic path. An energized
    # parallel winding induces voltage in an idle winding with one lead open.
    copper = [(a,b) for a,b,_ in turns]
    powered = 'N' in connected('L',closed+copper)
    values,_,_,_ = np.linalg.lstsq(equations,rhs,rcond=None)
    inconsistent = bool(np.max(abs(np.asarray(equations) @ values-rhs))>1e-8)
    volts_per_turn = abs(values[-1])
    return dict(positions=positions,has_primary_current_path=powered,
                inconsistent_energized_turns=powered and inconsistent,
                effective_primary_V=round(1/volts_per_turn,6) if powered and not inconsistent and volts_per_turn>1e-9 else None)


def fuses(positions):
    closed = contact_edges(FUSES,positions)
    cartridges = {k:(k+'_in',k+'_out') for k in ('F120','F220')}
    paths = {}
    for name,terminals in cartridges.items():
        paths[name] = 'load' in connected('supply',closed+[terminals])
    return dict(positions=positions,each_cartridge_alone_conducts=paths,
                supply_touches=sorted(connected('supply',closed)-{'supply'}),
                load_touches=sorted(connected('load',closed)-{'load'}))


def main():
    states = ('low','high','open','bridge')
    groups = {}
    for name,network,expected in [('T1',HAMMOND,(120,220)),('T2',TRIAD,(115,230))]:
        poles = len(network['poles'])
        rows = [winding(network,p) for p in product(states,repeat=poles)]
        for setting,turns in zip(('low','high'),expected):
            normal = next(r for r in rows if r['positions']==(setting,)*poles)
            assert normal['effective_primary_V']==turns
        assert not next(r for r in rows if r['positions']==('open',)*poles)['has_primary_current_path']
        groups[name] = rows
    fuse_rows = [fuses(p) for p in product(states,repeat=2)]
    for state,selected,idle in [('low','F120','F220'),('high','F220','F120')]:
        r=next(x for x in fuse_rows if x['positions']==(state,state))
        assert r['each_cartridge_alone_conducts']=={selected:True,idle:False}
        assert r['supply_touches']==[selected+'_in'] and r['load_touches']==[selected+'_out']
    modes = []
    for line,hz,selected in product((120,220),(60,50),('low','high')):
        if (line,hz) not in ((120,60),(220,50)):
            continue
        rated=(120,115) if selected=='low' else (220,230)
        modes.append(dict(mains_V=line,hz=hz,selector=selected,
            nominal_voltage_per_selected_turn_pu=[line/v for v in rated],
            ten_percent_high_voltage_per_selected_turn_pu=[1.1*line/v for v in rated]))
    record = dict(checkpoint='CB-320',hardware_verified=False,
        scope='Ideal static contacts and proportional winding voltages. No estimate of current, arcing, insulation, contact timing or fault clearing.',
        architecture={'T1':HAMMOND,'T2':TRIAD,'fuse_poles':FUSES},
        mains_modes=modes,windings=groups,fuses=fuse_rows)
    (SIM/'mains-selector-paths.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
