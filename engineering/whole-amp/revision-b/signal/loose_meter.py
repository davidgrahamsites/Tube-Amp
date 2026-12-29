"""Bound the indications for one DT9205A data sheet. No calibration or winding choice."""
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
D=lambda x:Decimal(str(x))
SPEC='https://www.mantech.co.za/datasheets/products/DT9205A-190514A.pdf#page=2'


def bound(x,pct,count,step):
    reading=D(x)
    u=abs(reading)*D(pct)/100+D(count)*D(step)
    return (reading-u,reading+u)


def display_range(r):
    return [float(min(r)),float(max(r))]


def compare(bench):
    short,low,cap=(bench[k] for k in ('probes_ohm','low_ohm','capacitance_nf'))
    ohm=lambda x:bound(x,.8,3,.1)
    kohm=lambda x:bound(x,.8,1,.1)
    a,b=bench['p1_ohm']
    p1=[ohm(a)[0],ohm(b)[1]]
    p2=ohm(bench['p2_ohm'])
    # Bound each indication independently. Do not assume exact cancellation of gain, offset or contacts.
    low_pair=(ohm(low)[0]-ohm(short)[1],ohm(low)[1]-ohm(short)[0])
    low_possible=[max(D(0),low_pair[0]),low_pair[1]]
    parts=[kohm(k) for k in bench['resistors_kohm']]
    parallel=[x*y/(x+y) for x,y in zip(*parts,strict=True)]
    indicated=kohm(bench['parallel_kohm'])
    c=bound(cap,2.5,3,.01)
    span=(D('2.7')*D('.95'),D('2.7')*D('1.05'))
    assert p1[1]>p2[0] and max(p1)<p2[1] and p2[0]>p1[0]
    assert low_pair[0]<0<low_possible[1] and indicated[0]<D('49.5')<indicated[1]
    assert parallel[0]<D('49.5') and parallel[1]>D('49.5')
    assert c[0]<span[0]<D(cap)<c[1]<span[1]
    assert all(abs(D(x)-D(100))<D(1) for x in bench['resistors_kohm'])
    overlap=p1[1]-p2[0]
    return dict(meter_note='Conditional on matching model, ranges, accuracy period and environment. No contact spread added.',
        conditions='First year, 23 ±5 °C and below 75% RH. Counts from the reported decimal places.',
        spec=SPEC,p1_ohm=display_range(p1),p2_ohm=display_range(p2),overlap_ohm=float(overlap),
        independent_difference_ohm=display_range(low_pair),physical_difference_ohm=display_range(low_possible),
        individual_kohm=[display_range(p) for p in parts],predicted_parallel_kohm=display_range(parallel),
        parallel_kohm=display_range(indicated),cap_nF=display_range(c),marked_span_nF=display_range(span),
        lower_headroom_pF=float((D(cap)-span[0])*1000),cmargin_nF=float(c[1]-D(cap)),
        delta_percent=float(100*(D(cap)/D('2.7')-1)),matched_meter=False,calibrated=False,
        reader=sha256(Path(__file__).read_bytes()).hexdigest(),approved=False,actual_error=None)
