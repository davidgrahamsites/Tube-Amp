"""Check the CB-105 scope reduction against known trip, tail, reopening and overvoltage records."""
from dataclasses import replace
from cutoff_capture import reduce_trace,Limits


def verify():
    limits=Limits('pa_V',330,0,0,0,0,0,.0001)
    samples=[dict(time_s=t*.001,raw_V=550,pa_V=v,feed_A=i) for t,v,i in
             [(0,320,.25),(1,329,.24),(2,331,.23),(5,340,.2),(8,345,0),(9,345,0),(10,345,0)]]
    r=reduce_trace(samples,limits)
    assert abs(r['elapsed_upper_s']-.007)<1e-12 and r['sampled_peak_below_350V']
    assert abs(r['positive_charge_with_current_error_C']-.00118)<1e-12
    assert not reduce_trace(samples,replace(limits,pa_error=6))['sampled_peak_below_350V']
    reopened=samples+[dict(time_s=.011,raw_V=550,pa_V=347,feed_A=.01)]
    assert reduce_trace(reopened,limits)['elapsed_upper_s'] is None
    recovered=reopened+[dict(time_s=t,raw_V=550,pa_V=347,feed_A=0) for t in (.012,.014)]
    assert not reduce_trace(recovered,limits)['interruption_within_10ms']
    assert reduce_trace(samples,replace(limits,current_error=.0002))['observed_off_s'] is None
    for invalid in (samples[2:],samples[:2],samples+[samples[-1]],samples+[dict(samples[-1],time_s=float('nan'))]):
        try:
            reduce_trace(invalid,limits)
        except ValueError:
            continue
        raise AssertionError('Invalid capture accepted')
    return True


if __name__=='__main__':
    verify()
    print('Cutoff capture regression checks passed.')
