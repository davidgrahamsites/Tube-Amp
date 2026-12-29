"""Test whether the published forward response identifies reverse effects-return transfer."""
from argparse import ArgumentParser
from cmath import phase
from hashlib import sha256
import json
from math import degrees, log10, pi, radians, sqrt, tan
from pathlib import Path

import numpy as np

from check_return_bridge_waveform import FILTER_C, FILTER_L, LEG_R, SIM, sp
from check_1608a_return_drive import HIGH_R, LOW_R, RATIO

SOURCE = "https://www.hammfg.com/files/parts/pdf/1608A.pdf"
FREQUENCIES = (20, 1000, 5000, 10000, 20000, 50000)
SOURCE_R = (8000 + HIGH_R) / RATIO**2
LOAD_R = LOW_R + 16
# Approximate readings of the dotted 16 ohm phase trace on page 3.
PHASE_TARGETS = (4.0, -4.0)


def winding_parts(bass_deg, treble_deg):
    # The denominator is K + jw*L - j*Rs*Rl/(w*Lm).
    w0, w1 = 2*pi*20, 2*pi*20000
    t0, t1 = tan(radians(-bass_deg)), tan(radians(-treble_deg))
    x = (w1*t1 - w0*t0) / (w1*w1 - w0*w0)
    y = w0*(w0*x - t0)
    total = SOURCE_R + LOAD_R
    k = 2*total / (1 + sqrt(1 - 4*x*y*total / LOAD_R))
    leak = x*k
    magnetizing = SOURCE_R*LOAD_R / (y*k)
    return {
        "series": dict(Lm_H=magnetizing, Ls_H=leak, Cp_F=0, Gp_S=0),
        "shunt": dict(Lm_H=magnetizing, Ls_H=0, Cp_F=leak/(SOURCE_R*LOAD_R),
                      Gp_S=leak/(LOAD_R*magnetizing)),
    }


def excitation(s, parts):
    return 1/(s*parts["Lm_H"]) + parts["Gp_S"] + s*parts["Cp_F"]


def forward(hz, parts):
    s = 2j*pi*hz
    branch = LOAD_R + s*parts["Ls_H"]
    denom = SOURCE_R + branch + SOURCE_R*branch*excitation(s, parts)
    return 16/(RATIO*denom)


def reverse(hz, y_load, jr1_per_port, parts):
    # Start with 1 V peak on the high-winding terminals and solve backward.
    s = 2j*pi*hz
    induced = (1 + HIGH_R*y_load) / RATIO
    low_current = RATIO*y_load + induced*excitation(s, parts)
    low_terminal = induced + low_current*(LOW_R + s*parts["Ls_H"])
    bridge_current = low_current + low_terminal*s*FILTER_C/2
    command = low_terminal + 2*(LEG_R + s*FILTER_L)*bridge_current
    return jr1_per_port/low_terminal, jr1_per_port/command


def open_low_z(hz, parts):
    s = 2j*pi*hz
    return LOW_R + s*parts["Ls_H"] + 1/excitation(s, parts)


def treble_parts(complex_open_z, phase_deg):
    # Hold the full chosen terminal impedance at 1 kHz, then fit the phase
    # of the forward 8 kohm/16 ohm test at 20 kHz. The supplier measured
    # impedance magnitude; its phase is conditional on the CB-425 loss fit.
    w = 2*pi*1000
    models = {}
    for mode, maximum in (("series", 100e-6), ("shunt", 300e-9)):
        def parts(value):
            leak = value if mode == "series" else 0.
            capacitance = value if mode == "shunt" else 0.
            y = 1/(complex_open_z - LOW_R - 1j*w*leak)
            inductance = 1/(w*(w*capacitance - y.imag))
            return dict(Lm_H=inductance, Ls_H=leak, Cp_F=capacitance, Gp_S=y.real)

        lo, hi = 0., maximum
        def angle(value):
            return degrees(phase(forward(20000, parts(value))))
        assert angle(lo) > phase_deg > angle(hi)
        for _ in range(50):
            mid = (lo+hi)/2
            if angle(mid) > phase_deg:
                lo=mid
            else:
                hi=mid
        fitted=parts((lo+hi)/2)
        assert min(fitted.values())>=0 and abs(open_low_z(1000,fitted)-complex_open_z)<1e-8
        models[mode]=fitted
    return models


