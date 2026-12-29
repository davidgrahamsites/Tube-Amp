"""Match the previous U2 input amplitude. Solve the additional passive dissipation and contact current."""
from math import pi,isclose
import model_f
import loads_b as shared
baseline=shared.control.adjusted
CONTACT=1.


def equivalent(row,ohms):
    # The common filter calculation needs the complete series path to the ideal AC bias reference.
    if not row:return None
    fit=row['fit']
    corner=fit['corner']
    values=list(corner['after'])
    assert len(values)==9 and values[-2]>1000 and values[-1]>0
    values[-2]+=ohms
    return dict(row,fit=dict(fit,corner=dict(corner,after=values)))


def replay(source,signal,stress):
    s=source.copy()
    heat=source['support_W'].copy()
    assert s['rail_V']==15. and len(heat)==61
    r=22000*(.99 if stress else 1.)
    leak=heat['C2']/s['mid_V']
    top=(15.+leak*r)/(2*r+CONTACT)
    mid=(top-leak)*r
    assert abs(mid+top*(r+CONTACT)-15.)<1.e-12
    remote=top**2*CONTACT
    heat.update(R1=top**2*r,R2=mid**2/r,C2=mid*leak)
    assert abs(heat['R1']+heat['R2']+heat['C2']+remote-15*top)<1.e-14
    ohms=499.*(1.01 if stress else 1.)
    ratio=1.
    diss=0.
    if signal:
        f=signal['request']['hz']
        rin,c10=signal['fit']['corner']['after'][-2:]
        z=rin+1/(2j*pi*f*c10)
        ratio=abs(z+ohms)/abs(z)
        v=s['U1_Vpk']*ratio
        mean_sq=.5*(v/abs(z+ohms))**2
        assert isclose(mean_sq*rin,s['U2_signal_input_W'],rel_tol=1.e-10)
        diss=ohms*mean_sq
        for key in ('R3','R4','R5','R6'):heat[key]*=ratio**2
        s.update(U1_Vpk=v,J1_Vpk=s['J1_Vpk']*ratio,J1_import_W=s['J1_import_W']*ratio**2)
    # Use equal U1 device heat. Account for the changed real output at the power inlet.
    delta=(ratio**2-1)*(s['U1_out_W']-s['U2_signal_input_W'])+diss
    u1=s['U1_A']+delta/15.
    rail=s['support_rail_A']+delta/15.+top-s['R1_A']
    assert abs(heat['U1']-(15*u1-s['U1_out_W']-delta))<1.e-12
    # Keep the 61-component interface until the loads are split. Never deposit the R18 loss at U1.
    heat['U1']+=diss
    s.update(support_W=heat,support_total_W=sum(heat.values()),support_rail_A=rail,filter_A=top+u1,
        U1_A=u1,U1_out_W=s['U1_out_W']+delta,mid_V=mid,R1_A=top,external_contacts_W=s['external_contacts_W']+remote,
        transfer=dict(contact_ohm=CONTACT,contact_W=remote,mid_V=mid,divider_A=top,resistance_ohm=ohms,
         R18_W=diss,R19_W=0.,signal_correction=ratio,U1_estimated_output_change_W=delta,
         U1_device_heat_held=True,fixed_U2_signal=True,linear_positive_arm=True,muted_transfer=False))
    residual=rail*15+s['J1_import_W']-sum(heat.values())-s['U2_pin_W']-s['external_contacts_W']
    assert abs(residual)<1.e-12
    return s


def adjusted(signal,stress,kind):
    support,state=baseline(signal,stress,kind)
    return replay(support,signal,stress),state
