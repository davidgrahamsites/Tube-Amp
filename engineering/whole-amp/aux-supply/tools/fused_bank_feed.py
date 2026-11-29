"""Check separate DC fuses on the two charging leads and the two load leads."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

from reservoir_delivery import RESULTS, rectifier_jobs
from trench_bridge_feed import test
from trench_foil_feed import envelope

# RS02B characteristic U, including two 0.05 ohm life allowances.
FEEDS = [(r, 1.01*1.006*(1.005+.1/r)-1) for r in (7.2, 7.8, 8.2, 8.6)]


def evaluate(args):
    job, winding, lead, delivered, arms, common, iq, switch, sink = args
    row = test((job,winding,lead,delivered), bridge_arms=arms, charge_common=common,
               feed_options=FEEDS, positive_raw_iq_A=iq, series_loss_ohm=switch,
               u4_sink_K_W=sink)
    return {k:row[k] for k in ('mains_V','load','curve','load_A','deck_sha256','feed_trials',
                                'board_positive_min_V','board_negative_min_V')}


def main():
    mesh = RESULTS/'repacked-bank-copper.json'
    active = RESULTS.parents[1]/'three-board-layout/review/keyed-bridge-foil.json'
    foil = json.loads(active.read_bytes())
    signature = sha256(json.dumps([foil['board_thickness_mm'],foil['nets']],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    # The CB-145 native trial and the keyed schematic integration share every
    # landed polygon, trace and hole. Re-extract the resistance mesh on a change.
    assert signature=='6156fbfb40b8729473445214ca7708368d5ac425a0a34b705f600f77710974d9' and json.loads(mesh.read_bytes())['pcb_sha256']=='c8d1be98189325ef02d23c70523a35e4555a090316daf4f26a9c6080e2d788af'
    arms, common, load_copper = envelope(json.loads(mesh.read_bytes()))
    zero_arms = tuple({key:0. for key in group} for group in arms)
    results = []
    # First two values add series resistance per DC branch, including a holder.
    # The separate winding ends, centre tap and ground keep their own budgets.
    cases = [('5 A delivery',.062,0.,2.1),('5 A delivery and 10 A charge',.062,.036,2.1),
             ('2 A delivery and 10 A charge',.22,.036,2.1),
             ('heat at existing sink',0.,0.,2.1),('heat at improved sink',0.,0.,1.65)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for name, delivery_fuse, charge_fuse, sink in cases:
            hot = name.startswith('heat')
            if hot:
                copper, shared, delivery = zero_arms, (0.,0.), (.00001,)*3
                winding, lead, iq, switch = 25, .00001, 0., 0.
            else:
                copper, shared = arms, tuple(r+charge_fuse for r in common)
                delivery = tuple(r+.025+f for r,f in zip(load_copper,(delivery_fuse,delivery_fuse,0.),strict=True))
                winding, lead, iq, switch = 75, .025, .0017, .1
            jobs = [(job,winding,lead,delivery,copper,shared,iq,switch,sink) for job in rectifier_jobs()]
            rows = list(pool.map(evaluate,jobs))
            summary = {}
            for value, tol in FEEDS:
                feeds = [r['feed_trials'][str(value)] for r in rows]
                summary[str(value)] = dict(lowest_U4_V=min(v['U4_min_V'] for v in feeds),
                                           highest_U4_C=max(v['junction_C']['U4'] for v in feeds))
            case = dict(name=name,delivery_fuse_ohm_each=delivery_fuse,charge_fuse_ohm_each=charge_fuse,
                        U4_sink_to_air_K_W=sink,external_ohm_per_branch=lead,eFuse_iq_A=iq,
                        assumed_eFuse_on_ohm=switch,winding_C=winding,summary=summary,rows=rows)
            results.append(case)
            print(name,summary,flush=True)
    report = dict(checkpoint='CB-147', active_pcb_sha256=foil['pcb_sha256'],landed_geometry_sha256=signature, source_mesh_sha256=sha256(mesh.read_bytes()).hexdigest(),
                  source='https://www.littelfuse.com/assetdocs/klkd-datasheet?assetguid=7b52eebb-c7cc-43df-a8da-9682a338e0f6',
                  scope='Fuses in both DC charging and both DC load leads. No fuse in centre tap or return. Resistances include holder budgets, not published maxima. Heat cases credit no fuse drop. Improved thermal path is an installed design target. See CB-147 report for hardware disposition.',
                  scenarios=results)
    (RESULTS/'fused-bank-feed.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
