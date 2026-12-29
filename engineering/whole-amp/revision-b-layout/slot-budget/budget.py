"""Compare the checked source, the proposal, fixed-copper limits and explicit errors."""
from math import sqrt,hypot
from dataclasses import asdict
import json
import sys
import variant as v
from variant import p
import reserve
import readback


def row():
    # The plate row lies between a ground pad and a heater pad. Vary only its Y.
    low=lambda spare:61.75+sqrt((5.5+2+.9+spare)**2-1.81**2)
    high=lambda spare:77.40-sqrt((5.5+.8+.9+spare)**2-.06**2)
    a,b=0.,.25
    for _ in range(50):
        mid=(a+b)/2
        if low(mid)<high(mid):a=mid
        else:b=mid
    return dict(allowed_y_mm=[low(0),high(0)],bounds_to_gain_0p25=[low(.25),high(.25)],
         best_possible_mm=a,best_y_mm=low(a),selected_y_mm=70.10,
         y_for_1p25_land=72.95-1.25-.65-.90)


def sensitivity(raw,trial):
    # Contract the guaranteed cut on the nominal centerline. Charge both copper edges once.
    _,classes,parts,local=raw
    items,_=v.moved(parts,local,v.TRIAL)
    rows=[]
    for contract,combined in [(0.,0.),(.05,.05),(.10,.10),(.15,.15)]:
        r=reserve.pair_inventory(classes,items,v.TRIAL,contract,combined)
        rows.append(dict(loss_each_end=contract,combined_boundary_loss=combined,
            same_foil_without_pours=r['air']['mm'],fail_air=len(r['below_air']),
            slot_surface_low=r['worst_at_cut']['bound'],fail_surface=len(r['below_surface']),
            nearest_air_across_slot=r['shortest_air_at_cut']['mm'],
            surface_worst_spare=r['surface']['gap']))
    totals=[]
    for loss in (0.,.10,.25,.30,.35):
        totals.append(dict(loss=loss,slot_land=min(q['land']['gap']for q in trial['slots'])-loss,
            slot_track=min(q['line']['gap']for q in trial['slots'])-loss,
            disk_H1=trial['mounts']['H1']['metal']['gap']-loss,
            disk_H4=trial['mounts']['H4']['metal']['gap']-loss,
            H4_disk_to_edge=trial['mounts']['H4']['disk_to_edge']-loss))
    return dict(centerline=rows,independent_total_losses=totals)


def reject_shortcuts():
    x,y=34.55,72.95
    href_gap=(110.25-x-y)/sqrt(2)-.65-.40
    old_end=34.40
    return dict(original_diagonal_to_new_cut_mm=href_gap,
       previous_tip_new_y_mm=hypot(old_end-30.14,y-70.1)+hypot(old_end-32.92,y-77.4)-1.70,
       H4_shift_only_mm=hypot(16.09-3.70,71.90-70.10)-4.35,
       max_loss_per_side_of_1p30_cut_mm=(1.30-1.)/2)


def factory():
    raw=v.original()
    source=v.R/'early-discharge/compact-350.json'
    limits=json.loads(source.read_bytes())
    before=reserve.analyze(raw,v.BASE,limits)
    trial=reserve.analyze(raw,v.TRIAL,limits)
    return readback.tidy(dict(board=p.sha(p.CANON),release=False,hardware_verified=False,
          operation_authorized=False,units='mm unless indicated',
          inputs=dict(before=asdict(v.BASE),proposed=asdict(v.TRIAL),routes=v.changes(v.TRIAL)),
          source=before,proposal_using_stale_fills=trial,
          sensitivity=sensitivity(raw,trial),rejected=reject_shortcuts(),row=row(),
          references={str(q.relative_to(v.L.parent)):p.sha(q)for q in [
              p.CANON.with_suffix('.kicad_dru'),p.CANON.with_suffix('.kicad_pro'),
              v.E/'guard.json',v.E/'front.py',v.E/'panel.py',v.E/'slot_plan.py',
              source,v.R/'rules/spacing.py',v.L/'evidence/b1-positions.csv']}))


def keep(data,name,write=False):
    path=v.D/name
    if write:path.write_text(json.dumps(data,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    assert json.loads(path.read_bytes())==data


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    result=factory()
    keep(result,'plan.json',bool(sys.argv[1:]))
    print('budget.py',result['board'][:12],result['row'])
    for entry in result['sensitivity']['centerline']:print(entry)
