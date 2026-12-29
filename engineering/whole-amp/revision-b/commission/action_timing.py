"""Compare saved shutdown markers with a synchronized source history. No instrument access."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import bias_source

PERIOD_NS=1_000_000_000//bias_source.RATE
EDGES=('request','preamp_off','screen_on','primary_start','primary_end')
BUDGETS={'preamp_off':150_000,'screen_on':2_000_000,'primary_start':20_000_000}
FIELDS={'capture_sha256','metadata_sha256','trace_sha256','trace_span_ns','source_zero_ns',
        'clock_error_ns','basis','markers_ns','synchronized','intact'}


def interval(pair):
    if type(pair)!=list or len(pair)!=2 or any(type(v)!=int for v in pair) or pair[0]>pair[1]:
        raise ValueError('Use an ordered pair of integer nanoseconds')
    return pair


def subtract(later,earlier):
    if later is None or earlier is None:return None
    a,b=interval(earlier)
    c,d=interval(later)
    return [c-b,d-a]


def compare(delay,limit):
    if delay is None:return 'missing'
    lo,hi=interval(delay)
    if hi<0:return 'reversed'
    if lo<0:return 'order unresolved'
    if lo>limit:return 'late'
    if hi>limit:return 'limit unresolved'
    return 'inside model interval'


def align(src,record,trace_id):
    if type(record)!=dict or set(record)!=FIELDS:
        raise ValueError('Check timing fields')
    if record['intact'] is not True or record['synchronized'] is not True:
        raise ValueError('Intact synchronized records required')
    for key in ('capture_sha256','metadata_sha256'):
        if record[key]!=src[key]:raise ValueError('Mismatched JP027.1 inputs')
    if record['trace_sha256']!=trace_id:raise ValueError('Mismatched timing trace')
    notes=record['basis']
    if type(notes)!=str or notes.strip().lower() in {'','?','none','unknown','pending','n/a'}:
        raise ValueError('State the time reference, signal definitions and uncertainty basis')
    start,end=interval(record['trace_span_ns'])
    if start>=end:raise ValueError('Invalid timing record span')
    zero=record['source_zero_ns']
    err=record['clock_error_ns']
    if type(zero)!=int or type(err)!=int or err<0:raise ValueError('Check alignment and timing uncertainty')
    if end<zero-err or start>zero+err+(src['samples']-1)*PERIOD_NS:
        raise ValueError('The saved records do not overlap')
    edges=record['markers_ns']
    if type(edges)!=dict or set(edges)!=set(EDGES):raise ValueError('Check marker names')
    for name,pair in edges.items():
        if pair is None:continue
        a,b=interval(pair)
        if a<start or b>end:raise ValueError(f'{name} outside the timing record')
    request=edges['request']
    checks={}
    for name,limit in BUDGETS.items():
        d=subtract(edges[name],request)
        checks[name]=dict(delay_ns=d,model_ns=limit,comparison=compare(d,limit))
    travel=subtract(edges['primary_end'],edges['primary_start'])
    checks['primary_travel']=dict(delay_ns=travel,model_ns=10_000,comparison=compare(travel,10_000))
    # When subtracting two markers on the same clock, their common origin cancels.
    # Relative channel skew and drift must already be in each marked interval.
    early=src['earliest_request_index']
    late=src['request_by_index']
    lower=None if early is None else zero+early*PERIOD_NS-err
    upper=None if late is None else zero+late*PERIOD_NS+err
    if request is None:state='missing'
    elif lower is None:state='no predicted request in source record'
    elif request[1]<lower:state='before source prediction'
    elif upper is None:state='no forced crossing'
    elif request[0]>upper:state='after source prediction'
    elif lower<=request[0] and request[1]<=upper:state='inside source range'
    else:state='overlaps source range'
    last=src['samples']-1
    return dict(release=False,hardware_verified=False,operation_authorized=False,
        source=src['source'],source_sha256=src['capture_sha256'],metadata_sha256=src['metadata_sha256'],
        trace_sha256=trace_id,source_assessment=src['absolute_or_change']['comparison'],
        earliest_prediction_ns=lower,bound_prediction_ns=upper,request_ns=request,source_relation=state,
        prediction_after_last_sample=any(i is not None and i>last for i in (early,late)),
        missing_markers=[k for k in EDGES if edges[k] is None],timing=checks,
        scope='Intervals use reported bounds on manually identified events. The companion trace is identified by digest. No automatic recognition of contact separation, arc extinction, screen current or safe state. Values are model comparisons only.')


def read(data,meta,trace,markers):
    src=bias_source.read(data,meta)
    if not trace.is_file() or trace.stat().st_size==0:raise ValueError('Keep a nonempty timing trace')
    if any(trace.samefile(p) for p in (data,meta,markers)):raise ValueError('Retain the separate timing trace')
    digest=sha256()
    with trace.open('rb') as stream:
        for block in iter(lambda:stream.read(1<<20),b''):digest.update(block)
    blob=markers.read_bytes()
    obj=json.loads(blob.decode('utf-8-sig'),object_pairs_hook=bias_source.unique)
    result=align(src,obj,digest.hexdigest())
    result['markers_sha256']=sha256(blob).hexdigest()
    return result


if __name__=='__main__':
    if len(sys.argv)!=5:raise SystemExit('Supply source.csv metadata.json timing-trace markers.json')
    print(json.dumps(read(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
