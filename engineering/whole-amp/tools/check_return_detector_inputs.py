"""Check the differential divider against ngspice and measure its load on each supply."""
from hashlib import sha256
from itertools import product
import json
import numpy as np

from check_return_bridge_detector import RESISTORS, OVERDRIVE, TRIP_ERROR, SIM, DELAYS, corner_matrices, response
from check_return_bridge_waveform import sp


def limiting_corner():
    e, old, new, gain, bias = corner_matrices(1.)
    legs = np.array([7.5,7.5])
    nodes = gain*legs
    for t in range(1,229):
        level = min(t/100,1.)
        following = np.array([7.5*(1+level),7.5*(1-level)])
        nodes = (e*nodes[:,None,:]).sum(axis=2) + old@legs + new@following
        legs=following
    i = int(np.argmin(nodes[:,0]-nodes[:,1]-5.25*bias))
    ri, cp, cn, cd = list(product(range(64),(2.,10.),(2.,10.),(4.,6.)))[i]
    errors = np.array(list(product((-.01,.01),repeat=6))[ri]).reshape(2,3)
    return RESISTORS*(1+errors), (cp,cn,cd)


def deck(resistors, caps, supply, drive):
    lines = ["Renegade passive differential sensing",f"Vbias ref 0 {supply}",*drive]
    cp,cn,cd=caps
    for prefix, first, second in (("a","p","n"),("b","n","p")):
        for label,source,ref,res,c in (("plus",first,"0",resistors[0],cp),("minus",second,"ref",resistors[1],cn)):
            node=prefix+label
            lines.extend([f"Rb{node} {source} {node} {res[0]}",f"Rref{node} {ref} {node} {res[1]}",
                          f"Rg{node} {node} 0 {res[2]}",f"Cg{node} {node} 0 {c}p"])
        lines.append(f"Cd{prefix} {prefix}plus {prefix}minus {cd}p")
    lines.extend([".option reltol=1e-7 abstol=1e-12 vntol=1e-9",".end"])
    return "\n".join(lines)+"\n"


def solve(net,stop_us):
    sp.load(net)
    names=("v(p)","v(n)","v(aplus)","v(aminus)","v(bplus)","v(bminus)","i(vp)","i(vn)","i(vbias)")
    sp.cmd("save "+" ".join(names))
    sp.cmd(f"tran 1n {stop_us}u 0 1n")
    data={n:np.array(sp.vector(n)).copy() for n in ("time",*names)}
    assert data["time"][-1] >= stop_us*1e-6-1e-12
    sp.cmd("destroy all")
    sp.cmd("remcirc")
    return data


def launch_states():
    matrices=corner_matrices(1.)
    t=np.arange(651.)
    ramp=np.clip(t/100.,0,1)
    samples=[]
    for name,p0,n0 in (("low neutral",0.,0.),("averaged quiet",7.5,7.5),
                       ("high neutral",15.,15.),("opposite differential",0.,15.)):
        _, late=response(matrices,p0+(15-p0)*ramp,n0*(1-ramp))
        above=np.flatnonzero(late >= TRIP_ERROR+OVERDRIVE)
        assert np.all(late[above[0]:] >= TRIP_ERROR+OVERDRIVE)
        clock_ns=float(t[above[0]])
        command=clock_ns+90.9/50*1000*1.01*1.062+sum(DELAYS.values())
        samples.append(dict(initial_state=name,positive_initial_V=p0,negative_initial_V=n0,
                            crossing_ns=clock_ns, projected_command_ns=command))
    return samples


def carrier_launches(max_mod):
    # Track both comparator inputs for three full carrier cycles before injecting
    # the positive fault. The negative fault is the mirrored circuit.
    E, old, new, gain, bias = corner_matrices(2.)
    samples=[]
    for clock, mod in product((376,400,424),(-max_mod,0.,max_mod)):
        period=1e6/clock
        phase_ns=np.round((3+np.arange(32)/32)*period/2).astype(int)
        t=2*np.arange(phase_ns[-1]+1)
        def pwm(duty):
            return 15*np.clip((period*duty/2-np.abs(t%period-period/2))/4+.5,0,1)
        levels=np.column_stack([pwm((1+mod)/2),pwm((1-mod)/2)])
        x=gain*levels[0]
        states=[]
        for i,u in enumerate(levels):
            if i:
                x=(E*x[:,None,:]).sum(axis=2) + old@levels[i-1]+new@u
            if len(states)<32 and i==phase_ns[len(states)]:
                states.append(x.copy())
        x=np.stack(states)
        origin=levels[phase_ns]
        u=origin
        target=np.array([15.,0.])
        last_below=np.full(32,-2.)
        for offset_ns in range(0,602,2):
            if offset_ns:
                nxt=origin+(target-origin)*min(offset_ns/100,1.)
                x=np.einsum('cij,pcj->pci',E,x)+np.einsum('cij,pj->pci',old,u)+np.einsum('cij,pj->pci',new,nxt)
                u=nxt
            d=(x[:,:,0]-x[:,:,1]-5.25*bias).min(axis=1)
            last_below[d<TRIP_ERROR+OVERDRIVE]=offset_ns
        crossings=last_below+2.
        assert max(crossings)<600
        worst=int(np.argmax(crossings))
        samples.append(dict(kHz=clock,modulation=mod,phase_count=len(states),crossings_ns=crossings.tolist(),
                            worst_phase_fraction=worst/32,worst_crossing_ns=float(crossings[worst])))
    return samples