def passive_lines(parts):
    lines = [f'Lmag core 0 {parts["Lm_H"]:.16g}']
    if parts["Ls_H"]:
        lines.append(f'Lseries tap core {parts["Ls_H"]:.16g}')
    else:
        lines.append("Vwire tap core 0")
    if parts["Cp_F"]:
        lines.append(f'Cshunt core 0 {parts["Cp_F"]:.16g}')
    if parts["Gp_S"]:
        lines.append(f'Rshunt core 0 {1/parts["Gp_S"]:.16g}')
    return lines


def spice_voltage(lines, hz, node):
    sp.load("\n".join(["Two-port check", *lines, ".end", ""]))
    try:
        sp.cmd(f"ac lin 1 {hz} {hz}")
        return complex(sp.vector(f"v({node})")[0])
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def independent(hz, row, parts):
    # Independent current/voltage controlled sources for the ideal transformer.
    # Reverse: fix the actual winding terminal voltages, then load the high side.
    y = complex(*row["port_Y_S"])
    s = 2j*pi*hz
    shunt = [f'Rport port 0 {1/y.real:.16g}']
    if y.imag > 0:
        shunt.append(f'Cport port 0 {y.imag/s.imag:.16g}')
    elif y.imag < 0:
        shunt.append(f'Lport port 0 {-1/(y.imag*s.imag):.16g}')
    network = [*passive_lines(parts), f"Rlow white tap {LOW_R}",
               f"Eturns high 0 core 0 {RATIO:.16g}", "Vsense high lead 0",
               f"Fturns core 0 Vsense {RATIO:.16g}", f"Rhigh lead port {HIGH_R}"]
    fixture = ["Vin input 0 DC 0 AC 1", "Rsource input port 8000", "Rload white 0 16"]
    fwd = spice_voltage(network + fixture, hz, "white")
    rev = spice_voltage(network + shunt + ["Vin white 0 DC 0 AC 1"], hz, "port")
    drive = ["Vcmd bridge 0 DC 0 AC 1", f"Rbridge bridge out {2*LEG_R}",
             f"Lfilter out white {2*FILTER_L}", f"Cfilter white 0 {FILTER_C/2}"]
    bridge = spice_voltage(network + shunt + drive, hz, "port")
    transfer = complex(*row["JR1_per_port"])
    a, b = reverse(hz, y, transfer, parts)
    return max(abs(fwd/forward(hz, parts)-1), abs(rev*transfer/a-1), abs(bridge*transfer/b-1))


def descriptor(value):
    return dict(magnitude=abs(value), phase_deg=degrees(phase(value)))


