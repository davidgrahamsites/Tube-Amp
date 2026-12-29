"""Analyze all measured crossings and the complete closed-loop trace."""
import numpy as np

THRESHOLDS = {'phase_deg':45, 'gain_dB':10, 'tail_error_mV':0.1, 'tail_us':10}


def crossings(x):
    return np.flatnonzero(np.diff(x<0))


def metrics(f,z):
    assert len(f)==len(z) and np.all(np.diff(f)>0)
    hz=np.log10(f)
    mag=20*np.log10(abs(z))
    phase=np.rad2deg(np.unwrap(np.angle(z)))
    assert mag[0]>0 and mag[-1]<0 and -180<phase[0]<180
    def at(i,a,b):
        w=a[i]/(a[i]-a[i+1])
        return float((1-w)*b[i]+w*b[i+1])
    unity=[(10**at(i,mag,hz),180+at(i,mag,phase)) for i in crossings(mag)]
    inversion=[(10**at(i,z.imag,hz),-at(i,z.imag,mag)) for i in crossings(z.imag)
               if at(i,z.imag,z.real)<0]
    pm=min(x[1] for x in unity)
    gm=min((x[1] for x in inversion),default=None)
    return dict(unity_Hz_PM_deg=unity,negative_real_Hz_GM_dB=inversion,
                min_distance_to_minus_one=float(min(abs(1+z))),
                minimum_phase_deg=pm,minimum_gain_dB=gm,
                passed=bool(len(unity)==1 and pm>=THRESHOLDS['phase_deg'] and
                            gm is not None and gm>=THRESHOLDS['gain_dB']))


def step(t,v):
    assert np.isfinite(v).all() and np.all(np.diff(t)>0)
    us=t*1e6-1
    mv=(v-v[0])*1000
    error=np.abs(mv-10)
    bad=np.flatnonzero(error>THRESHOLDS['tail_error_mV'])
    tail=(us>=160-THRESHOLDS['tail_us'])
    last=bad[-1]+1 if len(bad) else 0
    settled=float(us[last]) if last<len(t) else None
    return dict(points=len(t),peak_mV=float(np.max(mv)),peak_us=float(us[np.argmax(mv)]),
                max_error_after_1us_mV=float(np.max(error[us>=1])),
                settle_us=settled,tail_mV=float(max(error[tail])),
                tail_pp_mV=float(np.ptp(mv[tail])),
                passed=bool(max(error[tail])<=THRESHOLDS['tail_error_mV']))

