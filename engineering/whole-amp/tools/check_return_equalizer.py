"""Compare a fixed two-section TLV9152 equalizer with the loaded effects-return reference."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_1608a_return_drive import HIGH_R, LOW_R, RATIO, hammond_bridge
from check_loaded_return_mix import change, netlist
from check_return_bridge_waveform import SIM, measure, port_circuit, sp
from check_return_ideal_correction import PARTIALS, peak
from check_return_output_feedback import loaded_winding_drive
from check_pedal_loop import MODEL as BUFFER_MODEL

# Each C value in pF is a single capacitor or a parallel pair. Resistors in ohms.
SECTIONS = (
    dict(rt=23200, rb=10000, r2=4020, r3=28000, c2=[82], cg=[430,33], cx=[390,27], cr=[390]),
    dict(rt=22600, rb=10000, r2=154, r3=18200, c2=[220], cg=[1500,130], cx=[820,75], cr=[180]),
)
GAIN = 10.
SOURCE = "https://www.ti.com/lit/zip/sbomb53"
MODEL_SHA = 'c0eb7594134f1f183886e3879ee95cd1b55374dbace39a49858658686fd1a64e'


def section(k, input_node, model_parts):
    tag = f"eq{k}"
    p, m, x, out = (f"{tag}_{n}" for n in ("p","m","x","out"))
    lines=[]
    for key, first, last in (("rt",input_node,p),("rb",p,"eqmid"),("r2",x,m),("r3",out,x)):
        lines.append(f"R{tag}_{key} {first} {last} {model_parts[key]}")
    for key, first, last in (("c2",out,m),("cg",m,"eqmid"),("cx",input_node,x),("cr",x,"eqmid")):
        for i, pf in enumerate(model_parts[key]):
            lines.append(f"C{tag}_{key}{i} {first} {last} {pf}p")
    lines.append(f"X{tag} {p} {m} eqv 0 {out} TLV9152")
    return "\n".join(lines)


def equalizer(model, sections=SECTIONS):
    # The supply sense source measures only the added filter and midpoint divider.
    blocks = [f'.include "{Path(model).resolve()}"',
              "Veqsense eqv pos15 0\nRequpper eqv eqmid 22k\nReqlower eqmid 0 22k\nCeqref eqmid 0 47u",
              "Ceqcouple low eqin 2.2u\nReqbias eqin eqmid 100k",
              section(1,"eqin",sections[0]), section(2,"eq1_out",sections[1]),
              "Ceqchip eq2_out signal 1.5u\nReqchip signal 0 60k"]
    blocks.append(".nodeset v(eqmid)=7.5 v(eqin)=7.5 v(eq1_p)=7.5 v(eq1_m)=7.5 v(eq1_x)=7.5 v(eq1_out)=7.5 v(eq2_p)=7.5 v(eq2_m)=7.5 v(eq2_x)=7.5 v(eq2_out)=7.5")
    return "\n".join(blocks)


def front_end(model, stimulus, *, reference=False, sections=SECTIONS):
    lines = ["Pedal return buffer and fixed analog filter", stimulus,
             "Vpos pos15 0 15\nVneg neg15 0 -15\nRstop tip input6 1k",
             "Xlow input6 invlow pos15 neg15 low OPAx134\nRlow1 invlow 0 10k\nRlow2 low invlow 38200",
             f'.include "{BUFFER_MODEL.resolve()}"']
    if reference:
        lines.append("Rtop low divider 43.2k\nRbottom divider 0 5.11k\nCinb divider signal 1.5u\nRinb signal 0 60k")
    else:
        lines.append(equalizer(model,sections))
    return "\n".join(lines+[".temp 85",".options method=gear reltol=1e-4",".end"])


def circuit(args, case):
    d=hammond_bridge(args.sic,args.diode,case["state"],case["leakage_low_uH"]/1e6,
                     case["copper_scale"],case["assumed_low_magnetizing_H"])
    d=change(d,"Rtop low divider 43200.0",equalizer(args.model))
    for line in ("Rbottom divider 0 5110.0","Cinb divider signal 1.5u","Rinb signal 0 60000.0"):
        d=change(d,line,"* Divider replaced by the two-section equalizer")
    return d


def native_and_port(args, state, window):
    native=netlist(args.sic,args.diode,6600,42.26,0,0,state,1000)
    native=change(native,"RBLEED port 0 1meg","RBLEED port 0 680k")
    ref=measure(native,["v(tip)","v(fx_return)"])
    p=port_circuit(args.sic,args.diode,state)
    assert sha256(p.encode()).hexdigest()==window["probe_deck_sha256"][state][0]
    reading=measure(p,["v(fx_return)","i(vprobe)"])
    return ({f:d["v(fx_return)"]/d["v(tip)"] for f,d in ref.items()},
            {f:(d["v(fx_return)"],-d["i(vprobe)"]) for f,d in reading.items()},
            sha256(native.encode()).hexdigest())


def compare(args, case, f, front, original, port, tones, replay, budget, extra):
    scale=case["copper_scale"]
    required, watt_at_unit, _, _=loaded_winding_drive(
        f, 1., *port, RATIO, HIGH_R*scale, LOW_R*scale,
        case["assumed_low_magnetizing_H"], case["leakage_low_uH"]/1e6)
    drive=GAIN*front
    receiver=drive/required
    conductance=2*watt_at_unit/abs(required)**2
    rel=receiver/original
    band=f<=20000
    db=20*np.log10(abs(rel))
    peak_hz=int(round(f[np.argmax(abs(receiver))]))
    row=dict(state=case["state"],leakage_low_uH=case["leakage_low_uH"],copper_scale=scale,
             magnetizing_basis=case["magnetizing_basis"],audio_dB_range=[min(db[band]),max(db[band])],
             audio_max_phase_difference_deg=max(abs(np.angle(rel[band],deg=True))),
             largest_sampled_gain_Hz=peak_hz,largest_sampled_gain_V_per_V=float(max(abs(receiver))))
    tones_out=[]
    for t in tones:
        hz=t["Hz"]
        i,=np.flatnonzero(f==hz)
        v=1.35*abs(receiver[i])
        signal=1.35*abs(drive[i])
        watts=signal**2*conductance[i]/2
        added=extra[str(hz)]["additional_positive_A"]
        lo,hi=t["receiver_Vpk"]
        tones_out.append(dict(Hz=hz,JR1_Vpk=v,range_Vpk=[lo,hi],in_range=bool(lo<=v<=hi),
                              drive_Vpk=signal,drive_W=watts,
                              additional_positive_A=added,remaining_W=budget-watts-15*added))
    ih=np.searchsorted(f,5000*np.arange(1,PARTIALS+1))
    assert np.array_equal(f[ih],5000*np.arange(1,PARTIALS+1))
    def coeff(w):
        v=np.asarray(w)
        return 2*np.fft.rfft(v-v.mean())[1:PARTIALS+1]/len(v)
    x=coeff(replay["source"]["tip_V"])
    y=receiver[ih]*x
    u=drive[ih]*x
    power=float(np.dot(conductance[ih],abs(u)**2)/2)
    comparisons=[]
    for r in replay["rows"]:
        if r["scale"]!=1 or r["steps"]!=384:
            continue
        target=coeff(r["wave_V"]["fx_return"])
        comparisons.append(dict(rail_V=r["rail_V"],paired_corner=r["corner"],
                                signed_wave_RMS_error_pct=100*np.linalg.norm(y-target)/np.linalg.norm(target)))
    row.update(tones=tones_out, clipped=dict(drive_Vpk=peak(u),drive_W=power,
               remaining_W=budget-power-15*extra["clip"]["additional_positive_A"],comparisons=comparisons))
    # This check covers specified sine amplitudes, the nominal ±0.5 dB screen
    # and supply/drive limits. Report waveform errors without inventing a pass limit.
    row["clean_and_drive_fit"]=bool(max(abs(db[band]))<=.5 and
        all(t["in_range"] and t["remaining_W"]>=0 and t["drive_Vpk"]<=15 for t in tones_out)
        and row["clipped"]["remaining_W"]>=0 and row["clipped"]["drive_Vpk"]<=15)
    if (case["magnetizing_basis"],scale) in (("from_driven_winding",1.),("from_high_winding",1.25)):
        net=circuit(args,case)
        direct=measure(net,["v(fx_return)","v(tip)"])
        measured=np.array([direct[hz]["v(fx_return)"]/direct[hz]["v(tip)"] for hz in f])
        error=max(abs(measured/receiver-1))
        assert error<.001,(case["state"],scale,error)
        row["integrated_control"]=dict(frequencies=len(f),max_relative_complex_error=error,
                                       deck_sha256=sha256(net.encode()).hexdigest())
    return row


def simulate_load(model, stimulus, hz, cycles, reference):
    deck=front_end(model,stimulus,reference=reference)
    sp.load(deck)
    sp.cmd("op")
    sp.cmd(f"tran {1/(hz*128):.12g} {cycles/hz:.12g} 0 {1/(hz*256):.12g}")
    t=np.array(sp.vector("time"))
    assert t[-1]>=(cycles-.001)/hz,(hz,t[-1],sp.logs[-8:])
    # One settled period on the same phase grid, then compare with the previous period.
    grid=(cycles-1+np.arange(1024)/1024)/hz
    def sample(node):
        return np.interp(grid,t,sp.vector(node))
    cur=-sample("i(vpos)")
    neg=sample("i(vneg)")
    out=sample("v(signal)")
    prior=np.interp(grid-1/hz,t,sp.vector("v(signal)"))
    row=dict(positive_A=float(cur.mean()),negative_A=float(neg.mean()),
             output_Vpk=float(max(abs(out-out.mean()))),last_cycle_shape_delta_V=float(max(abs((out-out.mean())-(prior-prior.mean())))))
    if not reference:
        row.update(stage1_range_V=[min(sample("v(eq1_out)")),max(sample("v(eq1_out)"))],
                   stage2_range_V=[min(sample("v(eq2_out)")),max(sample("v(eq2_out)"))])
    sp.cmd("destroy all")
    sp.cmd("remcirc")
    return row


def current_trials(model, replay):
    source=np.asarray(replay["source"]["tip_V"])
    hz=5000
    cycles=16
    line="Vpedal tip 0 PWL(\n"+"\n".join(
        "+ "+" ".join(f"{(k+i/len(source))/hz:.12g} {v:.10g}" for i,v in enumerate(source))
        for k in range(cycles))+f"\n+ {cycles/hz:.12g} {source[0]:.10g})"
    cases=[(str(f),f, f"Vpedal tip 0 SIN(0 1.35 {f})",12) for f in (20,1000,20000)]
    cases.append(("clip",hz,line,cycles))
    out={}
    for tag,hz,stim,n in cases:
        old=simulate_load(model,stim,hz,n,True)
        new=simulate_load(model,stim,hz,n,False)
        out[tag]=dict(reference=old,equalizer=new,additional_positive_A=new["positive_A"]-old["positive_A"],
                      additional_negative_A=new["negative_A"]-old["negative_A"])
    return out


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("sic","diode","model"):
        ap.add_argument(name)
    args=ap.parse_args()
    assert sha256(Path(args.model).read_bytes()).hexdigest()==MODEL_SHA
    paths=[SIM/n for n in ("1608a-return-drive.json","transformer-return-window.json","return-overload-replay.json")]
    copper,window,replay=(json.loads(p.read_text()) for p in paths)
    extra=current_trials(args.model,replay)
    print("Current controls:", json.dumps(extra), flush=True)
    # Use the front-end response in the assembled deck. Its global SPICE shunts
    # also load the manufacturer's internal high-impedance nodes.
    anchor = next(c for c in copper["rows"] if c["state"]=="active" and c["leakage_low_uH"]==10
                  and c["copper_scale"]==1 and c["magnetizing_basis"]=="from_driven_winding")
    anchor_deck = circuit(args,anchor)
    data=measure(anchor_deck,["v(signal)","v(tip)"])
    f=np.array(sorted(data))
    front=np.array([data[hz]["v(signal)"]/data[hz]["v(tip)"] for hz in f])
    rows=[]
    hashes={}
    for state in ("active","muted"):
        reference, readings, hashes[state]=native_and_port(args,state,window)
        original=np.array([reference[hz] for hz in f])
        port=np.array([readings[hz] for hz in f]).T
        tones=[t for t in window["strong_sines"] if t["state"]==state]
        for case in (c for c in copper["rows"] if c["state"]==state):
            rows.append(compare(args,case,f,front,original,port,tones,replay,copper["drive_AC_budget_W"],extra))
            print(state,case["leakage_low_uH"],case["copper_scale"],case["magnetizing_basis"],rows[-1]["clean_and_drive_fit"],flush=True)
    result=dict(checkpoint="CB-387",hardware_verified=False,sections=SECTIONS,model_sha256=MODEL_SHA,
                model_URL=SOURCE,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
                native_deck_sha256=hashes,front_deck_sha256=sha256(anchor_deck.encode()).hexdigest(),frequency_points=len(f),AC_budget_W=copper["drive_AC_budget_W"],
                scope="Fixed two-section analog equalizer designed about 10 uH leakage, 210.4 mH excitation scenario and nominal winding resistance. Loaded native AC and four signed clipped references. TLV9152 and OPAx134 manufacturer macromodels at 85 C. TPA3128D2 and transformer remain linear averaged models. Capacitor and resistor nominal values. Actual winding, parts, signal transfer, switching loss, ripple, distortion, EMI and fault handling remain open.",
                buffer_and_equalizer_current=extra,rows=rows)
    (SIM/"return-fixed-equalizer.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
