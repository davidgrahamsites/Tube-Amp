"""Read-only bounds for one more copy of the same indicated winding-current block."""
from math import exp, isfinite, nextafter, inf, sqrt

RATE=32000
WIDTH=3200
RECOVERY=9600
OPEN=.264
SLOW=.275
FAST=.450
TIMES={(60,12800),(60,128000),(50,12800),(50,25600),(50,128000)}


def envelope(**fields):
    return dict(release=False,operation_authorized=False,hardware_verified=False,
                scope='Historical comparison only. No reset or equipment control.',**fields)


def refused(reason):
    return envelope(valid=False,hold=True,reason=reason)


def number(x):
    if type(x) not in (int,float) or not isfinite(x) or x<0:
        raise ValueError('A nonnegative, finite bound is required')
    return x


def timing(rate,hz,samples,width,recovered):
    if any(type(x)!=int for x in (rate,hz,samples,width,recovered)):
        raise ValueError('Unknown sample timing')
    if rate!=RATE or (hz,samples) not in TIMES or samples*hz%RATE:
        raise ValueError('Unstudied timing or drifting line phase')
    if width!=WIDTH or samples-width<RECOVERY or recovered<RECOVERY:
        raise ValueError('Wrong event width or incomplete recovery')
    return exp(-samples/RATE)


def high(x):
    return nextafter(number(x),inf)


def bound(memory,history,forcing):
    # Round each positive term upward. No display rounding or archive tolerance here.
    h2=high(number(history)**2)
    q=high(forcing)
    projected=high(sqrt(high(high(high(memory)*h2)+q)))
    fixed=high(sqrt(high(q/nextafter(1-high(memory),0.))))
    return projected,fixed


def compare(*,clock,previous,openings,slow,fast,forcing):
    """Use only upper bounds from a checked adapter. Never infer missing history as zero."""
    try:
        if type(previous)!=bool or type(clock)!=tuple or len(clock)!=5:
            raise ValueError('Unknown prior latch or timing')
        memory=timing(*clock)
        # One record for each half, optionally repeated at the second sample phase.
        if type(openings)!=tuple or len(openings) not in (2,4):
            raise ValueError('Need both winding halves')
        if type(forcing)!=tuple or len(forcing)!=len(openings):
            raise ValueError('Incomplete block')
        if any(type(q)!=tuple or len(q)!=2 for q in openings):
            raise ValueError('Need two openings per half')
        start=max(number(q[0]) for q in openings)
        second=max(number(q[1]) for q in openings)
        strength=max(number(x) for x in forcing)
        peak_slow,peak_fast=number(slow),number(fast)
        next_A,periodic=bound(memory,second,strength)
        checks={'prior latch':previous,'first opening':start>=OPEN,'second opening':second>=OPEN,
                'next opening':next_A>=OPEN,'fixed opening':periodic>=OPEN,
                'slow':peak_slow>=SLOW,'fast':peak_fast>=FAST}
        blocked=[k for k,v in checks.items() if v]
        return envelope(valid=True,hold=bool(blocked),reasons=blocked,previous_latched=previous,
            history_A=second,memory=memory,block_A2=strength,next_A=next_A,periodic_A=periodic,
            next_margin_A=OPEN-next_A,periodic_margin_A=OPEN-periodic,slow_A=peak_slow,fast_A=peak_fast)
    except (ArithmeticError,ValueError,TypeError) as exc:
        return refused(str(exc))
