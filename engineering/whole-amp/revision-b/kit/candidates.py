"""Screen the regulator compensation and the shunt heat path against the stated assumptions."""
import itertools
from inventory import read


def limits():
    inputs = {r["ref"]:r for r in read("power-packages")["parts"]}
    assert inputs["R244"]["value"]=="976" and inputs["C240"]["value"]=="12n"
    assert inputs["U4"]["pins"]["1"]==inputs["R244"]["pins"]["1"]=="U4_ILIM"
    assert inputs["R244"]["pins"]["2"]==inputs["C240"]["pins"]["1"]=="U4_COMP"
    assert inputs["C240"]["pins"]["2"]==inputs["U6"]["pins"]["1"]=="GND"
    assert inputs["U4"]["pins"]["7"]==""
    assert inputs["C221"]["pins"]=={"1":"BRK_OUT","2":"GND"}
    assert inputs["R234"]["pins"]=={"1":"U5_FILTERED_IN","2":"DUMP_D"}
    cases = []
    for scale_c,scale_r in itertools.product((.90,1.10),(.99,1.01)):
        c,r=12.e-9*scale_c,976*scale_r
        low=.01*c**(-.60)
        cases.append(dict(C_nF=c*1.e9, R_ohm=r, min_ohm=low,
                          meets=c>=10.e-9 and low<=r<=1000, time_us=c*r*1.e6))
    assert all(r["meets"] for r in cases)
    data=read("dump")
    q=[z["limited"] for g in data["groups"] for z in g["cases"]]
    assert len(q)==1024
    voltage=max(max(v["peak_V"],v["far_peak_V"]) for v in q)
    energy=max(v["shunt_J"] for v in q)
    current=max(v["shunt_peak_A"] for v in q)
    short=max(data["stuck"], key=lambda k:k["R234_W"])
    max_feed=max(r["each_feed_W"] for r in data["stuck"])
    sustained=max(r["R234_W"] for r in data["stuck"] if r["feed_count"]==2)
    return dict(verified_on_hardware=False, U4_RC=cases, cable_drop_or_parallel=False,
                shunt_fault_cases=len(q), max_V=voltage, max_A=current, max_mJ=1000*energy,
                reject_6V=sum(max(v["peak_V"],v["far_peak_V"])>=6. for v in q),
                rms_limit_established=False, fed_after_stuck_W=sustained,
                feed_short_shunt_max_W=short["R234_W"], feed_short_survivor_max_W=max_feed,
                trial_power_at_100C_W=min(35-.23*75,35*75/150),
                maximum_case_to_ambient_K_W=45/short["R234_W"],
                case_100C_power_55C_air_trial_only=True,
                independent_trip_needed=True, approved=0)
