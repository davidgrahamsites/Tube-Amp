"""Replay every saved reset-divider corner and test a lower drift upper resistor."""
from itertools import product
from hashlib import sha256
from pathlib import Path
import json

REV=Path(__file__).resolve().parents[1]
SW=REV.parent/'control-switching'
HISTORY=SW/'results/u3-reset-window.json'
H=json.loads(HISTORY.read_text())
C=json.loads((SW/'contract.json').read_text())['reset_candidate']
DIV=H['divider']
REQ=H['requirements']


def divider(tcr1,tcr2,extra):
    result=[]
    for name,(life,offset) in DIV['profile_additive_drift_fraction_and_ohm'].items():
        cases=[]
        for i,j,k,u in product((-1,1),repeat=4):
            def part(nominal,tcr,sign):
                return nominal*(1+sign*(.001+70*tcr*1e-6+life))+sign*offset
            a=part(30100,tcr1,i)
            b=part(10000,tcr2,j)
            def threshold(typ):
                return typ*(1+.01*k)*(1+a/b)+(100e-9+extra)*u*a
            cases.append((threshold(1.15),threshold(1.157)))
        lo=min(x for x,y in cases)
        hi=max(y for x,y in cases)
        down=lo-REQ['minimum_falling_trip_V']
        up=REQ['maximum_rising_release_V']-hi
        result.append(dict(profile=name,cases=len(cases),falling_V=lo,rising_V=hi,
                     room_mV=[1000*down,1000*up],passed=min(down,up)>=0))
    return dict(top_ppm=tcr1,bottom_ppm=tcr2,extra_leakage_nA=extra*1e9,profiles=result,
               minimum_room_mV=min(min(row['room_mV']) for row in result))


def timing(nf):
    # Integrating cap screen. The 25 us offset belongs to the nominal data sheet estimate.
    cap=nf*1e-9
    return dict(total_nF=nf,nominal_ms=nf*1.07+.025,
      first_lower_ms=1e3*cap*.95*1.17/1.35e-6,
      first_upper_ms=1e3*cap*1.05*1.29/(.90e-6-.05e-6))


def main():
    old=divider(25,10,0)
    for row in old['profiles']:
        ref=DIV['profile_results'][row['profile']]
        assert abs(ref['falling_min_V']-row['falling_V'])<1e-10
        assert abs(ref['rising_max_V']-row['rising_V'])<1e-10
    results=[divider(r,10,u*1e-9) for r,u in product((25,15),(0,50,100,200))]
    selected=results[6]
    assert selected['minimum_room_mV']>0 and results[2]['minimum_room_mV']<0
    scenarios=[timing(nf) for nf in (47,220,267)]
    assert abs(scenarios[1]['first_upper_ms']-350.57647)<1e-4
    edge=[]
    v0=min(row['falling_V'] for row in selected['profiles'])
    for dt in (1,10,100,1000,10000):
        t=dt*(v0-4.5)/.6
        for delay in (8.,18.,100.):
            edge.append(dict(rail_5_to_4p4_us=dt,below_fall_to_logic_floor_us=t,
                assumed_latency_us=delay,room_us=t-delay,before_logic_floor=delay<t))
    report=dict(hardware_verified=False,source_sha256=sha256(HISTORY.read_bytes()).hexdigest(),
       mpn='TPS389001DSER',upper='TNPW080530K1BXEN',lower='TNPW080510K0BYEN',
       pins=H['carrier']['new_WSON_pins'],pullups_ohm={'MR_N':10000,'RESET_RAW_N':10000},
       timing_capacitor=C['timing_cap_candidate'],C321='DNP. One 220 nF capacitor on the carrier.',
       method='Independently combine 0.1% initial tolerance, 70 K drift, each older stress allowance and both signs of threshold and sense current. Extra leakage is separate from the specified 100 nA. Keep the 20 mV allowance on either side.',
       direct=old,tests=results,selection_index=6,delay=scenarios,edge=edge,
       limits='Static eligibility and timing sensitivities. No guaranteed maximum assertion time. A rapid fall requires independent off permission. No credit for contact motion, brownout recovery, bounce or filtering.')
    (REV/'evidence/reset.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print([(r['top_ppm'],round(r['extra_leakage_nA']),round(r['minimum_room_mV'],3)) for r in results])
    print(selected['profiles'][3],sum(r['before_logic_floor'] for r in edge))


if __name__=='__main__':
    main()
