"""Bound positive and return wire loss. Keep joint and switch loss in the loop."""
from boundary import WHOLE,get
from math import isclose


def feed(state,mm):
    f=state['feed']['chosen_feed']
    assert len(f)==2 and all(r['after_J1102_ohm']==.75 for r in f)
    available=min(r['J1102_V']for r in f)
    rated=state['base']['current_limit_mA']*.001
    allowed=.75
    # Trial tails at both ends and 12 percent for dressing. No hidden credit
    # for using half the two-way length. Assume a 30 percent hot increase.
    length=(mm*1.12+60.)*.001
    copper=2*length*.0942*1.30
    path=copper+.25+.115
    need=available-rated*path-.25
    floor=available-rated*allowed-.25
    assert isclose(floor,min(v['VP_V']for v in f))
    assert 0<path<allowed and 14.25<floor<need
    return dict(from_cover_mm=mm,each_leg_m=length,branch_supply_A=rated,copper_ohm=copper,
            contacts_ohm=.25,switch_ohm=.115,total_ohm=path,ceiling_ohm=allowed,
            available_V=available,VP_trial_V=need,VP_floor_V=floor,
            margin_mV=1000*(need-14.25),worst_mV=1000*(floor-14.25),measured=False)


def current(state):
    table=WHOLE/'mechanical/compact/loom/evidence/routes.json'
    src=get(table)
    return feed(state,src['flexible']['t05drv']['upper_mm'])
