"""Resistive two-port reduction. Equal initial bulk voltage. J2 and U2 are separate ports."""
from inputs import path,read,native_input
import numpy as np


def matrix(foil):
    total=np.zeros((3,3))
    for n,s,origin in [('BENCH_15V','1','U2.18+U2.19'),('GND','2','U2.22+U2.25+U2.28+U2.33')]:
        doc=read(path(n,foil))
        assert doc['temperature_C']==80 and doc['tile_mm']==.5
        r=doc['groups'][n]
        assert r['anchor']==origin and r['grid_mm']==.08
        idx=[r['sinks'].index(t+'.'+s) for t in ('C21','C24','J2')]
        g=np.array(r['terminal_ohm'])[np.ix_(idx,idx)]
        total+=(g+g.T)/2
    assert np.linalg.eigvalsh(total).min()>0
    return total


def reduce_pair(r,esr=0.):
    # Convert the U2-reference loops to C21, C24 and external currents.
    b=r[:2,:2]+esr*np.eye(2)
    d=b[0,0]+b[1,1]-2*b[0,1]
    f=(b[1,1]-b[0,1])/d
    rp=np.linalg.det(b)/d
    weights=np.vstack(([f,1-f,0],[0,0,-1.]))
    # Minimize I'RI along the differential branch [1,-1,0].
    v=np.array([1.,-1.,0.])
    net=r+np.diag([esr,esr,0.])
    w=weights-np.outer((weights@net@v)/d,v)
    z=w@net@w.T
    mix=np.array([[1.,0.],[1.,1.]])
    y=mix@z@mix.T
    assert abs(y[0,0]-rp)<1e-10 and 0<f<1
    assert np.linalg.eigvalsh(y).min()>0
    return dict(each_ESR_mohm=1000*esr,initial_C21_fraction=float(f),
        U2_mohm=float(1000*rp),common_mohm=float(1000*y[0,1]),J2_mohm=float(1000*y[1,1]),
        mismatch_mohm=float(1000*d*(f-.5)**2))


def screen():
    res={}
    for f in ('nominal','thin'):
        r=matrix(f)
        res[f]=dict(order=['C21','C24','J2'],raw_mohm=(1000*r).tolist(),
            pair=[reduce_pair(r,a) for a in (0.,.061,.122)])
    return res


def budget(paths,active):
    worst=paths['thin']['pair'][1]
    peak=max(x['max_A']for x in active)
    charge=max(x['net_uC'][1]for x in active)
    short=max(x['shorter_max_uC']for x in active)
    dr=worst['U2_mohm']+worst['mismatch_mohm']
    rows=[]
    for u in (200,160,120):
        rows.append(dict(uF=u,removed_uC=u*15.75,energy_mJ=u*.0005*15.75**2,
            full_50us_A=u*.315,at_100mA_V_ms=100/u,at_100mA_50us_mV=5000/u,
            active_50us_mV=charge*1000/u,active_le_50us_plus_R_mV=short*1000/u+peak*dr))
    single=paths['thin']['raw_mohm'][1][1]+61.
    one=dict(C24_only_uF=80.,U2_mohm=single,full_50us_A=.315*80,
        steady_100mA_50us_mV=5000/80,active_le_50us_plus_R_mV=short*1000/80+peak*single)
    sink=[]
    for a in (0.,.1,1.,3.):
        # Equal bulk voltages at the left end, signed external and internal current steps.
        sink.append(dict(external_A=a,slope_V_ms=1000*(a+.1)/160,
            start_U2_drop_mV=.1*worst['U2_mohm']+a*worst['common_mohm'],
            bulk_50us_drop_mV=(a+.1)*50000/160))
    return dict(bulk=rows,C21_open=one,sink=sink,pulse_peak_A=peak,pulse_50us_uC=charge,
        shorter_bound_uC=short,peak_series_mV=peak*dr,
        short_step_ratio_U2=1-worst['common_mohm']/worst['J2_mohm'],
        short_step_U2_V=15.75*(1-worst['common_mohm']/worst['J2_mohm']),
        lumped_short_time_constant_us=.160*worst['J2_mohm'])


def wire(copper,supply,threshold):
    drill=native_input()['drill_mm']
    pad=np.pi*(drill/2)**2
    loop=copper['thin']['raw_mohm'][2][2]
    drop=1000*2*supply['rho80']/.823
    return dict(drill_area_mm2=pad,solid_reserve_mm=drill-float(np.sqrt(4*.823/np.pi)),
        stranded_example_mm=1.194,stranded_reserve_mm=drill-1.194,finished_fit_verified=False,lead_mm2=.823,minimum_d_mm=float(np.sqrt(4*.823/np.pi)),
        one_meter_pair_mohm=drop,thin_board_mohm=loop,
        drop_at_100mA_mV=.1*(drop+loop),rest_at_floor_mV=threshold-.1*(drop+loop),
        energy_only_max_uH={str(i):.05*(16**2-15.75**2)/(i*i)for i in (.100,1.)})
