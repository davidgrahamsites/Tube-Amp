"""T05 resistance, load and thermal sensitivity. No device operations or I/O."""
from math import sqrt, fsum, isclose

REFS=("R10","R13","R15","R16")
SETS={"B":[100000,22000,43200],"economy":[22000,5100,33000],
      "middle":[10000,5100,33000],"equal":[5100,5100,33000]}
PARTS={
    5100:("PTFR0603B5K10N9","C394543"),10000:("PTFR0603B10K0N9","C394535"),
    22000:("RT0603BRD0722KL","C469656"),33000:("RT0603BRD0733KL","C705768"),
    43200:("PTFR0603B43K2N9","C2692823"),100000:("RT0603BRD07100KL","C122538")
}
HI=15.75
LIMIT_KEY="thin-bound-low-424-C20-stress-"


def close(x,y):
    assert isclose(x,y,rel_tol=1e-11,abs_tol=1e-12),(x,y)


def allowable(air_C,watts=.1):
    if not -55<=air_C<=155 or not 0<watts<=.1:
        raise ValueError("Outside the selected ratings")
    return watts*min(1.,(155-air_C)/85.)


def limits(r,air_C,maximum_V):
    resistance=r*.99
    p=allowable(air_C)
    return dict(allowance_mW=1000*p,working_V=min(maximum_V,sqrt(p*resistance)),
                used_pct=100*HI**2/(resistance*p) if p else None)


def derating():
    worst=HI**2/(.99*5100)
    return dict(
        rail_full={r:dict(power_mW=1000*HI**2/(r*.99),at_90_C=limits(r,90,75 if m[0].startswith("RT") else 100))
                   for r,m in PARTS.items()},
        limiting_5100={i:limits(5100,i,100) for i in (50,70,80,85,90,125)},
        current_mA=1000*HI/(.99*5100),pulse_50us_uJ=worst*50,
        ambient_at_rating_C=155-85*worst/.1,ambient_at_half_C=155-85*worst/.05,
        low_60mW_at90_mW=1000*allowable(90,.06),
        tolerance_plus_130K_pct={ppm:100*(1.001*(1+130*ppm*1e-6)-1) for ppm in (10,25)})


def validate_load(row):
    code=row["controls"]
    a,b,c=SETS[code]
    assert row["control_nominal_ohm"]==[a,b,c]
    d=row["contact_and_pin_model"]
    r,wire,sink=(.99,33.,50e-6) if row["stress"] else (1.,0.,0.)
    close(d["sink"],sink)
    ohm={str(k):r*v for k,v in enumerate((100000,100000,a,100000,33000,b,100000,c,33000),8)}
    i=d["branches"]
    w=d["loss"]
    for key,r in ohm.items():
        close(i[key]**2*r,w["R"+key])
        close(w["R"+key],row["parts_W"]["R"+key])
    close(15-wire*d["j4"],ohm["10"]*i["10"])
    close(15-wire*d["j5"],ohm["13"]*i["13"])
    close(ohm["16"]*i["16"],d["V"]["MODSEL"])
    close(ohm["15"]*i["15"],d["V"]["MUTE"])
    close(i["15"],i["14"])
    close(i["8"]-i["16"],sink)
    close(i["11"]-i["12"],sink)
    close(15*d["current_A"],fsum(w.values())+d["pin_W"]+d["outside_W"])
    close(row["residual_W"],0.)
    assert min(row["parts_W"].values())>=0.


def compare(code,dc,rows,trays):
    assert dc["R10_R13_R15_ohm"]==SETS[code]
    k=LIMIT_KEY+code
    base=rows[k.replace("stress","base")]
    hot=rows[k]["parts_W"]
    high=dc["high"]["R_mW"]
    for f,r in zip(REFS[:2],SETS[code][:2]):
        close(high[f],1000*HI**2/(.99*r))
    for f in REFS:
        close(dc["nominal"]["R_mW"][f],base["parts_W"][f]*1000.)
    for v in (dc["nominal"],dc["high"]):
        close(fsum(v["R_mW"].values())+v["input_pins_mW"],v["total_mW"])
    # Change only R10 and R13 heat. Leave all other sources and geometry fixed.
    ratio=max([1.]+[high[f]/(hot[f]*1000.) for f in REFS[:2]])
    out={}
    for f,r in zip(REFS,SETS[code]+[33000]):
        peaks={step:tray[k]["terminals"][f]["peak_C"] for step,tray in trays.items()}
        same=[key for key in trays[1] if rows[key]["controls"]==code]
        maxkey=max(same,key=lambda key:trays[1][key]["terminals"][f]["peak_C"])
        for step in (.5,.25):
            close(peaks[step],max(trays[step][key]["terminals"][f]["peak_C"]
                  for key in trays[step] if rows[key]["controls"]==code))
        out[f]=dict(ohm=r,code=PARTS[r][1],base15_mW=1000*base["parts_W"][f],
                    stress15_mW=hot[f]*1000,ideal_high_mW=high[f],peak15_C=peaks,
                    coarse_max=maxkey,coarse_excess_K=trays[1][maxkey]["terminals"][f]["peak_C"]-peaks[1],
                    pull_only_bound_C=50+ratio*(peaks[.125]-50))
    return dict(key=k,controls_high_mW=dc["high"]["total_mW"],control_nominal_mW=dc["nominal"]["total_mW"],
                fixed_sources_factor=ratio,resistors=out)


def assess(rows,trays,cases):
    for row in rows.values():
        validate_load(row)
    for tray in trays.values():
        for k,z in tray.items():
            close(rows[k]["total_board_W"],z["total_W"])
            assert abs(z["total_W"]-sum(z["faces_W"].values()))<1e-7 and z["max_residual_W"]<1e-8
            assert z["minimum_C"]>=50 and z["peak_C"]>=max(x["peak_C"] for x in z["terminals"].values())
    def delta(step):
        return max((abs(z["terminals"][f]["peak_C"]-trays[2*step][k]["terminals"][f]["peak_C"]),k,f)
                   for k,z in trays[step].items() for f in REFS)
    other={ref:max(1000*z["parts_W"][ref] for z in rows.values()) for ref in ("R3","R4","R6")}
    return dict(derating=derating(),thin_max_mW=other,points={step:len(v) for step,v in trays.items()},
                max_grid_delta_K={step:delta(step) for step in (.25,.125)},
                cases={code:compare(code,cases[code]["dc"],rows,trays) for code in SETS})
