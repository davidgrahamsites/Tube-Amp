"""Bound the rising detector, charge, and failed pickup paths without SPICE."""
import itertools, json, math, sys
from pathlib import Path
from hashlib import sha256

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[3]/'simulation/preamp-cut-driver.json'
OUT=HERE/'evidence/bounds.json'
def bounds():
    previous=json.loads(OLD.read_text())
    assert previous['checkpoint']=='CB-338'
    rows=[]
    for signs in itertools.product((-1,1),repeat=8):
        top=[294000*(1+s*.0035) for s in signs[:4]]
        high=sum(top)
        low=10200*(1+signs[4]*.0035)
        threshold=2.5*(1+signs[5]*.002)+signs[6]*.010
        leakage=signs[7]*1e-7
        def at(pin):
            return pin+sum((pin/low+leakage)*r for r in top)
        tau=25e-12/(1/low+1/high)
        # A bound for any nonnegative reservoir voltage below the feed voltage.
        lag=tau*(550/646/45e-6)*low/(low+high)
        assert lag<.001
        rows.append(dict(signs=signs,trip_V=at(threshold),overdrive20_V=at(threshold+.020),
                         ready_V=at(threshold+.021),delay_s=tau,lag_V=lag))
    assert len(rows)==256
    low=min(r['trip_V'] for r in rows)
    high=max(r['trip_V'] for r in rows)
    ready=max(r['ready_V'] for r in rows)
    for a,b in zip((low,high,ready),[*previous['allocated_rising_V'],previous['full_overdrive_by_V']]):
        assert abs(a-b)<1e-9
    assert low>285.424 and ready<297.4
    cap=45e-6
    stored=120e-9*40+2*20e-9
    stray=1e-9*550
    delay=150e-6
    feed=297.4+(550-297.4)*(-math.expm1(-delay/(646*cap)))
    peak=feed+(stray+stored)/cap
    assert abs(peak-previous['bounded_pre_peak_V'])<1e-10 and peak<300
    # Ignore any current drawn by the comparator network. Count all off leakage.
    drain=111000
    tail=100e-6
    fall=peak/drain-tail
    assert fall>0
    # Single pickup faults, with no credit for unrelated overcurrent protection.
    failures={
       'open_any_high':dict(pin_max_V=10200*1.0035*100e-9,consequence='blind'),
       'short_low':dict(pin_max_V=0,consequence='blind'),
       'short_any_high':dict(latest_ready_V=2.536+3*294e3*1.0035*(2.536/(10200*.9965)+100e-9),consequence='early'),
       'open_low':dict(consequence='unsafe pin voltage unless clamped'),
       'reference_high':dict(consequence='missed trip possible'),
       'reference_low':dict(consequence='early trip possible')}
    assert failures['short_any_high']['latest_ready_V']<285.424
    assert failures['open_any_high']['pin_max_V']<2.485
    # One-out-of-two trip. No claim of independent hardware or duplicated actuator.
    pair={}
    for a,b in itertools.product([True,False],repeat=2):
        pair[f'{int(a)}{int(b)}']=bool(a or b)
    return dict(cb338_sha256=sha256(OLD.read_bytes()).hexdigest(),hardware_verified=False,release=False,
        trip_V=[low,high],ready_V=ready,maximum_lag_uV=max(r['lag_V'] for r in rows)*1e6,
        feed_V=feed,charge_C=stored+stray,peak_V=peak,room_V=300-peak,
        time_to_limit_us=1e6*646*cap*math.log((550-297.4)/(550-300+(stray+stored)/cap)),
        drain_net_A=fall,leak_equilibrium_V=tail*drain,blind_time_without_drain_s=(300-peak)*cap/tail,
        single_fault=failures,dual_detector_trip_truth=pair,rows=rows)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    doc=bounds()
    encoded=json.dumps(doc,indent=1,allow_nan=False)+'\n'
    if sys.argv[-1]=='--save':OUT.write_text(encoded)
    assert json.loads(OUT.read_text())==json.loads(encoded)
    print({k:v for k,v in doc.items() if k not in ('rows','single_fault')})
