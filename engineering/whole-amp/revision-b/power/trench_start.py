"""Replay warm-converter loading after doubler precharge. Model both stuck bypass states."""
from hashlib import sha256
from itertools import product
import json
from math import sqrt
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import heater_feed as h
import trench_heater as diode

SOURCE=h.REV/"evidence/trench-heater.json"
LINES=((120,.9),(120,1.1),(220,.9),(220,1.1))
PARAMS={"stress":(20,.8,1.2,.003,"125C"), "drop":(80,1.2,.8,.045,"cold")}
VOLTAGE=9.


def deck(n,line,angle,kind,pre,delay,fault,ac,dc,over,margin):
    with patch.object(h,"add_heater_feed",diode.substitute(PARAMS[kind][-1])):
        d,node,load,cap_limit=h.fixture(n,line,over,PARAMS[kind],47000,(ac-3,dc),margin)
    old=next(s for s in d.splitlines() if s.startswith("Vline "))
    d=d.replace(old,f"Vline line 0 DC 0 SIN(0 {n*line*sqrt(2)} {60 if n==120 else 50} 0 0 {angle})")
    assert d.count("Rfil fwire fac ")==1 and d.count("(time-.1)/.1")==1
    on=int(fault=="weld")
    switch=delay if fault=="normal" else 5
    network=f"""Rprecharge pre_switch fac {pre}
Sbypass pre_switch fac gate 0 preswitch
.model preswitch SW(Ron=.003 Roff=1e9 Vt=.5 Vh=.1)
Vgate gate 0 PULSE({on} 1 {switch} .00001 .00001 1 3)
Rfil fwire pre_switch """
    d=d.replace("Rfil fwire fac ",network).replace("(time-.1)/.1",f"(time-{delay+.025})/.1")
    assert node=="port" and "Rdc raw5 port" in d
    return d,load,cap_limit


def mean(t,y):
    return np.trapezoid(y,t)/(t[-1]-t[0])


def trial(n,line,angle,kind,pre,delay,fault,ac,dc,over,margin,dt=1e-5):
    d,load,cap_limit=deck(n,line,angle,kind,pre,delay,fault,ac,dc,over,margin)
    end=delay+.55
    sp=h.sp
    sp.load(d)
    sp.cmd("save i(vsense5) v(raw5) v(port) v(centre) v(fac) v(pre_switch) v(cup) v(clo)")
    sp.cmd(f"tran {dt} {end} 0 {dt} uic")
    def get(k):
        return np.asarray(sp.vector(k))
    t,i,v=get("time"),get("i(vsense5)"),get("v(port)")
    assert t[-1]>end-1.e-8,sp.logs[-8:]
    vp=get("v(pre_switch)")-get("v(fac)")
    p=vp**2/pre
    first=t<=delay+.025
    closing=(t>=delay)&(t<=delay+.025)
    final=t>=end-.1
    running=t>=delay+.025
    cap=max(max(get("v(cup)")-get("v(centre)")),max(get("v(clo)")))
    res=dict(inputs=[n,line,angle,kind,pre,delay,fault,ac,dc,over,margin],step_s=dt,
        nominal_V=n,line_V=n*line,phase_deg=angle,profile=kind,pre_ohm=pre,delay_s=delay,
        state=fault,bypass_included_mohm=ac,wire_mohm=dc,load_W=load,
        deck=sha256(d.encode()).hexdigest(),peak_A=max(abs(i)),closing_A=max(abs(i[closing])),
        pre_peak_W=max(p),pre_J=np.trapezoid(p[first],t[first]),
        pre_running_W=mean(t[final],p[final]),i2t_100ms=np.trapezoid(i[t<=.1]**2,t[t<=.1]),
        input_high_V=max(v),winding_A=sqrt(mean(t[final],i[final]**2)),cap_peak_V=cap,
        diode_reverse_V=max(max(get("v(raw5)")-get("v(fac)")),max(get("v(fac)"))),
        command_V=min(v[(t>=delay-.020)&(t<delay)]),
        ramp_low_V=min(v[running]),steady_V=min(v[final]),samples=len(t))
    res["reject"]=bool(res["steady_V"]<VOLTAGE or res["ramp_low_V"]<VOLTAGE or
                       res["input_high_V"]>36 or res["winding_A"]>4 or cap>16)
    sp.cmd("destroy all")
    return res


def run(folder):
    record=json.loads(SOURCE.read_text())
    assert record["part"]=="STPST10H100SF"
    assert len(record["cases"])==672 and all(r["within"] for r in record["cases"])
    normal=[]
    for (n,line),kind,pre,delay in product(LINES,PARAMS,(.646,.714),(.45,.70)):
        ac,dc,over=(10,25,False) if kind=="stress" else (20,75,True)
        for angle in range(0,180,30):
            normal.append(trial(n,line,angle,kind,pre,delay,"normal",ac,dc,over,1.05))
        print("start",len(normal),n,line,kind,pre,delay,max(r["closing_A"] for r in normal[-6:]),flush=True)
        (folder/"trench-step.json").write_text(json.dumps(normal))
    faults=[trial(n,line,angle,kind,.68,.5,state,ac,dc,over,1.05)
            for (n,line),angle,state,(kind,ac,dc,over) in product(LINES,(0,90,180,270),("open","weld"),
                 (("stress",10,25,False),("drop",20,75,True)))]
    refined=[]
    seen=set()
    for rows in (normal,faults):
        for field,fn in (("peak_A",max),("closing_A",max),("pre_J",max),("pre_peak_W",max),
                         ("pre_running_W",max),("winding_A",max),("ramp_low_V",min),("diode_reverse_V",max)):
            row=fn(rows,key=lambda z:z[field])
            if row["deck"] in seen:
                continue
            seen.add(row["deck"])
            refined.append(dict(base=row,check=trial(*row["inputs"],dt=2.e-6)))
    report=dict(hardware_verified=False,part=record["part"], warm_sha256=sha256(SOURCE.read_bytes()).hexdigest(),
        method="Use maximum diode drops plus the cold offset. Include 3 milliohm bypass in the AC budget. Force 105 percent of warm design input 25 ms after the command. Ignore converter lockout, transformer saturation and actual cold tube loading. Below 9 V reject the case. Do not rate a diode from these points.",
        profiles=PARAMS,normal=normal,faults=faults,refined=refined)
    assert len(normal)==192 and len(faults)==64
    (h.REV/"evidence/trench-start.json").write_text(json.dumps(report,indent=1,allow_nan=False)+"\n")
    print(len(normal),len(faults),len(refined),sum(r["reject"] for r in normal))


if __name__=="__main__":
    run(Path(sys.argv[1]))
