"""Compute speaker-terminal watts and error intervals. No file access or device commands."""
from math import pi
import numpy as np
from watts import require


def phasors(x):
    """Return one-sided RMS phasors, with single weights for DC and the Nyquist bin."""
    y=np.fft.rfft(x)/len(x)
    y[1:-1]*=np.sqrt(2.)
    return y


def halves(x,k,c):
    pair=[np.fft.rfft(y)[k//2] for y in np.split(x,2)]
    require(min(map(abs,pair))>1.e-10,'Missing fundamental in one half')
    step=pair[1]/pair[0]
    drift=abs(abs(step)-1)
    phase=abs(np.angle(step,deg=True))
    require(drift<=c['max_half_change_fraction'] and phase<=c['max_phase_shift_deg'],
            'Check coherence, tone level and settling on both channels')
    return dict(fraction=float(drift),deg=float(phase))


def timing(amps,rate,tau):
    """Bound the RMS difference for any one constant delay up to tau. Keep Nyquist unresolved."""
    f=np.linspace(0,rate/2,len(amps))
    chord=2*np.sin(np.minimum(pi/2,pi*f*tau))
    chord[-1]=2.
    return float(np.linalg.norm(chord*amps))


def reduce_pair(v,i,rate,k,c,power_bounds):
    require(v.ndim==i.ndim==1 and len(v)==len(i) and len(v)%2==0 and k%2==0 and k>0,
            'Use paired channels, even samples and even cycles')
    require(np.isfinite(v).all() and np.isfinite(i).all() and 10*k<len(v)//2,'Check samples and bandwidth')
    change=dict(voltage=halves(v,k,c),current=halves(i,k,c))
    u,a=phasors(v),phasors(i)
    vrms,irms=[float(np.sqrt(x@x/len(x))) for x in (v,i)]
    p=float(np.mean(v*i))
    bins=(u*np.conj(a)).real
    va=vrms*irms
    require(abs(p-bins.sum())<1.e-9*(1+va) and abs(p)<=va+1.e-10,'Power balance failed')
    v1,i1=[float(abs(x[k])) for x in (u,a)]
    dv=c['waveform_bound_Vrms']
    di=c['waveform_bound_Arms']
    require(v1>dv and i1>di,'Fundamental below the declared error')
    phi=float(np.angle(u[k]/a[k],deg=True))
    delay=c['relative_delay_bound_s']
    dphi=min(180.,c['phase_bound_deg']+360*c['tone_Hz']*delay)
    limits=list(map(float,power_bounds(v1,i1,phi,dv,di,dphi)))
    # The calibration and current conversion bounds apply to the whole aligned
    # waveform. Add the time displacement once. A time shift preserves the RMS norm.
    dt=timing(a,rate,delay)
    error=vrms*(di+dt)+irms*dv+dv*(di+dt)
    require(all(np.isfinite([*limits,error])) and limits[0]-1.e-10<=bins[k]<=limits[1]+1.e-10,
            'Invalid uncertainty interval')
    h=k*np.arange(2,11)
    harm=float(bins[h].sum())
    dc=float(bins[0])
    z=u[k]/a[k]
    return dict(real_W=p,real_interval_W=[p-error,p+error],apparent_VA=va,power_factor=p/va,
        voltage_Vrms=vrms,current_Arms=irms,V1_rms=v1,I1_rms=i1,voltage_minus_current_deg=phi,
        fundamental_phase_bound_deg=dphi,Z1_ohm=[float(z.real),float(z.imag)],P1_W=float(bins[k]),
        P1_interval_W=limits,AC_W=p-dc,DC_W=dc,H2_through_H10_W=harm,
        other_W=float(p-bins[k]-harm-dc),timing_contribution_Arms=dt,
        voltage_THD_pct=float(100*np.linalg.norm(u[h])/v1),current_THD_pct=float(100*np.linalg.norm(a[h])/i1),
        drift=change,check_polarity=limits[0]<=0 or p-error<=0)


def summarize(rows):
    require(len(rows)==4,'Require four independent files')
    def span(key):
        lo,hi=zip(*(r[key] for r in rows),strict=True)
        return dict(range_W=[min(lo),max(hi)],common_interval=max(lo)<=min(hi))
    real=span('real_interval_W')
    tone=span('P1_interval_W')
    return dict(real=real,fundamental=tone,
        suspect_polarity_or_low_resolution=any(q['check_polarity'] for q in rows),
        voltage_THD_pct=[min(r['voltage_THD_pct'] for r in rows),max(r['voltage_THD_pct'] for r in rows)],
        current_THD_pct=[min(r['current_THD_pct'] for r in rows),max(r['current_THD_pct'] for r in rows)],
        floor_and_filter_review_required=True,operation_authorized=False)
