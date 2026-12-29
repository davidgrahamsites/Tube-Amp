"""Check a low-voltage loose-jack contact recorder and the native J4 net identities."""
from itertools import permutations, product
from pathlib import Path
import sys
from xml.etree import ElementTree

import numpy as np

from check_return_playing_matrix import digest, store

PINS = ('T','TN','plug_tip','plug_sleeve','SN')
EDGES = (('T','TN'),('T','plug_tip'),('S','plug_tip'),('T','plug_sleeve'),
         ('S','plug_sleeve'),('S','SN'))
BASE = Path(__file__).resolve().parents[1]


def expected(connections):
    components=[{p} for p in (*PINS,'S')]
    for connected,(a,b) in zip(connections,EDGES,strict=True):
        if connected:
            left=next(c for c in components if a in c)
            right=next(c for c in components if b in c)
            if left!=right:
                left.update(right)
                components.remove(right)
    return tuple(next('L' if 'S' in c else 'M' if 'T' in c else 'H'
                      for c in components if p in c) for p in PINS)


def corners():
    # Increasing all scope conductances together bounds every independent
    # combination between open circuit and 1 MΩ. The resistor network is passive.
    matrices=[]; currents=[]
    for factors in product((.99,1.01),repeat=6):
        ru,rd,*pull=np.array([1000.,1000.,10000.,10000.,10000.,10000.])*factors
        source=np.array([1/ru,*[1/r for r in pull]])
        for probe in (0.,1e-6):
            g=source+probe
            g[0]+=1/rd
            matrices.append(np.diag(g))
            currents.append(source)
    return np.array(matrices),np.array(currents)


def solve_fixture():
    base,feed=corners()
    ranges={c:[1.,0.] for c in 'LMH'}
    patterns={}
    count=0
    for resistances in product((None,.05,1.),repeat=len(EDGES)):
        g=base.copy()
        connected=tuple(r is not None for r in resistances)
        classes=expected(connected)
        for (a,b),r in zip(EDGES,resistances,strict=True):
            if r is None:
                continue
            ends=[PINS.index(p) for p in (a,b) if p!='S']
            for i in ends:
                g[:,i,i]+=1/r
            if len(ends)==2:
                i,j=ends
                g[:,i,j]-=1/r
                g[:,j,i]-=1/r
        v=np.linalg.solve(g,feed[...,None])[...,0]
        for column,c in enumerate(classes):
            ranges[c][0]=min(ranges[c][0],float(min(v[:,column])))
            ranges[c][1]=max(ranges[c][1],float(max(v[:,column])))
        patterns.setdefault(''.join(classes),set()).add(''.join(str(int(x)) for x in connected))
        count+=len(v)
    assert ranges['L'][1]<.1 and ranges['M'][0]>.4 and ranges['M'][1]<.7 and ranges['H'][0]>.85
    return ranges,count,{k:sorted(v) for k,v in sorted(patterns.items())}


def main(netlist,schematic,sheet):
    if digest(sheet)!='57dc44a826a03bb3600f0c5afba1500549a9d7d5d1a375255026f9c71e604766':
        raise ValueError('Review the revised manufacturer sheet before reusing these values')
    tree=ElementTree.parse(netlist)
    nets={el.get('pin'):n.get('name') for n in tree.findall('.//nets/net')
          for el in n.findall('node') if el.get('ref')=='J4'}
    assert nets=={'T':'PEDAL_RETURN','TN':'PEDAL_NORMAL','S':'GND','SN':'unconnected-(J4-PadSN)'}
    top=Path(tree.findtext('.//design/source'))
    assert top.resolve()==schematic.resolve()
    ranges,count,codes=solve_fixture()
    order=[]
    for triplet in permutations(('normal','tip','sense')):
        i=triplet.index('sense')
        order.append(dict(insertion_order=triplet,advance_on_insert=i==0,advance_on_remove=i==2))
    assert not any(x['advance_on_insert'] and x['advance_on_remove'] for x in order)
    currents=(1/(1000*.99)+4/(10000*.99))*3.465
    owners=[Path(__file__),schematic,schematic.parent.parent/'main-sheets/main_pedal_loop.kicad_sch',sheet]
    store(BASE/'simulation/jack-contact-fixture.json',dict(checkpoint='CB-426',hardware_verified=False,
          schematic_source_sha256={p.name:digest(p) for p in owners},exported_netlist_sha256=digest(netlist),
          native_J4=nets,manufacturer='https://www.cliffuk.co.uk/products/jacksockets/CL1160A.pdf',
          supply_V=[3.135,3.465],upper_lower_tip_divider_ohm=1000,pullup_per_sense_lead_ohm=10000,
          resistor_tolerance_pct=1,probe_R_min_ohm=1e6,closed_contact_test_ohm=[.05,1],
          pins=PINS,edge_order=EDGES,voltage_band_fractions=ranges,verified_divider_cases=count,
          readout_signatures=codes,upper_bound_all_feed_current_mA=1000*currents,
          single_threshold_position_order=order,
          scope='Loose jack and isolated test plug. Electrical connectivity only. Some conductive paths give '
                'the same terminal voltages. The contact-order proof assumes one reversible position threshold. '
                'Geometry, hysteresis, bounce, cable capacitance, real edge latency and installed behavior need measurement.'))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