def main():
    resistors, caps = limiting_corner()
    refs=[]
    for sign in (1,-1):
        wave=[f"V{k} {k} 0 PWL(0 7.5 1u 7.5 1.1u {7.5*(1+s*sign)} 2u {7.5*(1+s*sign)})" for k,s in (("p",1),("n",-1))]
        net=deck(resistors,caps,5.25,wave)
        data=solve(net,2.)
        tag="a" if sign>0 else "b"
        differential=data[f"v({tag}plus)"]-data[f"v({tag}minus)"]
        threshold=OVERDRIVE+TRIP_ERROR
        idx=np.flatnonzero(differential>=threshold)[0]
        bracket=(data["time"][idx-1:idx+1]-1e-6)*1e9
        crossing=np.interp(threshold,differential[idx-1:idx+1],bracket)
        assert 227.0 < crossing <= 228.0
        refs.append(dict(polarity=sign,reached_overdrive_ns=float(crossing),sample_bracket_ns=bracket.tolist(),sha256=sha256(net.encode()).hexdigest()))
    loading=[]
    period=2.5e-6
    max_mod=json.loads((SIM/"return-pulse-qualifier.json").read_text())["healthy_modulation_fraction"]
    for mod in (-max_mod,0.,max_mod):
        edge=4e-9
        wave=[]
        for leg,frac in (("p",(1+mod)/2),("n",(1-mod)/2)):
            start=period*(1-frac)/2-edge/2
            wave.append(f"V{leg} {leg} 0 PULSE(0 15 {start} {edge} {edge} {period*frac-edge} {period})")
        net=deck(np.stack([RESISTORS]*2),(10.,10.,6.),5.,wave)
        data=solve(net,20.)
        # Integrate an integer number of cycles and insert the exact starting boundary.
        t=data["time"]
        mask=t>4*period
        tt=np.r_[4*period,t[mask]]
        def mean(x):return float(np.trapezoid(np.r_[np.interp(4*period,t,x),x[mask]],tt)/(tt[-1]-tt[0]))
        power=-sum(data[f"v({k})"]*data[f"i(v{k})"] for k in ("p","n"))
        currents=[-data[f"i(v{k})"] for k in ("p","n")]
        # Upper sizing trial: charge all positive current to the source while the leg is high,
        # including a full-rail debit during the brief output transitions.
        sourced=sum(np.maximum(0,i)*(data[f"v({k})"]>1e-6) for k,i in zip(("p","n"),currents))
        loading.append(dict(modulation=mod,net_bridge_power_W=mean(power),extra_bridge_rail_A=mean(sourced),
                            reference_5V_A=mean(-data["i(vbias)"]),sha256=sha256(net.encode()).hexdigest()))
    histories=carrier_launches(max_mod)
    worst=max(row["worst_crossing_ns"] for row in histories)
    timing={}
    for setting in (100.,90.9,82.5):
        earliest=setting/50*1000*.99*.938
        late=setting/50*1000*1.01*1.062
        timing[str(setting)]=dict(earliest_timer_ns=earliest,latest_timer_ns=late,
                                  worst_phase_command_ns=worst+late+sum(DELAYS.values()))
    out=dict(checkpoint="CB-397",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                (SIM/"return-pulse-qualifier.json",SIM/"return-mode-current.json")},limiting_resistors_ohm=resistors.tolist(),
             limiting_capacitance_pF=caps,crossings=refs,dc_launch_states=launch_states(),carrier_launches=histories, timing_by_setting=timing,passive_loading=loading,
             scope="Independent ngspice RC controls at 1 ns. Divider load only, nominal resistors at 400 kHz and 5 V. Positive regulated audio and held logic current have separate paths.")
    (SIM/"return-detector-inputs.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(refs,loading)


if __name__=="__main__":
    main()
