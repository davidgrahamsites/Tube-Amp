"""Bound possible and unavoidable JP027.1 comparisons in saved data, in integer microvolts."""
from pathlib import Path
from hashlib import sha256
import csv
import io
import json
import re
import sys

RATE=4000
HISTORY=800
UPPER=-30000000
CHANGE=1200000
ERROR=50000


def limits(samples):
    """Use a closed uncertainty interval. Do not round continuous thresholds to an ADC count."""
    if type(samples)!=list or not samples:raise ValueError('Require a nonempty list of sample intervals')
    if any(type(pair) not in (tuple,list) or len(pair)!=2 or
           any(type(v)!=int for v in pair) or pair[0]>pair[1] for pair in samples):
        raise ValueError('Require ordered pairs of integer microvolt limits')


def first_hit(samples,history,upper,change):
    """Find the first possible crossing and the first infeasible no-crossing prefix.

    To avoid either comparison, x[i] must be strictly below both active limits.
    The greatest permissible prior value gives the least restrictive later limit.
    Its supremum suffices because the inequality on the new value is strict.
    """
    limits(samples)
    if type(history)!=int or history<1 or type(change)!=int or change<=0 or type(upper)!=int:
        raise ValueError('Invalid comparison configuration')
    first=None
    forced=None
    point=None
    reasons=[]
    no_hit=[]
    for i,(lo,hi) in enumerate(samples):
        available=i>=history
        absolute=hi>=upper
        relative=available and hi-samples[i-history][0]>=change
        if first is None and (absolute or relative):
            first=i
            reasons=[k for k,test in [('absolute',absolute),('change',relative)] if test]
        if point is None and (lo>=upper or (available and lo-samples[i-history][1]>=change)):
            point=i
        if forced is not None:continue
        bound=upper
        if available:bound=min(bound,no_hit[i-history]+change)
        if lo>=bound:
            forced=i
        else:
            no_hit.append(min(hi,bound))
    if forced is not None and (first is None or forced<first):raise ArithmeticError('Time order failed')
    if point is not None and (forced is None or point<forced):raise ArithmeticError('Missed a certain crossing')
    return dict(possible_index=first,unavoidable_by_index=forced,first_certain_pair_or_level=point,
        possible_cause=reasons,comparison='reached' if forced is not None else 'unresolved' if first is not None else 'below')


def evaluate(uv):
    if len(uv)<=HISTORY:raise ValueError('Preserve more than 200 ms at 4 kS/s')
    if any(type(v)!=int for v in uv):raise ValueError('Use signed integer microvolts')
    samples=[(v-ERROR,v+ERROR) for v in uv]
    combined=first_hit(samples,HISTORY,UPPER,CHANGE)
    absolute=first_hit(samples,len(samples),UPPER,CHANGE)
    lo=combined['possible_index']
    hi=combined['unavoidable_by_index']
    return dict(release=False,hardware_verified=False,operation_authorized=False,samples=len(uv),
      absolute_only=absolute,absolute_or_change=combined,first_change_index=HISTORY,
      earliest_request_index=None if lo is None else lo+1,
      request_by_index=None if hi is None else hi+1,
      scope='Only the saved JP027.1 interval. The level comparison is active from sample zero. The added change comparison needs prior history. A missing prehistory, clock phase, threshold implementation, trip vote, motion and stored energy need separate evidence. A one-sample request delay is a model assumption only.')


FIELDS=('source','reference','calibration','timing_basis','node','sample_Hz','error_uV','range_uV',
        'synchronized','intact','within_range','settled_history')


def unique(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError('Repeated field')
        d[k]=v
    return d


def validate(meta):
    if type(meta)!=dict or set(meta)!=set(FIELDS):raise ValueError('Check metadata')
    for k in ('source','reference','calibration','timing_basis'):
        v=meta[k]
        if type(v)!=str or v.strip().lower() in {'','?','unknown','none','n/a','pending'}:
            raise ValueError('Identify source, reference and uncertainties')
    if meta['node']!='JP027.1' or type(meta['sample_Hz'])!=int or meta['sample_Hz']!=RATE:
        raise ValueError('Use the recorded source channel at 4 kS/s')
    if type(meta['error_uV'])!=int or not 0<meta['error_uV']<=ERROR:
        raise ValueError('Include all sample uncertainty in the error budget')
    limits([meta['range_uV']])
    for k in ('synchronized','intact','within_range','settled_history'):
        if meta[k] is not True:raise ValueError('Timing, intact capture, range and history required')


def parse(text,meta):
    validate(meta)
    rows=csv.reader(io.StringIO(text,newline=''),strict=True)
    if next(rows,None)!=['sample','source_uV']:raise ValueError('Check source headings')
    low,high=meta['range_uV']
    uv=[]
    for i,row in enumerate(rows):
        if len(row)!=2 or row[0]!=str(i) or not re.fullmatch(r'[+-]?[0-9]+',row[1]):
            raise ValueError('Incomplete or invalid saved sample')
        value=int(row[1])
        if not low+ERROR<value<high-ERROR:raise ValueError('Unbounded range error')
        uv.append(value)
    out=evaluate(uv)
    out['source']=meta['source']
    return out


def read(data,record):
    a,b=data.read_bytes(),record.read_bytes()
    q=parse(a.decode('utf-8-sig'),json.loads(b.decode('utf-8-sig'),object_pairs_hook=unique))
    q.update(capture_sha256=sha256(a).hexdigest(),metadata_sha256=sha256(b).hexdigest())
    return q


if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('Supply the saved source CSV and metadata JSON')
    print(json.dumps(read(Path(sys.argv[1]),Path(sys.argv[2])),allow_nan=False,indent=1))
