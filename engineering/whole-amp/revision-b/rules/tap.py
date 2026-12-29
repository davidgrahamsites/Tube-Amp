"""Trace separate sense, load and damping branches at the fixed output tap."""
from math import pi,sqrt,hypot


def stress(ohms,uf,hz,v,nh):
    xc=1e6/(2*pi*hz*uf)
    x=xc-2*pi*hz*nh*1e-9
    current=v/hypot(ohms,x)
    inphase=current**2*ohms/v
    quad=current**2*x/v
    speaker=v/4
    return dict(loop_nH=nh,ohm=ohms,cap_uF=uf,hz=hz,tap_rms_V=v,series_rms_A=current,
                R151_W=current**2*ohms,C151_rms_V=current*xc,capacitor_short_A=v/ohms,
                capacitor_short_W=v**2/ohms,resistor_short_A=v/xc,short_with_leads_A=v/abs(x),
                critical_hz=(1/(2*pi*sqrt(nh*1e-9*uf*1e-6)) if nh else None),
                total_4ohm_A=hypot(speaker+inphase,quad))


def check(read):
    wires=read('wire-map')['interfaces']
    p={r['ref']:r for r in read('main-packages')['parts']}
    assert wires['M-fb']['contacts']==['OT_4','GND']
    assert p['JM037']['pins']=={'1':'OT_4'}
    assert p['R151']['pins']=={'1':'OT_4','2':'DAMP'}
    assert p['C151']['pins']=={'1':'DAMP','2':'GND'}
    assert p['R31']['pins']==p['C150']['pins']=={'1':'OT_4','2':'NFB_NODE'}
    v=sqrt(25*4)
    rows=[]
    for hz in [20,1000,10000,20000,100000]:
        for uf in (1.98,2.2,2.42):
            # Include the interior maximum of R/(R^2+X^2).
            low,high=4.7*.95,4.7*1.05
            for nh in (0,1000):
                x=1e6/(2*pi*hz*uf)-2*pi*hz*nh*1e-9
                assert x>0
                for ohms in sorted({low,4.7,high,min(high,max(low,x))}):
                    rows.append(stress(ohms,uf,hz,v,nh))
    worst=v*v/(4.7*.95)
    # TR100FBE4R70 case 25 C -> 100 W. 175 C -> zero.
    high=4.7*1.01*1.015*1.01
    low=4.7*.99*.985*.99
    other=.05
    assert low>=4.465 and high+other<=4.935
    bounds=dict(estimated_low_ohm=low,estimated_high_ohm=high,allowed_extra_ohm=other,
               high_installed_ohm=high+other,room_left_ohm=4.935-high-other,
               absolute_W=worst,peak_W=2*worst,allow_100_C_W=100*(175-100)/(175-25),
               total_case_air_K_W=(100-70)/worst, contact_allowance_K_W=.25,
               sink_to_air_K_W=(100-70)/worst-.25,
               C151_100kHz_W=(v/4.465)**2*.0043,C151_delta_C=(v/4.465)**2*.0043*23,
               ceiling_nH=1000,reference_capacitor_nH=18)
    return dict(scope='Separate external branch. Fixed 10 V RMS sine across a 4 ohm load. Sweep two series inductances. The R short example keeps ideal C only. No core loss or reactive speaker model. 100 kHz is a diagnostic, not a power target.',
                data=rows,limits=bounds)
