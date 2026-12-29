"""CB-470. Complete the 96 ms no-pedal test using the full native signal path."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import check_normalled_return_gain as study

SIM = study.SIM
OPTIONS = "method=gear maxord=2 trtol=15 chgtol=2e-13"
CASES = (("clean", "loaded"), ("dirty", "empty"), ("dirty", "loaded"))
NODES = ("external_send", "jack_tip", "low", "fx_return", "mix_out", "speaker")


def db(first, second):
    return {node: 20 * math.log10(first[node]["fundamental_Vpk"] / second[node]["fundamental_Vpk"])
            for node in NODES}


def case(files, xml, setting, channel, monitor, steps, cache):
    original = study.coupled(files, xml, channel, monitor == "loaded", setting, 1)
    option_line = ".options method=trap maxord=2"
    deck = study.change(original, option_line, ".options " + OPTIONS)
    base_hash = study.fixture_hash(original)
    solver_hash = study.fixture_hash(deck)
    cache_name = f"{solver_hash}-{steps}.json"
    cached = cache / cache_name if cache else None
    if cached and cached.exists():
        row = json.loads(cached.read_text())
        if (row["fixture_sha256"], row["solver_deck_sha256"], row["steps"], row["name"][:2],
            row["knobs"]) != (base_hash, solver_hash, steps, [channel, monitor], OPTIONS):
            raise ValueError("Stale run record for " + cache_name)
    else:
        print(f"Full {channel} channel, SEND {monitor}, {steps} steps per cycle", flush=True)
        row = dict(name=[channel, monitor], steps=steps, knobs=OPTIONS,
                   fixture_sha256=base_hash, solver_deck_sha256=solver_hash,
                   nodes=study.sample(deck, steps, 96))
        if cached:
            cached.write_text(json.dumps(row, allow_nan=False) + "\n")
    if set(row["nodes"]) != {*study.NODES, "clean_out", "dirty_out"}:
        raise ValueError("Missing measured nodes")
    for point in row["nodes"].values():
        if not math.isfinite(point["fundamental_Vpk"]) or point["fundamental_Vpk"] < 0:
            raise ValueError("Invalid tone amplitude")
    return {k: row[k] for k in ("fixture_sha256", "solver_deck_sha256", "steps", "nodes")} | {
        "channel": channel, "J3_monitor": monitor == "loaded"}


def run(files, cache):
    base_path = SIM / "normalled-return-gain.json"
    base = json.loads(base_path.read_text())
    failed = dict(channel="dirty", volume_fraction=1, J3_monitor=True, return_design="bridge_21dB")
    if (base["intended_cases"], base["completed_cases"], base["unfinished_cases"]) != (18, 17, [failed]):
        raise ValueError("Review the original matrix before appending a recovery run")
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as directory:
        xml = Path(directory) / "main.xml"
        subprocess.run([study.loop.CLI, "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", str(xml), str(study.BOARD)], check=True, capture_output=True)
        settings = base["settings"]["bridge_21dB"]
        rows = [case(files, xml, settings, ch, mon, 192, cache) for ch, mon in CASES]
        fine = case(files, xml, settings, "dirty", "loaded", 384, cache)
    known = {}
    for row in rows[:2]:
        ref, = [r for r in base["runs"] if r["channel"] == row["channel"] and
                r["J3_monitor"] == row["J3_monitor"] and r["volume_fraction"] == 1 and
                r["return_design"] == "bridge_21dB"]
        if ref["deck_sha256"] != row["fixture_sha256"]:
            raise ValueError("Control electrical networks differ")
        changes = db(row["nodes"], ref["nodes"])
        if max(abs(v) for v in changes.values()) > 0.01:
            raise ValueError("Numerical control differs by more than 0.01 dB")
        known[row["channel"]] = changes
    missing = rows[-1]
    limits = SIM / "normalled-return-solver-limits.json"
    if json.loads(limits.read_text())["nominal_deck_sha256"] != missing["fixture_sha256"]:
        raise ValueError("Unfinished case does not match the new full-circuit run")
    fine_delta = db(fine["nodes"], missing["nodes"])
    if max(abs(level) for level in fine_delta.values()) > 0.01:
        raise ValueError("Half-step comparison differs by more than 0.01 dB")
    replay = SIM / "normalled-bridge-replay.json"
    old = next(r for r in json.loads(replay.read_text())["rows"] if r["channel"]=="dirty" and r["J3_monitor"])
    replay_delta = {n:20*math.log10(missing["nodes"][n]["fundamental_Vpk"] /
                                   old["receiver"][n]["fundamental_Vpk"]) for n in ("fx_return","speaker")}
    return dict(checkpoint="CB-470", hardware_verified=False, original_count=17, completed_cases=18,
                intended_cases=18, input_mVpk=100, tone_Hz=1000, temperature_C=85, end_s=.096,
                endpoint_check="Each sample() run rejected a final saved time below 0.096 s minus 1 ns.",
                measurement_window_s=[.086,.096], numerical_options=OPTIONS,
                physical_scope="Native fixed supplies, preamps, monitored or empty SEND, empty RETURN, filter, "
                "averaged bridge, linear transformer, loaded tube mixer, EL34 pair and 8 ohm resistor; full volume.",
                controls_difference_from_original_dB=known, runs=rows,
                drive_loaded_minus_empty_dB=db(missing["nodes"],rows[1]["nodes"]),
                full_minus_prior_periodic_replay_dB=replay_delta, smaller_step=fine,
                smaller_step_minus_main_dB=fine_delta,
                input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                    [base_path, limits, replay, study.BOARD, Path(study.__file__), Path(study.sp.lib._name), *map(Path,files)]})


def plot(result):
    import matplotlib.pyplot as plt
    plt.rcParams.update({"svg.fonttype":"none", "svg.hashsalt":"renegade-monitor-comparison"})
    points = ("external_send", "jack_tip", "fx_return", "speaker")
    values = result["drive_loaded_minus_empty_dB"]
    fig, ax = plt.subplots(figsize=(8,3.3),layout="constrained")
    ax.barh(range(4),[values[n] for n in points],color=["#25766a","#718594","#718594","#718594"])
    ax.set_yticks(range(4),["SEND jack","RETURN contact","Tube mixer (JR1)","8 Ω speaker load"])
    ax.invert_yaxis()
    ax.set_xlim(-.105,.02)
    ax.axvline(0,color="#33434b",lw=1)
    for y,n in enumerate(points):
        label = "within 0.00001 dB" if abs(values[n]) < 1e-5 else f"{values[n]:.4f} dB"
        ax.text(-.098 if y==0 else -.005,y+.27,label,fontsize=9,ha="left" if y==0 else "right")
    ax.set_xlabel("Change when the 10 kΩ recorder and 2 nF cable are connected (dB)")
    ax.set_title("Drive channel at full volume, 1 kHz",loc="left")
    ax.spines[["top","right","left"]].set_visible(False)
    fig.savefig(SIM/"normalled-return-completion.svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=3,help="SiC JFET, US1G and TLV9152 vendor models used at CB-458")
    parser.add_argument("--cache",type=Path)
    args=parser.parse_args()
    result=run(args.models,args.cache)
    (SIM/"normalled-return-completion.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    plot(result)
    print("18 complete circuit configurations, including the 96 ms drive-channel case.")
