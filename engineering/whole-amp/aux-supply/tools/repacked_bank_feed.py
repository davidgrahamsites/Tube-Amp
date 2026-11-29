"""Apply each physical power plug's resistance to the full five-plus-two connector trial."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from reservoir_delivery import RESULTS, rectifier_jobs
from trench_foil_feed import envelope
from winding_connector_feed import simulate


def main(mesh_path):
    mesh=json.loads(mesh_path.read_bytes())
    expected={'CTRL_AC1':'JC021.4','CTRL_AC2':'JC021.2','BRIDGE_POS':'JC021.3','BRIDGE_NEG':'JC021.5',
              'CTRL_RAW':'JC021.1','NEG_RAW':'JC022.2','GND':'JC022.1'}
    assert {net:group['entry'] for net,group in mesh['nets'].items()}==expected
    assert (mesh['foil_um'],mesh['plating_um'],mesh['copper_C'])==(55,15,100)
    assert mesh['pcb_sha256']=='c8d1be98189325ef02d23c70523a35e4555a090316daf4f26a9c6080e2d788af'
    arms,shared,board_load=envelope(mesh)
    scenarios=[]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for charge,pos,neg,ground in ((.0075,.0075,.015,.015),(.010,.010,.025,.025),(.025,.025,.025,.025)):
            delivered=tuple(a+b for a,b in zip(board_load,(pos,neg,ground),strict=True))
            cases=[(j,75,charge,delivered,arms,shared) for j in rectifier_jobs()]
            rows=list(pool.map(simulate,cases))
            limits={}
            for key in ('8.6','8.9'):
                limits[key]=min(r['feed_trials'][key]['U4_min_V'] for r in rows)
            scenario=dict(charge_path_ohm=charge,positive_delivery_ohm=pos,negative_delivery_ohm=neg,
                          ground_delivery_ohm=ground,U4_min_V_by_feed_ohm=limits,
                          positive_raw_min_V=min(r['board_positive_min_V'] for r in rows),
                          negative_raw_min_magnitude_V=min(r['board_negative_min_V'] for r in rows),
                          deck_sha256=[r['deck_sha256'] for r in rows])
            scenarios.append(scenario)
            print(charge,limits,flush=True)
    report=dict(checkpoint='CB-145',pcb_sha256=mesh['pcb_sha256'],source_entries=expected,
                figure='5-way Phoenix geometry plus 2-way JST VH. Phoenix and Kefa contact ratings are not interchangeable. External branch resistances are specified budgets. Centre-tap wire uses the charge budget but bypasses the board. Added PCB metal is derived from the actual repacked candidate and does not reuse CB-143 wire lengths.',
                copper_ohm=dict(arms=arms,shared=shared,loads=board_load),scenarios=scenarios)
    (RESULTS/'repacked-bank-feed.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else RESULTS/'repacked-bank-copper.json')
