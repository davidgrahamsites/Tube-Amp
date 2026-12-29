"""CB-440. Add the proposed sense loads to the two-state passive shutdown trial."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
from check_residual_monitor import HIGH, LOW, REF, RTOL, SIM


def trial(initial,factor,bleeders,sensing):
    ctop,cbot,cscreen=factor*1e-6*np.array([220.,220.,50.])
    c=np.array([[ctop+cscreen,-ctop],[-ctop,ctop+cbot]])
    gt=0 if bleeders=="upper open" else 1/(220e3*1.05)
    gb=0 if bleeders=="lower open" else 1/(220e3*1.05)
    gs=1/(246e3*1.05)+1/(330e3*1.05)
    # As in CB-439, at this slow time scale the choke has negligible resistance.
    # Two main + two raw-screen paths terminate at the bank; two at its midpoint.
    # The separate regulated-output network is omitted in this passive reduction.
    sense_g=1/((HIGH+LOW)*(1-RTOL)) if sensing else 0.
    g=np.array([[gt+gs+4*sense_g,-gt],[-gt,gt+gb+2*sense_g]])
    settled=np.linalg.solve(g,REF*np.array([4*sense_g,2*sense_g]))
    eigen,basis=np.linalg.eig(-np.linalg.solve(c,g))
    amplitudes=np.linalg.solve(basis,[initial,initial/2]-settled)
    t=np.arange(0,1000.001,.01)
    bank,mid=(basis@(amplitudes[:,None]*np.exp(eigen[:,None]*t)))+settled[:,None]
    total_low=np.abs(bank)<=4.
    signed=total_low&(np.abs(mid)<=4.)&(np.abs(bank-mid)<=3.)
    i=int(np.flatnonzero(total_low)[0])
    # Six consecutive 10 ms samples span the 50 ms diagnostic dwell.
    ok=np.convolve(signed.astype(int),np.ones(6,dtype=int),"valid")
    k=int(np.flatnonzero(ok==6)[0]+5)
    return dict(initial_V=initial,cap_factor=factor,bleeders=bleeders,sense_load=sensing,
                total_first_low_s=float(t[i]),mid_at_total_low_V=float(mid[i]),upper_at_total_low_V=float(bank[i]-mid[i]),
                first_bank_and_sections_dwell_s=float(t[k]),bank_equilibrium_V=float(settled[0]),mid_equilibrium_V=float(settled[1]),
                trace=({name:arr[::200].tolist() for name,arr in (("time_s",t),("bank_V",bank),("mid_V",mid),("upper_V",bank-mid))}
                       if initial==480 and factor==1.2 and bleeders=="upper open" and sensing else None))


def main():
    prev=SIM/"independent-bias-residual.json"
    expected=json.loads(prev.read_bytes())["passive"]
    rows=[trial(v,c,b,on) for v,c,b,on in product((380,480),(.8,1.2),("both present","upper open","lower open"),(False,True))]
    controls=[r for r in rows if not r["sense_load"]]
    for row,old in zip(controls,expected,strict=True):
        assert (row["initial_V"],row["cap_factor"],row["bleeders"])==(old["start_bank_V"],old["capacitor_factor"],old["bleeders"])
        assert 0<=row["total_first_low_s"]-old["bank_4V_s"]<.011
    for r in rows:
        if r["trace"] is None:del r["trace"]
    (SIM/"residual-monitor-decay.json").write_text(json.dumps(dict(checkpoint="CB-440",hardware_verified=False,
        source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(__file__).with_name("check_residual_monitor.py"),prev)},
        scope="Passive slow-decay trial with upper/lower balance and raw screen bleeds only. The sense-enabled circuit includes two pickups at each main, midpoint and raw screen node with ideal 1.65 V returns. Limited screen is excluded from the reduced discharge dynamics. Linear capacitors can enter reverse voltage in the failed-bleeder cases. Timing is not physical restart or service authorization.",rows=rows),indent=1,allow_nan=False)+"\n")
    print([(r["bleeders"],r["total_first_low_s"],r["first_bank_and_sections_dwell_s"]) for r in rows if r["initial_V"]==480 and r["cap_factor"]==1.2 and r["sense_load"]])


if __name__=="__main__":
    main()
