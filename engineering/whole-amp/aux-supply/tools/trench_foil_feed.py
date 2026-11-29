"""Check mesh refinement and replay each conservative native bridge resistance envelope."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

from reservoir_delivery import RESULTS, rectifier_jobs
from routed_bank_feed import BOARD, port_budget
from winding_connector_feed import simulate


def matrix_change(first, second):
    largest = 0.
    for name, group in first['nets'].items():
        for mode, ports in group['lead_cases'].items():
            other = second['nets'][name]['lead_cases'][mode]
            for a,b in zip(ports['leg_trials'],other['leg_trials'],strict=True):
                for left,right in zip(a['terminal_ohm'],b['terminal_ohm'],strict=True):
                    largest=max(largest,*(abs(x-y) for x,y in zip(left,right,strict=True)))
    return largest


def envelope(mesh):
    groups = {}
    for name, g in mesh['nets'].items():
        options = list(g['lead_cases'].values())
        groups[name] = dict(ends=options[0]['ends'],
                            leg_trials=[trial for mode in options for trial in mode['leg_trials']])
    return port_budget(groups, max)


def main(files):
    meshes = sorted((json.loads(path.read_bytes()) for path in files),key=lambda m:(m['foil_um'],-m['grid_mm']))
    board_hash = sha256(BOARD.read_bytes()).hexdigest()
    assert all(m['pcb_sha256']==board_hash and len(m['nets'])==7 for m in meshes)
    changes=[]
    for before,after in zip(meshes, meshes[1:]):
        if before['foil_um']==after['foil_um']:
            changes.append(dict(foil_um=after['foil_um'], prior_grid_mm=before['grid_mm'], grid_mm=after['grid_mm'],
                                max_matrix_change_mohm=1000*matrix_change(before,after)))
    fine=min(meshes,key=lambda m:(m['foil_um'],m['grid_mm']))
    assert fine['foil_um']==55 and fine['grid_mm']<=.05
    network=dict(checkpoint='CB-144',pcb_sha256=board_hash,refinement=changes,thin_foil=fine,
                 nominal_foil=min((m for m in meshes if m['foil_um']==70),key=lambda m:m['grid_mm']))
    (RESULTS/'trench-foil-network.json').write_text(json.dumps(network,indent=2)+'\n')
    connector=json.loads((RESULTS/'winding-connector-geometry.json').read_bytes())
    output=[]
    with ProcessPoolExecutor(max_workers=3) as workers:
        for mode in ('existing_entry','conditioned_jst_winding'):
            (ac,die), common, load = envelope(fine)
            if mode=='conditioned_jst_winding':
                for arm,net in [('RA','CTRL_AC1'),('RB','CTRL_AC2')]:
                    # 10 mOhm already in the base wire. Add 15 mOhm to reach
                    # the CB-143 25 mOhm external contact and lead budget.
                    ac[arm] += .015 + .001 + connector[net]['R_mohm_100C']*.001*70/55
            delivery=tuple(.015+r for r in load)
            jobs=[(job,75,.010,delivery,(ac,die),common) for job in rectifier_jobs()]
            rows=list(workers.map(simulate,jobs))
            limits={}
            for resistance in ('8.6','8.9'):
                feeds=[r['feed_trials'][resistance] for r in rows]
                limits[resistance]=dict(U4_min_V=min(f['U4_min_V'] for f in feeds),
                                         U4_max_C=max(f['junction_C']['U4'] for f in feeds))
            output.append(dict(winding_entry=mode,external_base_charge_ohm=.010,load_paths_ohm=delivery,
                               ac_ohm=ac,electrodes_ohm=die,shared_charge_ohm=common,
                               positive_min_V=min(r['board_positive_min_V'] for r in rows),
                               negative_min_magnitude_V=min(r['board_negative_min_V'] for r in rows),
                               feeds=limits,deck_sha256=[r['deck_sha256'] for r in rows]))
            print(output[-1]['winding_entry'],output[-1]['positive_min_V'],limits,flush=True)
    report=dict(checkpoint='CB-144',pcb_sha256=board_hash,scenarios=output,
                limits='DC grid, 100 °C copper, 55 µm foil and 15 µm hole plating. Componentwise maxima across opposing and joined anodes, and single or both input tails. Actual die bonds, temperature distribution and contact properties unknown. 75 °C winding; heat corner remains separate. Conditioned JST winding includes its earlier trial paths superimposed on the new local bridge.')
    (RESULTS/'trench-foil-feed.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',nargs='+',type=Path)
    main(parser.parse_args().meshes)
