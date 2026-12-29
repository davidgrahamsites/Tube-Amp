"""Read real and apparent power into the fitted 8 ohm speaker. Never treat its voltage as load power."""
import numpy as np


def windows(t,w,end,load,driver,bl):
    """Integrate linear voltage and current segments. Compare terminal energy with all element terms."""
    re=driver['Re_ohm']
    rm=driver['Rm_ohm']
    lm=driver['Lm_H']
    cm=driver['Cm_F']
    assert len(load['branches'])==5 and not load['series_H']
    def record(stop):
        a=stop-.100
        x=np.r_[a,t[(t>a)&(t<stop)],stop]
        dt=np.diff(x)
        assert np.all(dt>0)
        def voltage(n):
            return np.interp(x,t,w[n])
        def power(u,v):
            return float(np.sum(dt*(2*u[:-1]*v[:-1]+u[1:]*v[:-1]+u[:-1]*v[1:]+2*u[1:]*v[1:]))/(6*.1))
        def rms(u):
            return power(u,u)**.5
        def tone(y):
            # Coherent 100-cycle window. Check time refinement separately.
            samples=np.interp(a+np.arange(51200)/512000.,x,y)
            return np.fft.rfft(samples)[np.arange(1,11)*100]*np.sqrt(2)/len(samples)
        def thd(f):
            return float(100*np.linalg.norm(f[1:])/abs(f[0]))
        v=voltage('speaker')
        i=(v-voltage('coil_4'))/re
        mot=voltage('moving')
        im=voltage('meter_motion')
        position=1.e3*lm*im/bl
        dissipated=dict(voice=re*power(i,i),motion=power(mot,mot)/rm)
        stored=.5*(cm*mot**2+lm*im**2)
        left=mot
        for n,r in enumerate(load['branches']):
            right=voltage('coil_'+str(n))
            drop=right-left
            ir=drop/r['R_ohm']
            il=i-ir
            dissipated[str(n)]=power(drop,ir)
            stored+=.5*r['L_H']*il**2
            left=right
        delta=float(stored[-1]-stored[0])/.1
        actual=power(v,i)
        apparent=rms(v)*rms(i)
        vf=tone(v)
        cf=tone(i)
        z=vf[0]/cf[0]
        j=2j*np.pi*1000.
        expected=re+1/(1/rm+j*cm+1/(j*lm))+sum(1/(1/r['R_ohm']+1/(j*r['L_H'])) for r in load['branches'])
        fundamental=float((vf[0]*np.conj(cf[0])).real)
        assert 0<actual<=apparent+1.e-8
        return dict(start_s=a,stop_s=stop,samples=len(x),real_W=actual,apparent_VA=apparent,
            voltage_Vrms=rms(v),current_Arms=rms(i),terminal_peak_V=float(np.max(abs(v))),
            peak_A=float(np.max(abs(i))),power_factor=actual/apparent,
            fundamental_W=fundamental,voltage_THD_pct=thd(vf),current_THD_pct=thd(cf),
            Z1_ohm=[float(z.real),float(z.imag)],analytic_ohm=[float(expected.real),float(expected.imag)],
            relative_Z_error=float(abs(z/expected-1)),peak_linear_mm=float(np.max(abs(position))),
            stored_rate_W=delta,loss_W=dissipated,residual_W=actual-sum(dissipated.values())-delta)
    return [record(end-.1),record(end)]
