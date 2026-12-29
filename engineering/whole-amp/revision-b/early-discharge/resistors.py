"""Static and energy stress candidates for Power R17, independent of the rail solver."""
from math import exp, sqrt


# Each item is (ohm, maximum working V, watts at 70 °C, zero-power ambient °C).
M=(1e6,400.,1.,155.)
K=(470e3,350.,.6,155.)
H=(680e3,300.,.5,125.)
OPTIONS={'two':(M,M),'mixed':(M,M,K),'equal680':(H,)*3,
         'equal750':((750e3,400.,1.,155.),)*3,'equal1M':(M,)*3}
DV=(300.,550.)
TOL=.05
C=60e-6


def par(r,b):
    return r*b/(r+b)


def target(b,r=1e4):
    return r*b/(b-r)


def stress(parts,dv):
    # For each survivor, maximum voltage and power with the other parts low.
    # The maximum R/(R+X)^2 occurs at R=X. Include the interior as well as endpoints.
    values=[]
    for i,(r,v,w,z) in enumerate(parts):
        x=sum(p[0] for n,p in enumerate(parts) if n!=i)*(1-TOL)
        hi=r*(1+TOL)
        y=min(hi,max(r*(1-TOL),x))
        peak=dv*hi/(hi+x)
        p=dv**2*y/(x+y)**2
        values.append(dict(worst_V=peak,margin_V=v-peak,worst_W=p,
                           margin_at_100C_W=w*(z-100)/(z-70)-p,zero_margin_ambient_C=z-(z-70)*p/w))
    return dict(max_V=max(q['worst_V']for q in values),min_margin_V=min(q['margin_V']for q in values),
                max_W=max(q['worst_W']for q in values),min_at_100C_W=min(q['margin_at_100C_W']for q in values),
                max_ambient_C=min(q['zero_margin_ambient_C']for q in values))


def selection(b,smallest,delta):
    # R17 before its own winding temperature change. Include an open string on the upper side.
    f=delta*100e-6
    lower=target(b*(1-TOL),9900)/(1-f)
    low_short=target(smallest*(1-TOL),9900)/(1-f)
    upper=target(b*(1+TOL),10100)/(1+f)
    intact=target(b*(1-TOL))/(1-f)
    return dict(min_ohm=lower,max_ohm=upper,short_min_ohm=low_short,open_max_ohm=10100/(1+f),
                no_extra_min_ohm=intact,window_including_one_backup_fault_ohm=10100/(1+f)-low_short,
                no_extra_and_intact_possible=intact<=upper)


def case(r,b,drop):
    link=par(r,b)
    return dict(R17_ohm=r,effective_ohm=link,drop_fixed_mA=drop/link*1e3,
          R17_fixed_drop_W=drop**2/r,backup_fixed_drop_W=drop**2/b,
          change_uA=(1/link-1e-4)*drop*1e6,fixed_current_drop_V=drop/1e4*link,
          at300_R17_W=300**2/r,at300_total_W=300**2/link)


def branch(parts,drop):
    b=sum(q[0] for q in parts)
    r=target(b)
    faults=[('intact',parts)]+[('short_'+str(i+1),parts[:i]+parts[i+1:]) for i in range(len(parts))]
    results={}
    for tag,alive in faults:
        link=sum(q[0] for q in alive)
        results[tag]=dict(total_ohm=par(r,link),backup_ohm=link,
             peak_mA_at_300_with_R17=300e3/par(r,link),
             peak_mA_at_300_R17_open=300e3/link,
             peak_mA_at_550_R17_open=550e3/link,
             at300=stress(alive,300),at550=stress(alive,550))
    smallest=b-max(q[0]for q in parts)
    return dict(backup_ohm=b,R17_to_center_ohm=r,backup_open_ohm=r,R17_short_ohm=0.,
             intact_hot_low_ohm=target(b*.95,9900),intact_hot_no_increase_ohm=target(.95*b),
             cold_ohm={str(t):selection(b,smallest,t)for t in (0,60,75,80)},
             scenarios=[case(main,b,drop)for main in (9900.,1e4,r,10100.)],
             worst_low_ohm=par(9900.,.95*b),faults=results)


def impulse(r,b,dv):
    # 60 µF C12, B_PRE clamped. Initial signed current changes direction with the voltage.
    link=r if b is None else par(r,b)
    tau=link*C
    e=C*dv**2/2
    return dict(R17_ohm=r,backup_ohm=b,step_V=dv,current_mA=dv/link*1e3,
              initial_main_W=dv**2/r,initial_total_W=dv**2/link,tau_s=tau,
              main_J=e*link/r,backup_J=0 if b is None else e*link/b,
              main_first_10ms_J=e*link/r*(1-exp(-.020/tau)),
              total_J=e,source_energy_if_charging_J=2*e)


def quartet():
    # Two separate 2 × 10 kΩ branches. Peak body with a mate shorted bears the entire drop.
    rows={}
    for tag,strings in [('intact',(2,2)),('one_open',(2,)),('one_short',(1,2))]:
        link=1/sum(1/(n*1e4)for n in strings)
        rows[tag]=dict(link_ohm=link,drop_at_3mA_V=link*.003,initial_mA_at300=3e5/link,
            per_body_W_at300=[(300/n)**2/1e4 for n in strings],
            per_body_W_at550=[(550/n)**2/1e4 for n in strings],
            full_step_J_at300=[C*300**2/2*link/1e4/n**2 for n in strings])
    return rows


def service(drop):
    # Example acceptance windows. No procurement yield or thermal guarantee implied.
    out=[]
    for name,r0,lo,hi in [('nominal',target(3e6),target(3e6),target(3e6)),
                         ('cold60',target(3e6),target(3e6)*.994,target(3e6)*1.006),
                         ('cold75',target(3e6),target(3e6)*.9925,target(3e6)*1.0075),
                         ('measured',10076.,10053.,10100.)]:
        intact_low=par(lo,2.85e6)
        one_short=par(lo,1.9e6)
        out.append(dict(tag=name,center_ohm=r0,main_ohm=[lo,hi],intact_ohm=[intact_low,par(hi,3.15e6)],
                    one_short_low_ohm=one_short,one_open_high_ohm=hi,
                    change_intact_uA=drop*(1/intact_low-1e-4)*1e6,
                    change_short_uA=drop*(1/one_short-1e-4)*1e6))
    return out


def isolated_step():
    # Initial reservoir bound for stiff B_PRE at zero. A surviving series string carries C12 alone.
    rows=[]
    for v,c in [(300.,C),(550.,C),(550.,55e-6)]:
        for n in (2,3):
            r=n*1e6
            rows.append(dict(step_V=v,C12_F=c,survivors=n,tau_s=c*r,initial_mA=v/r*1e3,
                      initial_per_part_W=(v/n)**2/1e6,per_part_J=c*v*v/(2*n)))
    return rows


def compare(drop):
    cases={name:branch(parts,drop) for name,parts in OPTIONS.items()}
    return dict(drop_V=drop,options=cases,quartet=quartet(),service=service(drop),R17_open=isolated_step(),
           PAC_at_25C_working_V=[sqrt(5*r)for r in (9900,10000,10100)],
           impulse=[impulse(r,b,v)for v in DV for r,b in [(9900.,None),(9900.,3e6),(target(3e6),3e6)]])
