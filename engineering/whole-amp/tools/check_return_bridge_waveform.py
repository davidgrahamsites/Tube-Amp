"""Check a fixed-gain, averaged differential driver into the installed return load."""
import argparse
from hashlib import sha256
import json
from math import pi, sqrt

import numpy as np

from check_transformer_return import SIM, change, fixture, sp

RATIO = sqrt(3500/8)
MAGNETIZING_H = 28.
HIGH_R, LOW_R = 215., 1.05
TOP, BOTTOM, INPUT_R = 43200., 5110., 60000.
FILTER_L, FILTER_C = 10e-6, .68e-6
LEG_R = .09 + .0695


def port_circuit(sic, diode, state):
    return fixture(sic, diode, state, "Vprobe port 0 DC 0 AC 1")


def bridge_circuit(sic, diode, state, leakage):
    bridge = f"""Rtop low divider {TOP}
Rbottom divider 0 {BOTTOM}
Cinb divider signal 1.5u
Rinb signal 0 {INPUT_R}
Esrcp srcp 0 signal 0 5
Esrcn srcn 0 signal 0 -5
Rbridgep srcp legp {LEG_R}
Rbridgen srcn legn {LEG_R}
Lfilterp legp fp {FILTER_L}
Lfiltern legn fn {FILTER_L}
Cfilterp fp 0 {FILTER_C}
Cfiltern fn 0 {FILTER_C}
Rlowcopper fp aftercu {LOW_R}
{f'Lleak aftercu ex {leakage}' if leakage else 'Vleak aftercu ex 0'}
Lmag ex fn {MAGNETIZING_H/RATIO**2}
Eturns induced 0 ex fn {RATIO}
Vsense induced winding 0
Fload ex fn Vsense {RATIO}
Rhighcopper winding port {HIGH_R}"""
    text=fixture(sic,diode,state,bridge)
    text=change(text,"VINPUT pedal 0 DC 0 AC 0","VINPUT pedal 0 DC 0 AC 1")
    return change(text,"RSEP1 low inm 24k","Roldstub 0 inm 24k")


def measure(text, nodes):
    sp.load(text)
    sp.cmd("op")
    output = {}
    for sweep in ("lin 1 20 20","lin 1 82.4 82.4","lin 1 440 440","lin 1 1000 1000",
                  "dec 30 20 100000","lin 20 5000 100000"):
        sp.cmd("ac "+sweep)
        frequencies=np.real(sp.vector("frequency"))
        responses={key:sp.vector(key) for key in nodes}
        for i,hz in enumerate(frequencies):
            output[round(float(hz),6)]={key:complex(values[i]) for key,values in responses.items()}
    sp.cmd("destroy all")
    sp.cmd("remcirc")
    return output


def network(hz, transfer, load_y, leakage):
    # Independently solve backwards with one volt at the high-side port.
    s = 2j*pi*hz
    high_emf = 1+HIGH_R*load_y
    low_i = RATIO*(load_y+high_emf/(s*MAGNETIZING_H))
    filtered = high_emf/RATIO+(LOW_R+s*leakage)*low_i
    source_i = low_i+s*FILTER_C*filtered/2
    drive = filtered+2*(LEG_R+s*FILTER_L)*source_i
    xc = 1/(s*1.5e-6)
    parallel = 1/(1/BOTTOM+1/(xc+INPUT_R))
    divider = parallel/(TOP+parallel)*INPUT_R/(xc+INPUT_R)
    return 10*divider*transfer/drive, drive/source_i


def waveform(input_samples, points):
    spectrum=np.fft.rfft(input_samples-np.mean(input_samples))
    result=np.zeros_like(spectrum)
    for k in range(1,21):
        result[k]=spectrum[k]*points[5000*k]["receiver_per_low"]
    return np.fft.irfft(result,n=len(input_samples))


def rectangular(phasor):
    return [phasor.real,phasor.imag]


