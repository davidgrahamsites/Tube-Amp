"""Test both-port power reduction against an independently solved linear transformer."""
import argparse
import cmath
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile

import numpy as np

from reduce_return_winding_power_balance import FIELDS, HIGH, LOADS, FREQUENCIES, run, cosine_interval
from reduce_return_winding_shunt import HEADER
from check_return_winding_shunt import winding

SIM = Path(__file__).resolve().parents[1] / "simulation"
TEMPLATE = SIM / "return-winding-power-template.csv"
RESULT = SIM / "return-winding-power-checks.json"


def export(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def trace(path, cols, hz, a, b, ripple=0.0, ramp=0.0):
    # Different recorder gain and time delay, same-source calibration removes them.
    t = np.arange(601) / (hz * 100)
    wave = np.sqrt(2) * np.exp(2j * np.pi * hz * t) * (1+ramp*(t/t[-1]-0.5))
    va = (wave * a * 0.97).real
    vb = (wave * b * cmath.rect(1.04, 0.03)).real + abs(b) * ripple * np.sin(4*np.pi*hz*t)
    with path.open("w", newline="") as file:
        w = csv.writer(file)
        w.writerow(cols)
        w.writerows(zip(t, va + 1e-6, vb - 2e-6))


def verify():
    files = [SIM / name for name in ("return-winding-test-loads.json","1608a-return-drive.json","return-winding-loss.json")]
    model, winding_data, assumptions = [json.loads(p.read_bytes()) for p in files]
    keys = [{"load": load, "target_hz": f} for f in FREQUENCIES for load in LOADS]
    negative = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        fixture = work / "fixture.txt"
        fixture.write_text("Synthetic fixed 1 ohm shunt and buffered probes; deliberately different complex channel scales. No instrument or transformer used.")
        manifest = work / "rows.csv"
        rows, truth = [], []
        for key in keys:
            load, f = key["load"], float(key["target_hz"])
            r, c = model["load_R_ohm_C_F"][load]
            probe_r, probe_c = model["probe_R_ohm_C_F"]
            g = 1/r + 1/probe_r
            admittance = g + 2j*math.pi*f*(c+probe_c)
            h, yin = winding(f, admittance, winding_data, assumptions["assumed_leakage_H"])
            low = 0.100 * min(1, f/82.4)
            current = low * yin
            high = low * h
            shunt_tip_y = 1 + 1/1e6 + 2j*math.pi*f*110e-12
            black = current/shunt_tip_y
            white = low + black
            prefix = f'{load}-{f:g}-'
            paths = {name:prefix+name+".csv" for name in ("input_before","input_after","shunt_calibration","output","output_calibration")}
            trace(work/paths["input_before"], HEADER, f, white, black)
            trace(work/paths["input_after"], HEADER, f, 1.001*white, 1.001*black)
            trace(work/paths["output"], HIGH, f, white, high)
            trace(work/paths["shunt_calibration"], HEADER, f, 0.01, 0.01)
            trace(work/paths["output_calibration"], HIGH, f, 0.02, 0.02)
            if key["load"] == "heavy" and f == 20000:
                heavy_white, heavy_high = white, high
            rows.append(dict(**key,**paths, unit="synthetic 1608A model", source_kind="synthetic",
                fixture_record=fixture.name, shunt_ohm=1, black_probe_ohm=1e6, black_probe_pF=110,
                white_actual_per_indicated=1/0.97, actual_hz=f, frequency_bound_hz=0.0002*f,
                high_total_conductance_uS=g*1e6, conductance_bound_uS=0.0015*g*1e6,
                winding_voltage_bound_V=0.005*low+2e-6, winding_current_bound_A=0.005*abs(current)+5e-6,
                current_phase_bound_deg=0.2, high_voltage_bound_V=0.005*abs(high)+20e-6,
                max_residual_percent=1.0,match_bound_percent=0.3))
            # Port power and resistive losses follow different physical paths.
            pin = low * current.real
            pout = abs(high)**2*g
            copper = abs(current)**2*winding_data["driven_winding_DCR_ohm"] + abs(high*admittance)**2*winding_data["high_winding_DCR_ohm"]
            assert math.isclose(pin-pout, copper, rel_tol=1e-10)
            truth.append((abs(current),pin,pout,copper))
        export(manifest,rows)
        report = run(manifest)
        receipt = []
        for row, values in zip(report["rows"], truth):
            names=("winding_current_Arms_interval","input_real_W_interval","loaded_output_real_W_interval","transformer_loss_W_interval")
            assert all(row[name][0] <= value <= row[name][1] for name,value in zip(names,values))
            assert row["status"] in ("positive loss resolved","loss unresolved")
            receipt.append(dict(load=row["load"],Hz=row["actual_Hz"],status=row["status"],known_current_Arms=values[0],
                known_input_W=values[1],known_load_W=values[2],known_copper_W=values[3],**{name:row[name] for name in names}))
        assert 0 < report["resolved_count"] < len(rows)
        point = ("heavy", "20000")
        v = next(r for r in rows if (r["load"],r["target_hz"])==point)
        def effect(label, changes, expect):
            export(manifest,[dict(v, **changes)])
            try:
                status = run(manifest,point)["rows"][0]["status"]
            except ValueError as err:
                status = "rejected"
                why = str(err)
            else:
                why = status
            assert status == expect, (label,status,expect)
            negative.append({"case":label,"observed":why})
        effect("External power exceeds input beyond both error bounds",{"high_total_conductance_uS":2*v["high_total_conductance_uS"]},"contradictory negative loss")
        effect("Resolution too poor to separate the powers",{"high_voltage_bound_V":v["high_voltage_bound_V"]*55},"loss unresolved")
        effect("Current comparable to its error floor",{"winding_current_bound_A":1},"unusable recording")
        effect("Copy of the first recording used as its repeat",{"input_after":v["input_before"]},"rejected")
        effect("Missing unit ID",{"unit":" "},"rejected")
        effect("Wrong scope frequency",{"actual_hz":18000},"rejected")
        effect("Unresolved external load conductance",{"conductance_bound_uS":v["high_total_conductance_uS"]},"rejected")
        effect("No documented angular bound",{"current_phase_bound_deg":0},"rejected")
        effect("No phase discrimination on a reactive load",{"current_phase_bound_deg":180},"loss unresolved")
        export(manifest,[v])
        try:
            run(manifest)
        except ValueError as err:
            negative.append({"case":"Single point submitted for full matrix","observed":str(err)})
        else:
            raise AssertionError("Incomplete matrix accepted")
        # Change the observed high port while leaving the before and after current readings fixed.
        for prefix,level,distortion in (("noise",1,0.07),("drift",1.1,0)):
            name=prefix+".csv"
            trace(work/name,HIGH,20000,level*heavy_white,level*heavy_high,distortion)
            effect("Distorted high-side trace" if distortion else "White reference changed",{"output":name},"unusable recording")
        # Both channels ramp together and retain an apparently steady ratio.
        trace(work/"ramp.csv", HIGH, 20000, heavy_white, heavy_high, ramp=0.018)
        effect("Both channels ramp together with constant voltage ratio", {"output":"ramp.csv"}, "unusable recording")
    # A cosine bound must include extrema inside a phase interval, also across the +/-180 seam.
    assert cosine_interval(0,0.2)[1] == 1 and cosine_interval(179.95,0.2)[0] == -1
    return dict(checkpoint="CB-469",hardware_verified=False,source="Synthesized waves from a linear transformer with copper loss only, using the three CB-445 loads including a 10 MΩ/12 pF high-side probe. 0.1 V RMS low-winding drive, reduced proportionally below 82.4 Hz. Recorder scales differ. The second input capture is 0.1% higher. No measured readings.",
                error_example="Illustrative bounded errors: low voltage 0.5% + 2 µV, input current 0.5% + 5 µA, relative phase 0.2°, high voltage 0.5% + 20 µV, conductance 0.15%, repeatability 0.3%. Actual equipment needs its own bounds.",
                resolved_count=report["resolved_count"],unresolved_count=len(rows)-report["resolved_count"],
                known_answers_enclosed=len(receipt),rows=receipt,negative_controls=negative,
                inputs_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                    [*files,TEMPLATE,Path(__file__),*[Path(__file__).with_name(x) for x in ("reduce_return_winding_power_balance.py","reduce_return_winding_shunt.py","reduce_return_winding_ratio.py","reduce_return_winding_capture.py","check_return_winding_shunt.py","reduce_return_winding_measurements.py")]]})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-template",action="store_true",help="Regenerate the blank 21-point input template before checking")
    if parser.parse_args().write_template:
        export(TEMPLATE,[{"load":l,"target_hz":f} for f in FREQUENCIES for l in LOADS])
    data=verify()
    RESULT.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
    print(f"{data['known_answers_enclosed']} synthetic states. {data['resolved_count']} resolved, {data['unresolved_count']} unresolved. {len(data['negative_controls'])} review and rejection controls.")
