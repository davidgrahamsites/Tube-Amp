"""Additional component choices. These do not change T05-G or the control receipts."""
from itertools import product
from math import isclose
from hashlib import sha256
import csv
import mainland
from inputs import RC

E96_OHM=(35700,36500,37400,38300,39200,40200,41200)
# Voltage and current assumptions match the failed LED case. Keep the limiter within 1%.
ORIGIN=12.510940878262826
TIME=100/792
E=.00638
LEAK=70e-6+1.5/99000
I0,I1=9.8e-6,10.2e-6
SET0,SET1=I0-1e-7,I1+1e-7
PATH=11+1.01*550


def window(rout,ts,to):
    """Solve for nominal SET resistance allowing independent fitted spreads."""
    low=(E+(.005+LEAK-I0)*rout*(1+to))/(SET0*(1-ts))
    available=ORIGIN-TIME*3.0005-8-(TIME+PATH)*I1
    high=(available/(1+(TIME+PATH)/(rout*(1-to)))-E)/(SET1*(1+ts))
    return low,high


def grade(rs,ro,ts,to,n=4):
    low,high=window(ro,ts,to)
    v0=SET0*rs*(1-ts)-E
    v1=SET1*rs*(1+ts)+E
    i0=I0+v0/(ro*(1+to))-LEAK
    i1=I1+v1/(ro*(1-to))
    need=8+v1+PATH*i1
    delta=ORIGIN-TIME*(3.0005+i1)-need
    # U10 IN-to-OUT fault. The adverse resistor can differ from the other parallel paths.
    diss=max((15.75/(1+544.5*sum(1/r for r in parts)))**2/parts[0]
             for parts in product((n*ro*(1-to),n*ro*(1+to)),repeat=n))
    return dict(Rset_ohm=rs,Rout_ohm=ro,count=n,SET_spread=ts,OUT_spread=to,
                low_allow_ohm=low,high_allow_ohm=high,IF_min_mA=i0*1e3,load_max_mA=i1*1e3,
                VP_need_V=need,margin_mV=delta*1e3,pass_current=i0>=.005,pass_voltage=delta>=0,
                each_mW=v1**2*1e3/(n*ro*(1-to)),fault_each_mW=diss*1e3)


def common_limit(rs,ro):
    low,high=0.,.15
    for _ in range(55):
        eps=(low+high)/2
        a,b=window(ro,eps,eps)
        if a<=rs<=b:
            low=eps
        else:
            high=eps
    return low*100


def charging(x):
    results=[]
    for branches in (3,2,1):
        high=503.99*2/branches
        load=x["control"]["VA"]["total_mA"]*.001
        end=14.5-1.25-load*high
        peak=15.75/(2*494.01)
        # High target, low mate, high neighbors give the worst fixed-load branch division.
        hot=load/(1+(branches-1)*(503.99+494.01)/(2*503.99))
        results.append(dict(branches=branches,resistance_ohm=high,VA_final_V=end,
                  J2_required_V=1.25+high*load+x["safety"]["VA"]["rise_V"][1],
                  VA_can_start=end>=x["safety"]["VA"]["rise_V"][1],
                  peak_mA=1e3*branches*peak,continuous_each_mW=1e3*hot**2*503.99))
    power=15.75**2/(4*494.01)
    derate=[dict(air_C=temp,allowed_mW=min(250.,250.*(155-temp)/70),
             below_rating=power<=min(.25,.25*(155-temp)/70)) for temp in (85,90,105,115,120,125)]
    short_W=15.75**2/494.01
    return dict(healthy_peak_mW=power*1e3,shorted_mate_peak_mW=short_W*1e3,
        shorted_mate_bank_mA=2*15750/494.01,continuous_comparison_limit_C=155-70*power/.25,
        no_load_charge_mJ=.5*.60048*15.75**2,first_charge_each_mJ=.5*.60048*15.75**2/6,
        ambient=derate,failure=results)


def selections(x):
    assert isclose(x["reserve"]["start_V"],ORIGIN)
    market=mainland.receipts()
    prior={r["model"]:r for r in csv.DictReader((RC/"parts-two.csv").read_text().splitlines())}
    expected={"267":"C861265","5k1":"C394543","33k":"C705768","1k1":"C705736"}
    saved={r["tag"]:r for r in prior.values() if r["tag"] in expected}
    assert {k:r["China"] for k,r in saved.items()}==expected
    assert all(market[m]["total"]>=n for m,n in [
        ("RC0603FR-0738K3L",1),("0603WAF2670T5E",4),("PTFR0603B66R5N9",1)])
    assert market["RT0603FRE07267RL"]["total"]==0
    table=[grade(rs,ro,t,t,n) for rs,(ro,n),t in product(E96_OHM,((66.75,4),(66.5,1)),(.01,.02,.03))]
    temps=[]
    # The catalog tolerances and TCR have independent signs. Temperature rise includes self-heating.
    for label,rs,ro,n,base,rate in [
        ("retained",38100,66.75,4,.001,25),
        ("E96",38300,66.75,4,.01,100),
        ("single",38300,66.5,1,.001,10)]:
        for diff,aging in product((0,65,100),(0,.005,.01)):
            initial=.001 if label=="retained" else .01
            ppm=25 if label=="retained" else 100
            ts=(1+initial)*(1+ppm*1e-6*diff)*(1+aging)-1
            to=(1+base)*(1+rate*1e-6*diff)*(1+aging)-1
            item=grade(rs,ro,ts,to,n)
            temps.append(dict(name=label,delta_C=diff,other_fraction=aging,**item))
    single=grade(38300,66.5,.01,.01,1)
    return dict(one_part_limit_C=155-85*single["fault_each_mW"]/100,
                stock_sha256=sha256(mainland.DEST.read_bytes()).hexdigest(),
                prior={k:[r["model"],r["China"],r["listing"],int(r["total"])] for k,r in saved.items()},
                VA=charging(x),Rset_windows=[dict(Rout_ohm=ro,tolerance=t,
                      nominal_ohm=window(ro,t,t),E96=[a for a in E96_OHM if window(ro,t,t)[0]<=a<=window(ro,t,t)[1]])
                      for ro,t in product((66.75,66.5),(.01,.02,.03))],
                common_tolerance_pc=[dict(set_ohm=rs,out_ohm=ro,max_spread_pc=common_limit(rs,ro))
                              for rs,ro in ((38100,66.75),(38300,66.75),(38300,66.5))]),table,temps