def run_case(sic, diode, state, leakage, port, rated, tones, replay):
    text=bridge_circuit(sic,diode,state,leakage)
    nodes=["v(fx_return)","v(tip)","v(low)","v(srcp)","v(srcn)","i(esrcp)","i(esrcn)"]
    data=measure(text,nodes)
    points={}
    for hz,d in data.items():
        h,y=port[hz]
        closed,z=network(hz,h,y,leakage)
        sim=d["v(fx_return)"]/d["v(low)"]
        v=d["v(srcp)"]-d["v(srcn)"]
        amps=-d["i(esrcp)"]
        imbalance=abs(d["i(esrcp)"]+d["i(esrcn)"])
        assert imbalance<2e-6,(hz,imbalance)
        error=max(abs(sim/closed-1),abs((v/amps)/z-1))
        # Integrated sparse solve versus port factorization. A 0.1% maximum
        # disagreement is 0.009 dB, well below the 0.5 dB audio screen.
        assert error<.001,(hz,error)
        tip=d["v(tip)"]
        points[hz]=dict(receiver_per_low=sim,receiver_per_tip=d["v(fx_return)"]/tip,
                        drive_per_tip=v/tip,load_per_tip=amps/tip,z=z,agreement=error,imbalance_A=imbalance)
    clean=[dict(mains_V=r["mains_V"],target_Vpk=r["receiver_Vpk"],
                predicted_Vpk=abs(points[1000]["receiver_per_tip"])*r["jack_Vpk"]) for r in rated]
    strong=[]
    for r in tones:
        if r["state"] != state:
            continue
        p=points[r["Hz"]]
        v=1.35*p["drive_per_tip"]
        amps=1.35*p["load_per_tip"]
        voltage=1.35*abs(p["receiver_per_tip"])
        real_W=(v*amps.conjugate()).real/2
        strong.append(dict(Hz=r["Hz"],receiver_Vpk=voltage,target_range_Vpk=r["receiver_Vpk"],
                           in_reference_range=r["receiver_Vpk"][0]<=voltage<=r["receiver_Vpk"][1],
                           bridge_Vpk=abs(v),bridge_Apk=abs(amps),delivered_W=real_W,
                           estimated_15V_A=.0185+real_W/15))
    low=np.asarray(replay["source"]["low_V"])
    wave=waveform(low,points)
    comparisons=[]
    for r in replay["rows"]:
        if r["scale"]!=1 or r["steps"]!=384:
            continue
        native=np.asarray(r["wave_V"]["fx_return"])
        centered=native-native.mean()
        f=np.fft.rfft(centered)
        f[21:]=0
        ref=np.fft.irfft(f,n=len(native))
        comparisons.append(dict(rail_V=r["rail_V"],corner=r["corner"],
            reference_Vpk=[min(centered),max(centered)],
            same_band_rms_difference_pct=100*np.linalg.norm(wave-ref)/np.linalg.norm(ref),
            reference_above_100k_rms_pct=100*np.linalg.norm(centered-ref)/np.linalg.norm(centered)))
    peak_hz=max(points,key=lambda f:abs(points[f]["receiver_per_tip"]))
    low_z=min(points,key=lambda f:abs(points[f]["z"]))
    return dict(state=state,leakage_low_uH=leakage*1e6,deck_sha256=sha256(text.encode()).hexdigest(),
                checked_frequencies=len(data),max_relative_solver_difference=max(r["agreement"] for r in points.values()),
                max_bridge_current_imbalance_A=max(r["imbalance_A"] for r in points.values()),
                clean=clean,strong=strong,sampled_peak_Hz=peak_hz,
                sampled_peak_dB_vs_1k=20*np.log10(abs(points[peak_hz]["receiver_per_tip"]/points[1000]["receiver_per_tip"])),
                min_sampled_bridge_impedance_ohm=abs(points[low_z]["z"]),min_impedance_Hz=low_z,
                response=[dict(Hz=hz,receiver_per_drive=rectangular(p["receiver_per_tip"]/p["drive_per_tip"]),
                               drive_admittance_S=rectangular(p["load_per_tip"]/p["drive_per_tip"]),
                               receiver_per_tip=rectangular(p["receiver_per_tip"]))
                          for hz,p in sorted(points.items())],
                clipped_range_V=[min(wave),max(wave)],clipped_wave_V=wave.tolist(),clipped_comparisons=comparisons)


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("sic_model")
    args.add_argument("diode_model")
    options=args.parse_args()
    paths=[SIM/n for n in ("transformer-return-window.json","return-overload-replay.json","domestic-return-windings.json")]
    window,replay,windings=[json.loads(p.read_text()) for p in paths]
    part=windings["candidates"][0]
    assert (part["high_R"],part["low_R"],part["L_H"],part["ratio"])==(HIGH_R,LOW_R,MAGNETIZING_H,RATIO)
    rows=[]
    port_hashes={}
    for state in ("active","muted"):
        source=port_circuit(options.sic_model,options.diode_model,state)
        port_hashes[state]=sha256(source.encode()).hexdigest()
        assert port_hashes[state]==window["probe_deck_sha256"][state][0]
        data=measure(source,["v(fx_return)","i(vprobe)"])
        port={hz:(d["v(fx_return)"],-d["i(vprobe)"]) for hz,d in data.items()}
        for r in window["loads"]:
            if r["state"]==state:
                assert abs(port[r["Hz"]][0]-complex(*r["transfer"]))<1e-8
        for leakage in (0.,10e-6,50e-6):
            rows.append(run_case(options.sic_model,options.diode_model,state,leakage,port,
                                 window["rated_clean"],window["strong_sines"],replay))
    out=dict(checkpoint="CB-383",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
             port_deck_sha256=port_hashes, scope="Linear averaged driver at fixed nominal 20 dB gain. Two 10 uH / 680 nF filter legs. 69.5 mOhm inductor and 90 mOhm switch per leg. 0/10/50 uH total leakage referred to driven winding are sensitivities, not part limits. Native clean and overload sources, 20 clipped harmonics through 100 kHz. No PWM ripple, ferrite or core nonlinearity, winding capacitance or THD prediction.",
             sources=["https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf",
                      "https://www.coilcraft.com/en-us/products/power/high-voltage-inductors/xal/xal7030/xal7030-103/",
                      part["listing"]],rows=rows)
    (SIM/"return-bridge-waveform.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
