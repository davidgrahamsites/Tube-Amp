"""Apply both winding detectors once. Locate crossings in a continuous saved sequence."""
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
import numpy as np
import winding_record as reader
from winding_record import winding as w


def segments(data,digest,start,stop):
    """Markers refer to this exact capture. Use a half-open interval for each event."""
    if type(data)!=dict or set(data)!={'csv_sha256','basis','events'}:
        raise ValueError('Require a source, event list and capture digest')
    if not re.fullmatch('[0-9a-f]{64}',digest) or data['csv_sha256']!=digest:
        raise ValueError('Event markers belong to a different capture')
    if type(data['basis'])!=str or data['basis'].strip().lower() in ('','?','pending','unknown','none','n/a'):
        raise ValueError('Identify the timing record')
    events=data['events']
    if type(events)!=list or len(events)<2:
        raise ValueError('Identify at least two distinct events')
    last=start
    spans=[]
    for j,pair in enumerate(events,1):
        if type(pair)!=list or len(pair)!=2 or any(type(k)!=int for k in pair):
            raise ValueError('Give the first event sample and first recovery sample')
        a,b=pair
        if not last<a<b<stop:
            raise ValueError('Require a baseline, disjoint ordered events and recorded recovery')
        if j==1:spans.append(('before',0,last,a))
        else:spans.append(('recovery',j-1,last,a))
        spans.append(('event',j,a,b))
        last=b
    return spans+[('recovery',len(events),last,stop)]


def portion(track,first,end,origin):
    """A fast window can span the prior segment. A thermal state never resets here."""
    a=first-origin
    b=end-origin
    if not 0<=a<b<=len(track[0]):raise ValueError('Event outside the analyzed interval')
    return [s[a:b] for s in track]


def compare(values,markers,digest):
    records,cycle,uncertain=w.histories(*values)
    ref=w.summary(records,cycle,uncertain)
    first=w.SKEW+cycle-1
    end=len(values[0])-w.SKEW
    spans=segments(markers,digest,first,end)
    combined=[np.maximum(x,y) for x,y in zip(*records,strict=True)]
    output=[]
    for label,index,start,stop in spans:
        fast=portion(combined[:2],start,stop,first)
        slow=portion(combined[2:],start,stop,w.SKEW)
        legs={}
        for name,tracks in zip(('positive','negative'),records,strict=True):
            # Bounds for filter state immediately before this segment, and at its last sample.
            before=start-w.SKEW-1
            after=stop-w.SKEW-1
            legs[name]=dict(prior_A=[float(x[before]) for x in tracks[2:]],
                            last_A=[float(x[after]) for x in tracks[2:]])
        output.append(dict(stage=label,event=index,first=start,stop=stop,
            fast=w.compare(*fast,w.FAST,start),slow=w.compare(*slow,w.SLOW,start),halves=legs))
    # The first cycle has valid thermal history before the first complete fast window.
    leading=w.compare(*[x[:cycle-1] for x in combined[2:]],w.SLOW,w.SKEW)
    for detector in ('fast','slow'):
        blocks=[r[detector] for r in output]
        if detector=='slow':blocks.insert(0,leading)
        for side in (0,1):
            if max(r['peak_range_A'][side] for r in blocks)!=ref[detector]['peak_range_A'][side]:
                raise ArithmeticError('Event split changed a detector peak')
        for key in ('earliest_possible_index','forced_by_index'):
            first_hit=next((r[key] for r in blocks if r[key] is not None),None)
            if first_hit!=ref[detector][key]:raise ArithmeticError('Event split changed a crossing')
    return dict(hardware_verified=False,operation_authorized=False,release=False,summary=ref,
        thermal_lead=leading,segments=output,marker_basis=markers['basis'],
        scope='Continuous file. Zero-based raw sample numbers. Stop is excluded. A crossing labels the interval containing the reading. There is no independent timing, trip, contact or safe duty decision.')


def read(data,meta,events):
    values,c,hashes=reader.load(data,meta)
    raw=events.read_bytes()
    markers=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=reader.distinct)
    result=compare(values,markers,hashes['csv_sha256'])
    result.update(source=c['source'],events_sha256=sha256(raw).hexdigest(),**hashes)
    return result


if __name__=='__main__':
    if len(sys.argv)!=4:raise SystemExit('Supply samples.csv metadata.json events.json')
    print(json.dumps(read(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
