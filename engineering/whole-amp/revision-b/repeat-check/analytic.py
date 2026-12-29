"""Analytic checks against the archived forward model. No raw-code inverse calculation."""
from math import exp, fsum, prod, sqrt
import guard

LIMITS={'open_A':.264,'before_second_A':.264,'fast_peak_A':.450,
        'slow_first_A':.275,'slow_second_A':.275}
LABELS=('CB349','RESI_trim','RESI_raw','RESI_solder')
TRIPS={'open_A':.264,'slow_A':.275,'fast_A':.450}


def coefficients(c,g):
    if len(c)!=3:raise ValueError('Three moments required')
    a,b,d=map(guard.number,c)
    u=1.+g
    return fsum([a*u*u,b*u,d])


def opening(c,g):
    one=sqrt(coefficients(c['first'],g))+.0005
    q=coefficients(c['next'],g)
    m=c['memory']
    return one,sqrt(m*one**2+q),sqrt(q/(1.-m))


def upper(cases,g):
    return tuple(map(max,zip(*(opening(c,g) for c in cases),strict=True)))


def equalities(cases,room):
    # Invert the maximum of four monotone quadratic curves. Equality is excluded.
    roots=[]
    for j in range(3):
        lo,hi=-.20,.20
        for _ in range(48):
            mid=(lo+hi)/2
            if upper(cases,mid)[j]<guard.OPEN:lo=mid
            else:hi=mid
        assert upper(cases,lo)[j]<guard.OPEN<=upper(cases,hi)[j]
        roots.append((lo+hi)/2)
    for j,k in enumerate(('open_A','before_second_A')):
        lo,hi=room['gain_at_equality'][k]
        assert lo-1e-13<roots[j]<hi+1e-13
        assert abs(upper(cases,0)[j]-room['at_no_gain_error_A'][j])<1e-10
    return roots


def gain(option,spec):
    g=guard.number(spec['gain'])
    assert spec['offset_V']==1e-4 and 0<g<=.02
    if option=='CB349':
        assert g==.02 and spec['part']=='Fixed budget'
    else:
        assert spec['part']=='PCSR2512BR100N6'
        fixed=(.0075,.001125,.002,.002)
        additions=(.001,)*LABELS[1:].index(option)
        assert abs(prod(1+x for x in fixed+additions)-1-g)<1e-14
    return g


def evaluation(case,option,train,room,phase,spec):
    v,ms,steps=case
    hz=60 if v==132 else 50
    detail=train['options'][option]
    p=room['options'][option]
    envelope=phase['results'][option]['envelopes'][-1]
    g=gain(option,spec)
    assert detail['gain']==p['gain']==phase['results'][option]['gain']==g
    assert envelope['reference_error_V']==.01 and phase['results'][option]['extra_A']==.0005
    obs=p['readings_A']
    assert envelope['maxima']==obs and set(obs)==set(LIMITS)
    flags=[k for k,x in LIMITS.items() if guard.number(obs[k])>=x]
    assert flags==p['flags']==detail['observed_pair_flags']==envelope['over_reference']
    openings=[]
    forcing=[]
    errors=[]
    trials=detail['trials']
    assert len(trials)==len(room['coefficients'])==4
    for c,t in zip(room['coefficients'],trials,strict=True):
        m=c['memory']
        assert m==exp(-ms/1000)
        q=coefficients(c['next'],g)
        first,second,fixed=opening(c,g)
        openings.append((first,second))
        forcing.append(q)
        z=first**2
        for old in t['openings_A']:
            errors.append(abs(sqrt(z)-guard.number(old)))
            z=m*z+q
        errors.append(abs(fixed-guard.number(t['periodic_opening_A'])))
        assert len(t['openings_A'])==4 and 0<=t['periodic_fast_peak_sample']<train['samples']
        assert guard.number(t['max_delta_A'])<1e-10
    def peak(key):
        return max(guard.number(t[key]) for t in trials)
    starts=list(map(max,zip(*(t['openings_A'] for t in trials),strict=True)))
    assert starts==detail['openings_A']
    curves=[peak('periodic_'+k+'_A') for k in ['opening','slow','fast']]
    assert all(curves[j]==detail['periodic_'+k+'_A'] for j,k in enumerate(('opening','slow','fast')))
    assert max(abs(starts[0]-obs['open_A']),abs(starts[1]-obs['before_second_A']),
               abs(peak('first_slow_A')-obs['slow_first_A']))<1e-10
    extreme={'open_A':max(starts[0],curves[0]),
             'slow_A':max(peak('first_slow_A'),obs['slow_second_A'],curves[1]),
             'fast_A':max(obs['fast_peak_A'],curves[2])}
    assert extreme==detail['worst_A']
    all_flags=[k for k,x in TRIPS.items() if extreme[k]>=x]
    assert all_flags==detail['flags']
    hit=next((j+1 for j,x in enumerate(starts)if x>=guard.OPEN),None)
    trips=[t['slow_trip']['burst']for t in trials if t['slow_trip'] is not None]
    assert hit==detail['first_opening_at_limit']
    assert min(trips,default=None)==detail['first_repeated_slow_trip']
    assert bool(trips)==('slow_A'in all_flags) and not any(t<=1 for t in trips)
    # The model has no external latch. Preserve every adverse paired comparison as a veto.
    answer=guard.compare(clock=(guard.RATE,hz,train['samples'],3200,9600),previous=bool(flags),
        openings=tuple(openings),forcing=tuple(forcing),slow=extreme['slow_A'],fast=extreme['fast_A'])
    assert answer['valid'] and answer['hold']==bool(flags or all_flags)
    errors.extend([abs(answer['next_A']-starts[2]),abs(answer['periodic_A']-curves[0])])
    assert max(errors)<1e-10
    return dict(option=option,gain=g,first_three_A=starts[:3],fixed_A=curves,
        pair_flags=flags,held_flags=all_flags,first_opening=hit,first_slow=min(trips,default=None),
        pair_slow_A=obs['slow_second_A'],pair_fast_A=obs['fast_peak_A'],
        max_recheck_A=max(errors),hold=answer['hold'],reasons=answer['reasons'],
        next_margin_A=answer['next_margin_A'],fixed_margin_A=answer['periodic_margin_A'],
        block_A2=answer['block_A2'])
