"""Screen a backup electronic switch on the removable U4 service module."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

from fused_bank_feed import evaluate
from reservoir_delivery import RESULTS, rectifier_jobs
from trench_foil_feed import envelope


def main():
    low = next(r for r in json.loads((RESULTS/'fused-bank-feed.json').read_bytes())['scenarios']
               if r['name']=='2 A delivery and 10 A charge')
    mesh=RESULTS/'repacked-bank-copper.json'
    arms, common, loads=envelope(json.loads(mesh.read_bytes()))
    lead = low['external_ohm_per_branch']
    common=tuple(r+low['charge_fuse_ohm_each'] for r in common)
    delivery=tuple(r+lead+f for r,f in zip(loads,(low['delivery_fuse_ohm_each'],low['delivery_fuse_ohm_each'],0.),strict=True))
    # Charge both controller ground currents to the raw rail. The second
    # current also flows through switch 1 and the incoming carrier contact.
    # A single lumped drop screen below charges all series elements for both.
    iq=.0017; switch=.1; contacts=.040
    total_series=2*switch+contacts
    extra_iq_drop=2*iq*total_series
    jobs=[(j,75,lead,delivery,arms,common,2*iq,total_series,2.1) for j in rectifier_jobs()]
    with ProcessPoolExecutor(max_workers=3) as workers:
        rows=list(workers.map(evaluate,jobs))
    floor=min(r['feed_trials']['7.8']['U4_min_V'] for r in rows)-extra_iq_drop
    report=dict(checkpoint='CB-148',source_mesh_sha256=sha256(mesh.read_bytes()).hexdigest(),
                concept='Two independent series TPS26630 switches on one replaceable carrier. Separate ILIM settings and independent latches. Surviving switch must sustain the full 27 V fault if its companion shorts.',
                switch_ohm_each=switch,carrier_roundtrip_ohm=contacts,controller_iq_A_each=iq,
                conservative_additional_drop_V=extra_iq_drop,charging_fuse_ohm_each=low['charge_fuse_ohm_each'],
                load_fuse_ohm_each=low['delivery_fuse_ohm_each'],U4_floor_V=floor,margin_over_13_V=floor-13,
                scope='Steady low line, assumed switch and socket resistance, no dynamic sequencing model, independent power sources or PCB-level common-cause exemption. Does not protect the unfused reservoir links.',
                rows=rows)
    (RESULTS/'dual-cutoff-feed.json').write_text(json.dumps(report,indent=2)+'\n')
    print(floor)


if __name__=='__main__':
    main()
