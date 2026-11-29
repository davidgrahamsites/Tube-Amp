"""Test whether a recovered 12 V rail can rearm stored RUN and HV permits."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
import argparse
import json

from u4_cutoff_veto import MODULE, branches, measures, veto_circuit


def simulate(job, divider_corner=None):
    model, source, corner, held_v, clearing, arm = job
    deck = veto_circuit((source,corner,70,22,100,'recover','both on'))
    deck=deck.replace('.tran 0 28m','.tran 0 11.6m')
    # Keep sampling identical LED models, but give each driver its own flip-flop.
    for driver, permit in [('main','hvq'),('bypass','runq')]:
        old=f'Breg{driver} in{driver} an{driver} I=1*'
        assert deck.count(old)==1
        deck=deck.replace(old,f'Breg{driver} in{driver} an{driver} I=V({permit})*')
    bus_pin = 'bustap' if clearing in ('both','bus only') else 'healthy'
    rail_pin = 'dc' if clearing in ('both','rail only') else 'healthy'
    fresh='7.99m 1 8m 0 9.99m 0 10m 1' if arm!='held clock' else ''
    authorized='0 1 1.8m 1 1.801m 0' if arm=='rearm inhibited' else '0 1'
    deck+=f"""
.lib "{model}"
Vheld held 0 {held_v}
Vhealthy healthy 0 3
Vmid mid 0 1.25
Vrawtrip railref 0 2.67969925
Rbustop bus bustap 100k
Rbusbottom bustap 0 10k
Cbt bustap 0 15p
Xbus {bus_pin} mid held 0 clear TLV9022
Xrail {rail_pin} railref held 0 clear TLV9022
Rclr held clear 5.1k
Cclr clear 0 100p
Bclear reset 0 V=if(V(clear)<.3*V(held),1,0)
Varm clk 0 PWL(0 0 1.299m 0 1.3m 1 {fresh})
Vqualified d 0 PWL({authorized})
Ahrun d 0 clk 0 reset 0 runq 0 DFLOP Td=200n
Ahhv d 0 clk 0 reset 0 hvq 0 DFLOP Td=200n
"""
    if divider_corner is not None:
        # Oppose the total resistor tolerances and move the reference in the
        # same direction. Replace the older ideal 2.680 V trigger with 2.5 V.
        direction={'early':1,'late':-1}[divider_corner]
        top=1+.001*direction
        bottom=1-.001*direction
        ref=2.5*(1+.015*direction)
        replacements={'Rtop res dc 100k':f'Rtop res dc {110e3*top}',
                      'Rbottom dc 0 33k':f'Rbottom dc 0 {33.2e3*bottom}',
                      'Cbottom dc 0 30.303p':'Cbottom dc 0 33.13p',
                      'Vrawtrip railref 0 2.67969925':f'Vrawtrip railref 0 {ref}',
                      'Vmid mid 0 1.25':f'Rmidtop railref mid {1e4*bottom}\nRmidlow mid 0 {1e4*top}',
                      'Rbustop bus bustap 100k':f'Rbustop bus bustap {1e5*top}',
                      'Rbusbottom bustap 0 10k':f'Rbusbottom bustap 0 {1e4*bottom}'}
        for old,new in replacements.items():
            assert deck.count(old)==1
            deck=deck.replace(old,new)
    tests={'before_q':'MIN V(runq) FROM=1.5m TO=1.9m',
           'before_i':'MIN I(Vmain) FROM=1.5m TO=1.9m',
           'rail_return':'MIN V(res) FROM=8m TO=9m','recovered_bus':'MIN V(bus) FROM=7m TO=9m',
           'after_recovery_q':'MAX V(runq) FROM=7m TO=7.9m',
           'after_recovery_i':'MAX I(Vmain) FROM=7m TO=7.9m',
           'final_hv_q':'AVG V(hvq) FROM=10.8m TO=11.3m','final_run_q':'AVG V(runq) FROM=10.8m TO=11.3m',
           'final_i':'AVG I(Vmain) FROM=10.8m TO=11.3m','final_bypass':'AVG I(Vbypass) FROM=10.8m TO=11.3m'}
    if clearing!='both masked':
        tests.update(clear_s=f'WHEN V(clear)={.3*held_v:.9f} FALL=1 TD=1.95m',
                     q_fall_s='WHEN V(runq)=.5 FALL=1 TD=1.95m')
    for name,expr in tests.items():
        deck+=f'.meas tran {name} {expr}\n'
    row=dict(source=source,held_logic_V=held_v,clearing=clearing,arm=arm,
             deck_sha256=sha256(deck.encode()).hexdigest(),**measures(deck,tests))
    if divider_corner is not None:
        row.update(divider_corner=divider_corner, raw_source_V=corner[0], demand_A=corner[2],
                   rail_threshold_V=ref*(1+110*top/(33.2*bottom)),
                   bus_threshold_V=ref*top/(bottom+top)*(1+10*top/bottom))
    return row



def clock_controls():
    rows=[]
    for routing,press in product(('qualify data','gate clock'),('held','released and pressed')):
        clock='arm' if routing=='qualify data' else 'gated'
        data='qual' if routing=='qualify data' else 'one'
        new_edge='5m 1 5.01m 0 6m 0 6.01m 1' if press=='released and pressed' else ''
        deck=f"""HC74 clock routing controls
Vone one 0 1
Varm arm 0 PWL(0 0 1m 0 1.01m 1 {new_edge})
Vreset reset 0 PWL(0 1 .5m 1 .51m 0 2m 0 2.01m 1 3m 1 3.01m 0)
Vqualified qual 0 PWL(0 1 2m 1 2.01m 0 4m 0 4.01m 1)
Bclock gated 0 V=V(arm)*V(qual)
Atest {data} 0 {clock} 0 reset 0 q 0 DFLOP Td=200n
.tran 0 7.1m 0 1u
.meas tran initial MIN V(q) FROM=1.2m TO=1.8m
.meas tran cleared MAX V(q) FROM=2.2m TO=2.8m
.meas tran on_return MAX V(q) FROM=4.2m TO=4.8m
.meas tran final MIN V(q) FROM=6.2m TO=6.8m
"""
        rows.append(dict(routing=routing,arm=press,**measures(deck,('initial','cleared','on_return','final'))))
    return rows


def divider_controls(model):
    sources=branches()
    replay=json.loads((MODULE/'results/rearm-supply-load.json').read_text())
    weak=min(r['positive_V']['min'] for r in replay['rows'])
    for name in ('low','unloaded-bound'):
        raw,feed,demand,identifier=sources[name]
        sources[name]=(weak if name=='low' else raw,feed,
                       demand+replay['extra_regulated_5V_A'],identifier)
    jobs=[((model,source,sources[source],4.5,'both','held clock'),corner)
          for source,corner in product(('low','unloaded-bound'),('early','late'))]
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(lambda job:simulate(*job),jobs))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('comparator',type=Path)
    model=parser.parse_args().comparator.resolve()
    sources=branches()
    jobs=[(model,source,sources[source],volts,clearing,arm) for source,volts,clearing,arm in
          product(('low','unloaded-bound'),(3.3,4.5),('both','bus only','rail only','both masked'),
                  ('held clock','fresh edge','rearm inhibited'))]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(simulate,jobs))
    (MODULE/'results/u4-rearm.json').write_text(json.dumps(
        dict(comparator_sha256=sha256(model.read_bytes()).hexdigest(),latch_delay_s=2e-7,clock_controls=clock_controls(),divider_controls=divider_controls(model),rows=rows),indent=1)+'\n')


if __name__=='__main__':
    main()