def main(pdf):
    import pymupdf
    with pymupdf.open(pdf) as doc:
        assert len(doc)==4 and "1608A" in doc[0].get_text() and len(doc[2].get_images())==3
        assert "642.8" in doc[1].get_text() and "TYPICAL TEST CIRCUIT" in doc[3].get_text().upper()
    source = SIM / "return-winding-test-loads.json"
    loads = json.loads(source.read_bytes())
    target = json.loads((SIM/"return-filter-parts.json").read_bytes())["target_Vpk"]["20000"]
    designs = winding_parts(*PHASE_TARGETS)
    designs["CB-441 reference"] = dict(Lm_H=.2104, Ls_H=10e-6, Cp_F=0, Gp_S=0)
    rows = []
    tests = []
    max_error = 0.
    for label, parts in designs.items():
        phase_gain = []
        for hz in FREQUENCIES:
            gain = forward(hz, parts)
            phase_gain.append(dict(Hz=hz, phase_deg=degrees(phase(gain)),
                                   relative_dB=20*log10(abs(gain/forward(1000, parts)))))
        rx = []
        for row in loads["rows"]:
            hz = row["Hz"]
            y, h = complex(*row["port_Y_S"]), complex(*row["JR1_per_port"])
            a, b = reverse(hz, y, h, parts)
            max_error=max(max_error, independent(hz, row, parts))
            rx.append(dict(state=row["state"], Hz=hz, JR1_per_low=descriptor(a), JR1_per_command=descriptor(b),
                           required_command_Vpk=[v/abs(b) for v in target] if hz==20000 and row["state"]=="active" else None))
        for name, (r,c) in loads["load_R_ohm_C_F"].items():
            f = 20000
            probe_r,probe_c=loads["probe_R_ohm_C_F"]
            y = 1/r + 1/probe_r + 2j*pi*f*(c+probe_c)
            a, _ = reverse(f, y, 1, parts)
            tests.append(dict(model=label, load=name, high_per_low=descriptor(a)))
        rows.append(dict(model=label, parts=parts, forward=phase_gain, reverse=rx,
                         open_low_at_1k_ohm=abs(open_low_z(1000, parts))))
    grid=np.geomspace(20,50000,513)
    same=max(abs(forward(f,designs["series"])/forward(f,designs["shunt"])-1) for f in grid)
    assert same < 1e-12 and max_error < 1e-6, (same,max_error)
    cases=[]
    for bass in (3,4,5):
        for treble in (-3,-4,-5):
            row=next(r for r in loads["rows"] if r["Hz"]==20000 and r["state"]=="active")
            bounds={}
            for name,p in winding_parts(bass,treble).items():
                _,b=reverse(20000,complex(*row["port_Y_S"]),complex(*row["JR1_per_port"]),p)
                bounds[name]=[v/abs(b) for v in target]
            cases.append(dict(bass_deg=bass,treble_deg=treble,required_command_Vpk=bounds,
                              separated=bounds["series"][1]<bounds["shunt"][0]))
    loss_file = SIM/"return-winding-loss.json"
    loss = json.loads(loss_file.read_bytes())
    target_open = complex(*loss["conditional_terminal_Z_ohm"])
    refits = []
    row = next(r for r in loads["rows"] if r["Hz"]==20000 and r["state"]=="active")
    for nominal_phase in (-3, -4, -5):
        pair = treble_parts(target_open, nominal_phase)
        for label, parts in pair.items():
            gains = [forward(f,parts)/forward(1000,parts) for f in FREQUENCIES]
            a, b = reverse(20000, complex(*row["port_Y_S"]), complex(*row["JR1_per_port"]),parts)
            max_error = max(max_error, independent(20000,row,parts))
            checks = {}
            for name,(fixture_r,fixture_c) in loads["load_R_ohm_C_F"].items():
                rp,cp = loads["probe_R_ohm_C_F"]
                fixture_y = 1/fixture_r + 1/rp + 2j*pi*20000*(fixture_c+cp)
                checks[name] = descriptor(reverse(20000,fixture_y,1,parts)[0])
            refits.append(dict(model=label, forward_20k_phase_deg=nominal_phase, parts=parts,
                               low_open_1k_ohm=descriptor(open_low_z(1000,parts)),
                               high_open_1k_ohm=abs(HIGH_R+RATIO**2/excitation(2j*pi*1000,parts)),
                               forward_20Hz_phase_deg=degrees(phase(forward(20,parts))),
                               relative_forward_dB=[20*log10(abs(v)) for v in gains],
                               forward_phase_deg=[degrees(phase(forward(f,parts))) for f in FREQUENCIES],
                               JR1_per_low_20k=descriptor(a), JR1_per_command_20k=descriptor(b),
                               required_command_Vpk=[v/abs(b) for v in target], bench_transfer_20k=checks))
    assert max_error < 1e-6
    out = SIM/"return-winding-forward.json"
    inputs = [Path(__file__), source, loss_file, SIM/"return-filter-parts.json",
              Path(__file__).with_name("check_return_bridge_waveform.py"),
              Path(__file__).with_name("check_1608a_return_drive.py")]
    result=dict(checkpoint="CB-445", hardware_verified=False, manufacturer=SOURCE,
                manufacturer_pdf_sha256=sha256(pdf.read_bytes()).hexdigest(),
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in inputs},
                phase_readings_deg=PHASE_TARGETS, manufacturer_open_low_1k_1V_ohm=642.8,
                forward_grid_points=len(grid), max_forward_complex_difference_fraction=same,
                max_independent_spice_relative_error=max_error, loads_20k=tests,
                rows=rows, phase_reading_sensitivity=cases, conditioned_on_1k_open=refits,
                conditional_1k_target_ohm=descriptor(target_open),
                scope="Positive-element counterexamples matched to rounded 16-ohm phase readings on Hammond page 3, with 8 kohm forward source and 16 ohm load. Both give the same forward complex gain; their approximations to the printed trace are not guaranteed product limits. They do not fit the open-circuit readings. The separate treble models reproduce the CB-425 conditional low-side complex open impedance (published magnitude, assumed phase) and the selected 20 kHz forward phase. They are not broadband fits and need not fit the different flux level of the open high-side test. Reverse receiver admittance and transfer are linearized from the authenticated earlier model. Required command uses its JR1 target as a linear scaling screen. No actual winding fitted, no large-signal or physical measurement.")
    temp=out.with_suffix(".tmp")
    temp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    temp.replace(out)


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__);parser.add_argument("pdf",type=Path)
    main(parser.parse_args().pdf)
