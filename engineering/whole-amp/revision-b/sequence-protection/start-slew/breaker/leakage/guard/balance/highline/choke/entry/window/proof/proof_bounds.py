"""Evaluate the isolated resistance test. Neither voltage channel alone can authorize startup."""
from test_port import indicated_peak,LEVELS,TIMES_MS

LIMITS={0:(None,2.),12:(13.,20.),24:(28.35,39.)}

def scores(span,level,ratio=1.,extra=0.,floor=28.35):
    a,b=span
    assert a<=b and ratio>=0 and extra>=0
    # For the zero limit the absolute value must be small. For each live
    # limit require positive polarity before applying the lower guard.
    scale=max(abs(a),abs(b)) if level==0 else max(0.,b)
    smallest=(0 if a<=0<=b else min(abs(a),abs(b)))if level==0 else max(0.,a)
    lo=max(0.,indicated_peak(smallest,ratio)[0]-extra)
    hi=indicated_peak(scale,ratio)[1]+extra
    bottom,top=LIMITS[level]
    if level==24:
        bottom=floor
    guaranteed=.95*top-hi
    possible=1.05*top-lo
    if bottom is not None:
        guaranteed=min(guaranteed,lo-1.05*bottom)
        possible=min(possible,hi-.95*bottom)
    return dict(low=lo,high=hi,margin=guaranteed,possible_margin=possible)


def current(window,level):
    # Independent floating current readback. Allocate ±0.5% and ±20 uA.
    a,b=window
    low=a-.005*abs(a)-.02
    high=b+.005*abs(b)+.02
    radius=max(.1,.04*level)
    return dict(low=low,high=high,margin=min(low-level+radius,level+radius-high),
                possible_margin=min(high-level+radius,level+radius-low))


def test(marks,gain=1.,paired=False):
    assert len(marks)==5 and [m['end_ms']for m in marks]==TIMES_MS
    vs=[scores(m['span_V'],u,gain,.12 if paired else 0.,28.31 if paired else 28.35) for u,m in zip(LEVELS,marks)]
    cs=[current(m['span_mA'],u)for u,m in zip(LEVELS,marks)]
    v=min(x['margin']for x in vs)
    i=min(x['margin']for x in cs)
    return dict(always=v>0 and i>0,possible=all(x['possible_margin']>=0 for x in vs+cs),
        margin_V=v,margin_mA=i,read_V=vs,read_mA=cs)
