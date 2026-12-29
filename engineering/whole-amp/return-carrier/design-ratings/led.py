"""Compare single resistor opens in the LT3092 path. Branch ratings in SI units."""
from itertools import combinations_with_replacement
from math import isclose
from physical import KROOT, read

START = 12.510940878262826  # G after the 150 mV step
VMAX = 15.75
BASE = [10000]*18+[22000,33000]
OUT = [1000]*22
SET = 22000+5100

def case(rs,outs,limiters):
    ro=1/sum(1/r for r in outs)
    rl=1/sum(1/r for r in limiters)
    low=9.7e-6*rs*.98-.00638
    high=10.3e-6*rs*1.02+.00638
    imin=9.8e-6+low/(1.02*ro)-70e-6-1.5/99000
    imax=10.2e-6+high/(.98*ro)
    need=8+high+(11+1.01*rl)*imax
    have=START-(3.0005+imax)*100/792
    return dict(Rset_ohm=rs,Rout_ohm=ro,Rlim_ohm=rl,Vmin=low,Vmax=high,
                LED_min_mA=imin*1000,path_max_mA=imax*1000,VP_required_V=need,VP_100us_V=have,
                left_mV=(have-need)*1000,limit_us=(START-need)*792/(3.0005+imax),
                source_short_mA=15750/(.99*rl))

def search():
    """Practical candidates use K single-value banks and up to two K limiter trims."""
    bank=(1000,1100,5100,5490,6800,10000,22000,33000)
    sets=sorted({sum(a) for n in [1,2] for a in combinations_with_replacement(bank,n)
                 if case(sum(a),[1],[1])['Vmin']>=.2})
    solutions=[]
    runs=0
    for v in (1000,1100):
        for n in range(5,32):
            for rs in sets:
                low=case(rs,[v]*(n-1),BASE)['LED_min_mA']
                if low<5:continue
                if case(rs,[v]*n,[530])['left_mV']<0: continue
                for rl in (5100,5490,6800,10000,22000):
                    for count in range(5,42):
                        for m in (0,1,2):
                            for trim in combinations_with_replacement((22000,33000,43200),m):
                                lim=[rl]*count+list(trim)
                                runs+=1
                                if case(rs,[v]*n,lim)['source_short_mA']>=30:continue
                                a=case(rs,[v]*n,lim[1:])
                                if a['left_mV']<0:continue
                                solutions.append(dict(parts=n+count+m+1+(rs not in bank),
                                    SET_ohm=rs,out=[n,v],limiter=[count,rl],trim=list(trim),
                                    LED_open_mA=low,limiter_open_mV=a['left_mV']))
    def score(a):return a['parts'],-a['LED_open_mA'],-a['limiter_open_mV']
    choices=sorted(solutions,key=score)
    conservative=[q for q in choices if q['LED_open_mA']>=5.05 and q['limiter_open_mV']>=40]
    return dict(after_pruning=runs,passing=len(choices),minimum=choices[0],preferred=conservative[0])

def analyze(position,reference):
    prior=read(KROOT/'revision-g/transitions/evidence/summary.json')['LED']['proposed']
    g=case(38100,[267]*4,[2200]*4)
    for a,b in [('LED_min_mA','Imin_mA'),('path_max_mA','Imax_mA'),('VP_100us_V','VP_100us_V'),('left_mV','margin_mV')]:
        assert isclose(g[a],prior[b],abs_tol=1e-9)
    healthy=case(SET,OUT,BASE)
    opens={}
    for name,path in position.items():
        if path['group']=='SET':continue
        low=OUT.copy()
        lim=BASE.copy()
        (lim if path['group']=='limiter' else low).remove(path['ohm'])
        c=case(SET,low,lim)
        assert c['LED_min_mA']>=5 and c['left_mV']>=0
        opens[name]=c
    assert len(opens)==42
    bypass=healthy['source_short_mA']
    assert bypass<30
    out_max=healthy['Rout_ohm']*1.02
    limit_min=healthy['Rlim_ohm']*.99
    iout=VMAX/(limit_min+.98*healthy['Rout_ohm'])
    out_w=(iout*out_max)**2/(.98*min(OUT))
    lim_w=VMAX**2/(.99*min(BASE))
    p90=.1*(155-90)/85
    assert max(out_w,lim_w)<p90
    # Standalone failure. No credit for an intact LT3092 in a direct path bypass.
    diff=healthy['path_max_mA']-g['path_max_mA']
    change=reference['play_sensitivity_mA']+diff
    short=reference['V3_short_sensitivity_mA']+diff
    fail=reference['play_sensitivity_mA']+bypass-g['path_max_mA']
    assert max(change,short)<reference['budget_mA']<fail
    candidates=search()
    assert candidates['preferred']['parts']==len(position)
    return dict(reference_g=g,healthy=healthy,search=candidates,single_opens=opens,
        one_OUT_min_mA=min(c['LED_min_mA'] for c in opens.values()),
        one_limiter_min_mV=min(c['left_mV'] for c in opens.values()),
        delta_mA=diff,J2_play_mA=change,J2_V3short_mA=short,shorted_upper_J2_mA=fail,
        current_fault_J2_margin_mA=reference['budget_mA']-fail,
        limiter_max_fault_mW=1000*lim_w,out_bound_mW=1000*out_w,RT_90C_mW=1000*p90,
        IN_OUT_short_bound_mA=iout*1000,LED_normal_mW=1.5*healthy['path_max_mA'],
        LED_bypass_mW_at_1V5=1.5*bypass,dark_pair_mV=10*healthy['path_max_mA'],
        U10_upper_mW=VMAX*healthy['path_max_mA'],U10_required_C_per_W=35000/(VMAX*healthy['path_max_mA']),
        native_edit=False,hardware_verified=False,release=False)
