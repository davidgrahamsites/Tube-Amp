"""Screen detector power at 515 V. Keep the gate pulse and the SCR latch separate."""
from hashlib import sha256
from itertools import product
import json
from math import exp,log
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
DRIVE=ROOT.parent/'simulation/screen-guard-drive.json'
SUPPORT=E/'screen-limits.json'
DRAIN=E/'screen-drain.json'
RAW=515.
END=40.e-3+10.e-6
GATE=1.30
RAIL_MIN=4.90
RAIL_MAX=5.10
DRIVER_DROP=.35
HOUSEKEEPING=.30e-3
COLD_INPUT=5.50
BLOCK=.8
ROOM_VGT=.8
RGK=1000.
RG=1330.
IL=.006
IH=.005


def gate():
    # Keep CB-300's more demanding 350 mV high-state allowance.
    low=RG*.99
    high=RG*1.01
    r=RGK*1.01
    def on(v):
        return (RAIL_MIN-DRIVER_DROP-v)/high-v/(RGK*.99)
    source=RAIL_MAX/low
    # 225 mV at 4 mA is a screening endpoint, not a curve at the gate.
    off=.225*r/(low+r)
    leakage=(.1-off)/(low*r/(low+r))
    return dict(gate_at_25C_A=on(ROOM_VGT),gate_cold_assumed_A=on(GATE),
        load_ceiling_A=source,including_housekeeping_A=source+HOUSEKEEPING,
        example_low_gate_V=off,additional_to_100mV_A=leakage,
        minimum_loaded_drive_V=GATE+high*(.001+GATE/(RGK*.99)))


def feed(parts,demand,trip,tol=.01):
    # Independent limits. Treat the selected tolerance as the full installed allowance for this comparison.
    # Derive each part's hot limit at the mix of endpoints that maximizes its power.
    lower,upper=1.-tol,1.+tol
    limit=sum(parts)*upper
    lo=sum(parts)*lower
    amps=(trip-13)/limit
    voltage=RAW-10
    grouped=[]
    for nom in sorted(set(parts)):
        hit=nom*upper
        other=(sum(parts)-nom)*lower
        assert other>hit
        current=voltage/(other+hit)
        grouped.append(dict(n=parts.count(nom),nominal_ohm=nom,upper_V=hit*current,upper_W=hit*current**2))
    # Independently enumerate each endpoint, including the low Zener and the high Zener.
    pmax=[0.]*len(parts)
    for signs in product((lower,upper),repeat=len(parts)):
        resistors=[x*y for x,y in zip(parts,signs)]
        ps=[(voltage/sum(resistors))**2*y for y in resistors]
        pmax=list(map(max,pmax,ps))
    assert all(abs(row['upper_W']-pmax[parts.index(row['nominal_ohm'])])<1.e-12 for row in grouped)
    return dict(tolerance=tol,components=grouped,nominal_ohm=sum(parts),highest_ohm=limit,
        available_A=amps,residual_A=amps-demand,minimum_raw_at_full_load_V=13.+limit*demand,
        ballast_W=voltage**2/lo,shunt_if_unloaded_W=13.*(RAW-13.)/lo)


def reserve(demand,trip,net):
    # No credit for the raw branch or for the 24 V branch in the hold test.
    # Charge examples use ONLY the raw ballast, from zero volts, at a constant
    # rail and constant local current. Isolation network and shunt omitted.
    delta=10.-BLOCK-COLD_INPUT
    result=[]
    for c in (4.7,47.,54.4,68.,81.6):
        row=dict(effective_uF=c,full_load_hold_s=c*1.e-6*delta/demand)
        row['at_40ms_and_10us']=row['full_load_hold_s']>=END
        r=net['highest_ohm']
        def time(raw,load):
            asymptote=raw-load*r
            if asymptote<=10:return None
            t=r*c*1.e-6*log(asymptote/(asymptote-10))
            assert abs(asymptote*(1.-exp(-t/(r*c*1.e-6)))-10)<1.e-8
            return t
        row['at_selected_input_to_10V_s']=time(trip,demand)
        row['at_375V_to_10V_s']=time(375.,demand)
        row['at_375V_housekeeping_s']=time(375.,HOUSEKEEPING)
        result.append(row)
    return dict(selected_input_V=trip,delta_V=delta,required_effective_uF=demand*END/delta*1.e6,
        at_minus20_nominal_uF=demand*END/delta/.8*1.e6,comparison=result)


