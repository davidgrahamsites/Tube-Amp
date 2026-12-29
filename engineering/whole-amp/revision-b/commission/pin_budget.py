"""Compare stored idle currents with the experimental grid allocation. No test authorization."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
import math
import pins

KEYS=('V5','V6')
LIMITS={'V5':2,'V6':2,'common':16,'total':20}
RECORD=('idle_sha256','source','common_basis','same_interval','all_other_paths_bounded',
        'includes_common_probe','positive_common_uA')


def exact(x):
    # Convert the saved decimal representation once. Avoid binary rounding at the comparison boundary.
    return Fraction(str(x))


def classify(lo,hi,limit):
    if lo<0 or lo>hi:raise ValueError('Invalid current interval')
    label='within' if hi<=limit else 'above' if lo>limit else 'unresolved'
    def outward(x,side):
        f=float(x)
        if not math.isfinite(f):raise ValueError('Nonfinite current bound')
        if (Fraction.from_float(f)-x)*side<0:f=math.nextafter(f,math.copysign(math.inf,side))
        return f
    return dict(lower_uA=outward(lo,-1),upper_uA=outward(hi,1),allocation_uA=limit,comparison=label)


def loaded(side):
    """Keep the pin meter in the loaded case. Bound positive currents independently of a hidden sink."""
    def interval(n):return tuple(exact(v) for v in side[n])
    mmax=exact(side['mask_uA'])
    params=[interval(k) for k in ('bus_V','pin_V','return_ohm','stop_ohm','meter_ohm')]
    values=[]
    for b,p,r,s,m in product(*params):
        meter=-10**6*p/m
        total=10**6*(p-b)/(r+s)
        inferred=total-meter
        ceiling=(inferred+mmax)*(1+s/r)
        values.append((meter,total,inferred,ceiling,ceiling+meter))
    meters,totals,inferred,ceilings,ceilings_with_load=zip(*values)
    # A minimum of a sum can be bounded by the sum of independent minima.
    # For the upper bound combine the two terms first to preserve their dependence on p and m.
    low=max(Fraction(),min(inferred))
    high=max(ceilings)
    lower=max(min(meters)+low,min(totals))
    upper=max(ceilings_with_load)
    if high<low or upper<lower:raise ValueError('Resolve opposing current and polarities')
    return (lower,upper),(low,high),(min(meters),max(meters))


def check(idle,info,digest):
    original=pins.analyze(idle)
    pins.exact(info,RECORD)
    if len(digest)!=64 or info['idle_sha256']!=digest:raise ValueError('The common record does not match the two sockets')
    for key in ('source','common_basis'):pins.word(info[key])
    for key in ('same_interval','all_other_paths_bounded','includes_common_probe'):
        if info[key] is not True:raise ValueError('Bound common positive current over the same quiet interval')
    pins.pair(info['positive_common_uA'])
    bus=tuple(exact(v) for v in info['positive_common_uA'])
    if bus[0]<0:raise ValueError('Negative common current cannot cancel positive leakage')
    bounds={'common':bus}
    detail={}
    for key in KEYS:
        bound,internal,load=loaded(idle[key])
        bounds[key]=bound
        detail[key]=dict(excluding_pin_probe=classify(*internal,LIMITS[key]),probe_uA=[float(v) for v in load])
        if not math.isclose(float(internal[1]),original['sockets'][key]['combined_positive_upper_uA'],abs_tol=1.e-8,rel_tol=1.e-12):
            raise ValueError('Resolve inconsistent current estimates')
    bounds['total']=tuple(sum(q[i] for q in bounds.values()) for i in (0,1))
    results={key:classify(*bounds[key],limit) for key,limit in LIMITS.items()}
    return dict(source=info['source'],record=idle['record'],line_V=idle['line_V'],idle_sha256=digest,
      comparison=results,components=detail,quiet=original['sockets'],hardware_verified=False,release=False,
      operation_authorized=False,scope='Saved quiet readings only. Pin and common meters remain in the primary comparison. Excluding a pin meter subtracts its current at the observed voltage. No value predicts the new operating point after removing it. Limits are study allocations only. Every slot and the total require separate review.')


def read(idle_file,bus_file):
    raw=idle_file.read_bytes()
    other=bus_file.read_bytes()
    def parse(content):
        return json.loads(content.decode('utf-8-sig'),object_pairs_hook=pins.collect,parse_float=float)
    result=check(parse(raw),parse(other),sha256(raw).hexdigest())
    result['common_sha256']=sha256(other).hexdigest()
    return result


if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('Supply the stored idle JSON and the matching common-current JSON.')
    print(json.dumps(read(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
