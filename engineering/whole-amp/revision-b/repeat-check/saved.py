"""Read one closed, continuous sample file. No timer, write path or device interface."""
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np
import guard

COMMISSION=Path(__file__).resolve().parents[1]/'commission'
sys.path.insert(0,str(COMMISSION))
import inhibit

events=inhibit.events
w=events.w


def reader():
    if (Path(inhibit.__file__).resolve()!=COMMISSION/'inhibit.py' or
        (w.RATE,w.SLOW,w.FAST,inhibit.OPEN_LIMIT,inhibit.MIN_RECOVERY,inhibit.MAX_WIDTH)!=
        (guard.RATE,guard.SLOW,guard.FAST,guard.OPEN,guard.RECOVERY,guard.WIDTH)):
        raise ValueError('Original latch settings changed')


def capture(csv,meta,markers):
    # Load once so the latch and extension see precisely the same bytes.
    reader()
    inputs,config,stamps=events.reader.load(csv,meta)
    raw=markers.read_bytes()
    info=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=events.reader.distinct)
    view=events.compare(inputs,info,stamps['csv_sha256'])
    view.update(source=config['source'],events_sha256=sha256(raw).hexdigest(),**stamps)
    return inputs,view,inhibit.inspect(view)


def scan(inputs,view,prior,retained,period_samples):
    codes,phase,hz,err,_=inputs
    if type(retained)!=bool or type(prior['latched'])!=bool:
        raise ValueError('Unknown latch')
    if type(period_samples)!=int or type(hz)!=int:
        raise ValueError('Unknown opening interval or frequency')
    rows=view['segments']
    commands=rows[1::2]
    gaps=rows[2::2]
    rate=view['summary']['recorded_rate_Hz']
    if len(commands)<2 or len(commands)!=len(gaps):
        raise ValueError('Missing markers')
    memory=guard.timing(rate,hz,period_samples,guard.WIDTH,guard.RECOVERY)
    for a,b in zip(commands,gaps,strict=True):
        guard.timing(rate,hz,period_samples,a['stop']-a['first'],b['stop']-b['first'])
    if any(b['first']-a['first']!=period_samples for a,b in zip(commands,commands[1:])):
        raise ValueError('Unverified or mixed timing')
    upper=w.inputs(codes)[1][w.SKEW:-w.SKEW]
    waves=[possible*upper for _,possible in w.assign(phase,err)]
    n=round(rate/hz)
    fast=view['summary']['fast']['peak_range_A'][1]
    slow=view['summary']['slow']['peak_range_A'][1]
    latched=retained or prior['latched']
    screens=[]
    for i,(a,b) in enumerate(zip(commands,commands[1:]),1):
        blocks=[x[a['first']-w.SKEW:b['first']-w.SKEW] for x in waves]
        if any(len(x)!=period_samples or not np.isfinite(x).all() for x in blocks):
            raise ValueError('Invalid held samples')
        openings=tuple((a['halves'][s]['prior_A'][1],b['halves'][s]['prior_A'][1])
                       for s in ('positive','negative'))
        forcing=tuple(float(w.slow(x,0.)[-1])**2 for x in blocks)
        history=max(max(pair) for pair in openings)
        _,limit=guard.bound(memory,history,max(forcing))
        # All future starting states lie below the higher of history and the fixed point.
        # Retain the actual record peaks and test windows straddling the copied seam.
        seam=max(float(w.fast(np.r_[x[1-n:],x],n).max()) for x in blocks)
        repeated=max(float(w.slow(x,max(history,limit)).max()) for x in blocks)
        clock=(rate,hz,period_samples,guard.WIDTH,gaps[i-1]['stop']-gaps[i-1]['first'])
        answer=guard.compare(clock=clock,previous=latched,openings=openings,
            slow=max(slow,repeated),fast=max(fast,seam),forcing=forcing)
        if not answer['valid']:raise ValueError(answer['reason'])
        latched=latched or answer['hold']
        screens.append(answer)
    return guard.envelope(valid=True,hold=latched,existing=prior,retained=retained,blocks=screens)


def review(csv,meta,markers,*,retained=None,period_samples=None):
    """Require an explicit previous latch and expected marker spacing. Only a veto can be added."""
    try:
        return scan(*capture(csv,meta,markers),retained,period_samples)
    except (OSError,ArithmeticError,TypeError,ValueError,IndexError,KeyError,AttributeError,
            events.reader.csv.Error) as err:
        return guard.refused(str(err))