def main():
    source=json.loads(DRIVE.read_text())
    bound=json.loads(SUPPORT.read_text())
    events=json.loads(DRAIN.read_text())
    assert len(events['rows'])==80 and len(events['repeat'])==7
    assert all(r['early']['rebound_pin_V']>510 for r in events['repeat'])
    assert abs(source['total_delay_s']-bound['guard'])<1.e-10
    g=gate()
    demand=g['including_housekeeping_A']
    trip=source['trip_window_V'][0]
    assert abs(demand-source['maximum_feed_A'])<1.e-12
    assert abs(g['gate_cold_assumed_A']-source['minimum_gate_A'])<1.e-12
    original=feed([28700.]*3,demand,trip)
    split=feed([10000.]*8+[6200.],demand,trip)
    same=feed([10000.]*9,demand,trip)
    available=feed([10000.]*8,demand+.0001,375.,tol=.02)
    assert available['residual_A']>0
    supply=reserve(demand+.0001,375.,available)
    assert all(r['at_375V_to_10V_s'] is not None for r in supply['comparison'])
    assert original['residual_A']>split['residual_A']>same['residual_A']>0
    hold=reserve(demand,trip,split)
    leak=reserve(demand+.0001,trip,split)
    assert same['residual_A']<.0001<split['residual_A']
    assert abs(hold['comparison'][0]['full_load_hold_s']-source['conditional_hold_s'])<1.e-12
    assert [r['at_40ms_and_10us'] for r in hold['comparison']]==[False,True,True,True,True]
    # Static IL comparison. At turn-on the monitoring capacitor also holds voltage.
    # The 1.95 V drop is a separate imposed endpoint, not an SCR model.
    active=bound['fault']['cases']
    dump_hi=max(sum(r['dump_ohm']) for r in active)
    feed_hi=max(max(r['feeds_ohm']) for r in active)
    current=(trip-1.95)/dump_hi
    via_feed=(trip-1.95-1.7)/(dump_hi+feed_hi)
    assert min(current,via_feed)>IL
    timing=source['total_delay_s']
    deadline=bound['fault']['summary']['minimum_timing_limit_s']
    budget=dict(max_total_s=deadline,at_assumed_s=timing,
        headroom_s=deadline-timing,after_other_spending_s=deadline-(timing-source['scr_path_allocation_s']),
        raw_slope_from_zero_V_per_us=RAW/(1656./2*297.e-9)*1.e-6)
    assert deadline<100.e-6
    path=dict(initial_from_monitor_A=current,steady_one_feed_if_rail_at_trip_A=via_feed,
        holding_test_A=IH,latching_test_A=IL,release_monitor_at_5mA_V=IH*dump_hi+1.95,
        at5_rebound_V=[r['at5']['rebound_pin_V'] for r in events['repeat']],
        early_open_rebound_V=[r['early']['rebound_pin_V'] for r in events['repeat']])
    result=dict(release=False,hardware_verified=False,raw_V=RAW,source_removal_s=END,gate=g,
        eight_at_375_with_100uA=available,eight_hold=supply,
        cb300_at_515=original,split_at_515=split,nine_equal_at_515=same,
        reserve=hold,extra_100uA=leak,trip=budget,holding=path,
        scope='Power and margin screen. Effective capacitance and diode drop are assumptions. Local capacitance is upstream of the isolation diode. Raw reserve is not the SCR holding time. No startup, hot SCR, shorted steering diode, overshoot or isolation credit.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),DRIVE,SUPPORT,DRAIN)})
    (E/'guard-power.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('gate',g,'reserve',hold['required_effective_uF'],'ballasts',original['ballast_W'],split['ballast_W'])


if __name__=='__main__':
    main()
