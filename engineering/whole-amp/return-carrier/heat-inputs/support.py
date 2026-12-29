"""Estimate the T05-A filter and control heat. All powers in W, currents in A."""
import math


def close(a,b):
    assert math.isclose(a,b,rel_tol=2e-10,abs_tol=1e-13),(a,b)


def controls(d,v,stress=False,enable=True,play=True,fault=False):
    """J4 connects positive to enable. J5 grounds the mute command to play."""
    a=d['control']['control']['assumptions']
    r={i:d['ohm']['R'+str(i)]*(.99 if stress else 1)for i in range(7,15)}
    s=a['contact_ohm'][int(stress)]
    pin=d['spec']['controls']['active_stress_sink_uA']*1.e-6 if stress else 0.
    i_sd=pin if enable else 0.
    th=v*r[10]/(r[10]+s) if enable else 0.
    rs=s*r[10]/(r[10]+s)
    i11=(th+i_sd*r[12])/(rs+r[11]+r[12])
    cmd=th-i11*rs
    sd=(i11-i_sd)*r[12]
    i10=cmd/r[10]
    i13=v/(r[13]+s) if play else pin
    mute=i13*s if play else v-i13*(r[13]+r[14])
    i_mute=0. if play else pin
    i9=v/r[9] if fault else 0.
    mode=v-pin*r[8]
    currents=[0.,pin,i9,i10,i11,i11-i_sd,i13,i_mute]
    losses={'R'+str(k):i*i*r[k] for k,i in enumerate(currents,7)}
    pins=pin*mode+i_sd*sd+i_mute*mute
    j4=(i10+i11)**2*s
    j5=i13*i13*s if play else 0.
    amp=i13+i11+i10+pin+i9
    close(v*amp,math.fsum(losses.values())+pins+j4+j5)
    return dict(rail_A=amp,contact_W=j4+j5,pin_W=pins,R_W=losses,
                V=dict(SDZ=sd,MODSEL=mode,MUTE=mute),J4_A=i10+i11,J5_A=i13 if play else 0.)


def signal(d,row):
    """Peak phasors. A stiff ac midpoint and ideal voltage followers."""
    if row is None:return dict(R_W={'R'+str(i):0. for i in range(3,7)},J1_in_W=0.,
            U1_out_W=0.,U2_input_W=0.,J1_Vpk=0.,U1_Vpk=0.,Hz=0)
    fit=row['fit']
    r3,r4,r5,r6,c1,cf,cg,rin,c10=fit['corner']['after']
    assert len(fit['corner']['after'])==9 and min(fit['corner']['after'])>0
    hz=row['request']['hz']
    s=2j*math.pi*hz
    vo=1.+0j
    i6=s*cg*vo
    vs=vo+r6*i6
    i5=i6+s*cf*(vs-vo)
    vd=vs+r5*i5
    i4=vd/r4
    i3=i4+i5
    vi=vd+(r3+1/(s*c1))*i3
    ac=d['spec']['prior_pedal_Vpk']*(1+fit['rf_ohm']/fit['final_leg_ohm'])
    scale=ac/abs(vi)
    k=.5*scale**2
    p={'R'+str(n):k*abs(i)**2*r for n,(i,r)in enumerate(
        [(i3,r3),(i4,r4),(i5,r5),(i6,r6)],3)}
    load=vo/(rin+1/(s*c10))
    pin=k*abs(load)**2*rin
    pout=k*(vo*(s*cf*(vo-vs)+load).conjugate()).real
    ext=k*(vi*i3.conjugate()).real
    close(ext+pout,sum(p.values())+pin)
    return dict(R_W=p,J1_in_W=ext,U1_out_W=pout,U2_input_W=pin,J1_Vpk=ac,U1_Vpk=scale,Hz=hz)


def bd(d,v):
    """SLOA238A Table 3. Use one channel at idle. Retain two for comparison."""
    data=d['mode']['tables']['BD']['published_by_V']
    assert 12<=v<=18
    def interpolate(col):
        return (data['12'][col]+(v-12)*(data['18'][col]-data['12'][col])/6)*1e-3
    return interpolate('right_off_mA'),interpolate('right_on_mA')


def scenario(d,row=None,stress=False,rail=None):
    spec=d['spec']
    v=spec['rail_V'] if rail is None else rail
    heat={k:0. for k in d['pin']}
    ctrl=controls(d,v,stress)
    ac=signal(d,row)
    heat.update(ctrl['R_W'])
    heat.update(ac['R_W'])
    c2=spec['wet_caps']['C2']['leak_uA']*1e-6 if stress else 0.
    bulk=spec['wet_caps']['C21_C24']['leak_uA']*1e-6 if stress else 0.
    r1,r2=[d['ohm'][x]*(.99 if stress else 1.)for x in ('R1','R2')]
    mid=(v/r1-c2)/(1/r1+1/r2)
    top=(v-mid)/r1
    heat.update(R1=(v-mid)*top,R2=mid**2/r2,C2=mid*c2,C21=v*bulk,C24=v*bulk)
    typ,_,hot=spec['U1']['Iq_uA']
    prior_divider=spec['rail_V']/(d['ohm']['R1']+d['ohm']['R2'])
    meter=max(x['filter_A']for x in row['cycles']) if row else None
    u1=(meter-prior_divider if row else 2*typ*1e-6)+(2*(hot-typ)*1e-6 if stress else 0.)
    heat['U1']=u1*v-ac['U1_out_W']
    amps=u1+top+ctrl['rail_A']+2*bulk
    p_pin=ctrl['pin_W']+ac['U2_input_W']
    total=math.fsum(heat.values())
    close(amps*v+ac['J1_in_W'],total+p_pin+ctrl['contact_W'])
    assert min(heat.values())>=0.
    off,both=bd(d,v)
    return dict(fitted_case=row['case']if row else None,rail_V=v,stress=stress,
        support_W=heat,support_total_W=total,support_rail_A=amps,filter_A=top+u1,
        filter_meter_15V_A=meter,U1_A=u1,mid_V=mid,R1_A=top,bulk_A_each=bulk,
        control_A=ctrl['rail_A'],control_V=ctrl['V'],J4_A=ctrl['J4_A'],J5_A=ctrl['J5_A'],
        external_contacts_W=ctrl['contact_W'],J1_import_W=ac['J1_in_W'],
        J1_Vpk=ac['J1_Vpk'],Hz=ac['Hz'],U1_out_W=ac['U1_out_W'],U1_Vpk=ac['U1_Vpk'],
        U2_pin_W=p_pin,U2_signal_input_W=ac['U2_input_W'],U2_control_input_W=ctrl['pin_W'],
        U2_idle_bundle_A=off,U2_idle_bundle_W=v*off,U2_two_on_comparison_A=both,
        U2_two_on_comparison_W=v*both,U2_AVCC_reserve_W=d['mode']['separate_analog_trial_A']*v,
        unmodeled_reserve_W=d['mode']['loss_sensitivity_W'] if stress else 0.)
