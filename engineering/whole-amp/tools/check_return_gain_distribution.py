"""CB-443. Bound a lower-voltage spring split and a post-mix driver with loaded V4."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_loaded_return_mix import AMP, change, netlist, sp
from return_pedal_reference import fixture_hash

SIM = AMP / "simulation"
SCALE = 12.0
TANK_MV = 10.0
NAMES = ("split", "send_in", "driver", "drivecap", "wet_ac", "mix_out", "post", "v4_drive",
         "pi_g1", "pi_g2", "pi_k", "speaker", "gold", "buffer")
RECEIPTS = ("rated-loop-levels.json", "return-overload-replay.json", "return-mix-transfer.json",
            "transformer-return-window.json", "return-equalizer-trim.json")


def signed_source(name, node, wave, hz, cycles):
    count = len(wave)
    lines = [f"V{name} {node} 0 PWL("]
    for i in range(cycles):
        values = []
        for j, v in enumerate(wave):
            phase = i+j/count
            values.append(f"{phase/hz:.12g} {v*min(phase/2, 1):.10g}")
        lines.extend("+ "+" ".join(values[k:k+12]) for k in range(0, count, 12))
    lines.append(f"+ {cycles/hz:.12g} {wave[0]:.10g} )")
    return "\n".join(lines)


def circuit(models, source, kind, cycles, gain):
    hz = source["Hz"]
    deck = netlist(*models, 6600, 0, source["tank_mVpk"], 0, "active", hz)
    deck = change(deck, ".options method=trap maxord=2", ".options method=gear maxord=2")
    deck = change(deck, "R612 FX_RETURN MIX_OUT 100000.0", "R612 split MIX_OUT 100000")
    deck = change(deck, "C601 FX_RETURN IN_AC 1.0000000000000001e-07", "C601 split IN_AC 100n")
    deck = change(deck, "C19 MIX_OUT PI_G1 2.2000000000000002e-08", "C19 v4_drive PI_G1 22n")
    extras = []
    for label in ("gold", "buffer"):
        if label+"_V" in source:
            extras.append(signed_source(label, label, source[label+"_V"], hz, cycles))
        else:
            amp = source[label+"_Vpk"]
            extras.append(f"B{label} {label} 0 V={amp}*min(time*{hz}/2,1)*sin(2*pi*{hz}*time)")
    if kind == "original":
        extras.extend(("Esplit split 0 gold 0 1", "Vthrough mix_out v4_drive 0", "Epost post 0 v4_drive 0 1"))
    else:
        if kind == "scaled_reference":
            extras.append(f"Esplit split 0 gold 0 {1/SCALE:.14g}")
        else:
            extras.append(f"Esplit split 0 buffer 0 {gain/SCALE:.14g}")
        # Preserve the original single-pole send divider ratio and time constant
        # with a 12-times-smaller input. Include the actual clamps and buffer.
        deck = change(deck, "R601 IN_AC SEND_IN 1370000", "R601 IN_AC SEND_IN 22500")
        deck = change(deck, "C601 split IN_AC 100n", "C601 split IN_AC 1.2u")
        # Keep R612. Compensate for the removed wet input conductance to retain
        # the native mixer impedance when the two source voltages are stiff.
        deck = change(deck, "R618 WET_AC MIX_OUT 1000000.0", "R618 WET_AC MIX_OUT 12meg")
        r_comp = 1/(1/1e6-1/12e6)
        r_out = 1/(1/100000+1/1e6+1/10e6)
        extras.extend((f"Rbalance mix_out 0 {r_comp:.12g}", f"Epost post 0 mix_out 0 {SCALE}",
                       f"Rpost post v4_drive {r_out:.12g}"))
    return change(deck+"\n", ".end", "\n".join(extras)+"\n.end")


def run(job):
    models, source, kind, cycles, steps, gain = job
    hz = source["Hz"]
    deck = circuit(models, source, kind, cycles, gain)
    stop = cycles/hz
    sp.load(deck)
    try:
        sp.cmd("option itl4=300")
        sp.cmd("save "+" ".join(f"v({n})" for n in NAMES))
        dt = 1/(hz*steps)
        sp.cmd(f"tran {dt:.14g} {stop:.14g} {stop-3/hz:.14g} {dt:.14g}")
        time = np.asarray(sp.vector("time"))
        assert len(time)>steps and time[-1] >= stop-1e-10, (source["name"], kind, sp.logs[-6:])
        grid = (cycles-2+np.arange(1024)/512)/hz
        data = {n:np.interp(grid, time, sp.vector("v("+n+")")) for n in NAMES}
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    data["coil_A"] = (data["driver"]-data["drivecap"])/220
    data["v4_grid_to_cathode"] = data["pi_g1"]-data["pi_k"]
    data["v4_differential"] = data["pi_g1"]-data["pi_g2"]
    record = {}
    for n, wave in data.items():
        assert np.isfinite(wave).all()
        final = wave[512:]
        coef = 2*np.fft.rfft(final-final.mean())/len(final)
        record[n] = dict(min=float(min(final)), max=float(max(final)), mean=float(np.mean(final)),
                         fundamental=float(abs(coef[1])), last_cycle_difference=float(max(abs(final-wave[:512]))))
    recorded = ("split", "v4_drive", "pi_g1", "v4_differential", "send_in", "coil_A", "wet_ac", "speaker")
    return dict(source=source["name"], kind=kind, cycles=cycles, steps_per_cycle=steps,
                deck_sha256=fixture_hash(deck), nodes=record, completed_s=float(time[-1]),
                wave={n:data[n][512:].tolist() for n in recorded})


def main(models, cache):
    rated, clip, _, window, model_sig = [json.loads((SIM/n).read_bytes()) for n in RECEIPTS]
    for path, name in zip(models, ("renegade-sic.cb296","renegade-us1g.cb296"), strict=True):
        assert sha256(Path(path).read_bytes()).hexdigest() == model_sig["source_sha256"][name]
    reference = rated["windows"][-1]
    nodes = reference["nodes"]
    gain = nodes["fx_return"]["fundamental_Vpk"]/nodes["low"]["fundamental_Vpk"]
    conditions = []
    for name, dry, wet in (("rated dry",1,0), ("pickup only",0,TANK_MV), ("rated with pickup",1,TANK_MV)):
        conditions.append(dict(name=name, Hz=1000, tank_mVpk=wet, gold_Vpk=dry*nodes["fx_return"]["fundamental_Vpk"],
                               buffer_Vpk=dry*nodes["low"]["fundamental_Vpk"]))
    ranges = []
    for r in clip["rows"]:
        if r["scale"]!=1 or r["steps"]!=384:
            continue
        source = r["wave_V"]
        label = f'{r["rail_V"]} V, corner {r["corner"]:+d}'
        ranges.append(dict(source=label, input_range_V=[min(source["low"]),max(source["low"])],
                           JR1_range_V=[min(source["fx_return"]),max(source["fx_return"])],
                           proposed_split_reference_V=[min(source["fx_return"])/SCALE,max(source["fx_return"])/SCALE]))
        if (r["rail_V"],r["corner"]) in ((300,-1),(320,1)):
            conditions.append(dict(name=label, Hz=clip["source"]["hz"], tank_mVpk=0,
                                   gold_V=source["fx_return"], buffer_V=source["low"]))
    tasks = []
    for source in conditions:
        for kind in ("original", "scaled_reference", "buffer_gain"):
            tasks.append((tuple(models),source,kind,48,192,gain))
    # Repeat the largest clipped case at twice the timestep density and twice
    # the duration separately to distinguish integration error from grid bias drift.
    hot = next(s for s in conditions if s["name"]=="320 V, corner +1")
    for kind in ("original","scaled_reference","buffer_gain"):
        tasks.extend((tuple(models),hot,kind,cycles,steps,gain) for cycles,steps in ((48,384),(96,192)))
    signature = sha256(Path(__file__).read_bytes()).hexdigest()
    cache.mkdir(parents=True,exist_ok=True)
    results = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        work = {}
        for job in tasks:
            key = sha256(json.dumps([signature,job],sort_keys=True).encode()).hexdigest()
            file = cache/(key+".json")
            if file.is_file():
                results.append(json.loads(file.read_bytes()))
            else:
                work[pool.submit(run,job)] = file
        for future in as_completed(work):
            result = future.result()
            temp = work[future].with_suffix(".tmp")
            temp.write_text(json.dumps(result, allow_nan=False))
            temp.replace(work[future])
            results.append(result)
            print(result["source"],result["kind"],result["cycles"],result["steps_per_cycle"],flush=True)

    lookup = {(r["source"],r["kind"],r["cycles"],r["steps_per_cycle"]):r for r in results}
    for row in results:
        control = lookup[(row["source"],"original",row["cycles"],row["steps_per_cycle"])]
        errors = {}
        for name,wave in row["wave"].items():
            if name=="split":
                continue
            difference = np.asarray(wave)-np.asarray(control["wave"][name])
            errors[name] = dict(max_abs=float(max(abs(difference))), rms=float(np.sqrt(np.mean(difference**2))))
        row["difference_from_matched_original"] = errors
        if row["source"] in ("300 V, corner -1", "320 V, corner +1") and row["kind"] == "buffer_gain":
            # A single phase offset is applied to every node. V4 grid 1
            # selects it. This distinguishes a common transport delay from
            # shape differences without retiming the dry and spring paths separately.
            reference_grid = np.asarray(control["wave"]["pi_g1"])
            candidate_grid = np.asarray(row["wave"]["pi_g1"])
            count = len(reference_grid)
            offsets = range(1-count//2, count//2+1)
            shift = min(offsets, key=lambda i: np.mean((np.roll(candidate_grid, i)-reference_grid)**2))
            residuals = {}
            for name in ("pi_g1","v4_differential","speaker","send_in","coil_A"):
                target = np.asarray(control["wave"][name])
                delta = np.roll(row["wave"][name], shift)-target
                residuals[name] = dict(max_abs=float(max(abs(delta))),
                    rms_percent_of_reference_AC=float(100*np.sqrt(np.mean(delta**2))/np.std(target)))
            row["common_alignment"] = dict(reference_node="pi_g1",
                candidate_shift_us=1e6*shift/(count*clip["source"]["hz"]), residuals=residuals)
    for row in results:
        del row["wave"]
    results.sort(key=lambda r:(r["source"],r["cycles"],r["steps_per_cycle"],r["kind"]))
    receipt = dict(checkpoint="CB-443",hardware_verified=False,
                   source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                                  [Path(__file__),Path(__file__).with_name("check_loaded_return_mix.py"),*[SIM/n for n in RECEIPTS]]},
                   accepted_198V_rated_reference=reference,rated_mains_V=rated["mains_V"],rated_low_to_JR1_gain=gain,
                   split_divisor=SCALE,front_gain_from_buffer=gain/SCALE,spring_send_R_upper_ohm=22500,
                   spring_send_C_F=1.2e-6,wet_mix_R_ohm=12e6,balance_R_ohm=1/(1/1e6-1/12e6),
                   ideal_post_gain=SCALE,series_output_R_ohm=1/(1/100000+1/1e6+1/10e6),
                   clipped_sources=ranges,clean_windows=window["strong_sines"],rows=results,
                   scope="CB-363 supplies the clean reference at matched 25 W and 198 V. CB-217 supplies signed "
                         "clipped voltages. These are imposed on the downstream CB-196 fixed-rail circuit driven "
                         "into the active dry/spring network and loaded V4/EL34 stage. The actual 25 W dynamic supply "
                         "is only in the original rated receipt. The tank pickup is an independent voltage, without "
                         "acoustic spring transfer. Relocated gain elements have infinite bandwidth, linear swing and "
                         "no rail limit. Headroom values at post are source-side, before the series resistor; at v4_drive "
                         "they are on the C19 input side. V4 grid DC bias is included separately. No pass limit for "
                         "signed clipping error and no physical validation. No effects-loop movement or CAD changes.")
    output = SIM/"return-gain-distribution.json"
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps(receipt,indent=1,allow_nan=False)+"\n")
    temp.replace(output)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=2)
    parser.add_argument("--cache",type=Path,required=True)
    args = parser.parse_args()
    main(args.models,args.cache)
