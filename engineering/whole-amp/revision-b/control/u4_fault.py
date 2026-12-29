"""Check the U4 failure paths against the issued PowerControl pins and updated local storage."""
from pathlib import Path
from hashlib import sha256
from itertools import product
from math import isclose
import json

R=Path(__file__).resolve().parents[1]
E=R/'evidence'
PINS=R/'drawings/power-pins.txt'
POWER=E/'power-packages.json'
FEEDS=E/'feeds.json'
RAMP=E/'u4-start.json'


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def wiring():
    board=json.loads(POWER.read_text())
    assert sha(PINS)==board['pin_map_sha256']
    parts={r['ref']:r for r in board['parts']}
    expected="""R801 U4_SAFE U4_FEED_MID
R802 U4_FEED_MID U4_FILTERED_IN
R242 U4_SAFE U4_ENABLE
C202 U4_FILTERED_IN GND
C241 U4_FILTERED_IN GND
U4 U4_ILIM U4_SET +12V GND U4_FILTERED_IN U4_ENABLE -
C203 +12V GND
C204 +12V GND
C243 +12V GND
C245 +12V GND
C247 +12V GND""".splitlines()
    result={}
    for entry in expected:
        ident,*nets=entry.split()
        row=parts[ident]
        assert row['pins']=={str(i):k if k!='-' else '' for i,k in enumerate(nets,1)}
        result[ident]=row
    assert parts['R801']['value']==parts['R802']['value']=='3'
    assert parts['R242']['value']=='11k' and parts['C202']['value']=='330n'
    assert parts['C241']['value']=='22u 50V' and 'D205' not in parts
    return result


def startup():
    data=json.loads(RAMP.read_text())
    rows=data['rows']
    assert len(rows)==384 and data['passed']==sum(t['settled'] for t in rows)==384
    axes='volts shorted slew temp limit feed_ohm input_uF output_uF'.split()
    assert len({tuple(str(r[k]) for k in axes) for r in rows})==384
    assert {r['input_uF'] for r in rows}=={15,35} and {r['output_uF'] for r in rows}=={90,150}
    assert {r['volts'] for r in rows}=={16,27} and all(abs(r['end_time']-.055)<1.e-7 for r in rows)
    summary=[]
    rejected=[]
    for state in ('both good','first','second'):
        group=[t for t in rows if t['shorted']==state]
        assert len(group)==128
        active=(1,2) if state=='both good' else (1 if state=='second' else 2,)
        peak={s:max(r[s+str(j)] for r in group for j in active) for s in ('i','w','j','t')}
        # Retain each printed .meas violation of the ideal current ceiling, even if voltage settles.
        for r in group:
            for j in active:
                delta=r['i'+str(j)]-r['limit']
                if delta>1.e-5:
                    rejected.append(dict(index=rows.index(r),stage=j,excess_A=delta,hash=r['deck_sha256']))
        summary.append(dict(shorted=state,live_positions=active,live_max=peak,
            series_peak_A=max(max(r['i1'],r['i2']) for r in group),
            feed_peak_A=max(r['feed_peak'] for r in group),
            minimum_late_V=min(r['late_v'] for r in group),maximum_V=max(r['peak_v'] for r in group)))
    assert [q['index'] for q in rejected]==[50,51]
    return dict(limits=summary,rejected=rejected,ceiling_error_A=1.e-5)


def storage(c,v):
    return dict(total_uF=c,volts=v,charge_uC=c*v,energy_mJ=.0005*c*v*v)


def faults():
    data=json.loads(FEEDS.read_text())['further']['faults']['3.00 screened']
    rows=data['fault_rows']
    assert len(rows)==96 and data['room_ohm']==[2.95,3.05]
    controls=[]
    for i,r in enumerate(rows):
        v=r['raw_V']
        assert isclose(storage(.33,v)['energy_mJ']*.001,r['C202_local_discharge_J'])
        assert isclose(v/sum(r['feed_ohm']),r['initial_feed_A'])
        assert r['local_cap_F'] in (1.e-6,2.e-6)
        # At a hard short on the regulator input C202 and C241 discharge at the short.
        # The capacitors on the cutoff carrier are upstream of both series resistors.
        controls.append(dict(index=i,raw_V=v,upstream_uF=r['local_cap_F']*1e6,
           upstream_J=.5*r['local_cap_F']*v**2,C202_only_mJ=r['C202_local_discharge_J']*1000,
           input_nominal_mJ=storage(22.33,v)['energy_mJ'],input_limit_mJ=storage(35,v)['energy_mJ']))
    return dict(checks=controls,upstream=data['faults'],pulse=data['pulse'],
          input=[storage(c,v) for c,v in product((.33,15.,22.33,35.),(16.,27.))],
          output=[storage(c,v) for c,v in product((90.,150.),(11.4,12.,12.6))])


def main():
    doc=dict(release=False,hardware_verified=False,connections=wiring(),starts=startup(),short=faults(),
        hashes={p.name:sha(p) for p in (Path(__file__),PINS,POWER,FEEDS,RAMP)},
        scope='Worst separate initial voltages. Total input capacitance includes both parts. Keep estimated upstream and local energy separate. Neither peak short current nor fault clearing is bounded by stored energy. The LT3086 startup trial asserts shutdown control high without the real detector. Do not use for returned current, timer, contact or fuse qualification.')
    (E/'u4-fault.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    print('verified',len(doc['connections']),len(doc['starts']['limits']),doc['starts']['rejected'],len(doc['short']['checks']))
    print(doc['short']['input'][-1],doc['short']['output'][-1])


if __name__=='__main__':main()
