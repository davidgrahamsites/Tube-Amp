"""Test U4 shutdown and fault clearance with the board bypass and two relay drivers."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import check_u4_bus_start as bus
from check_u4_foldback import HERE, MODEL_HASHES, POWER, VENDOR, solve_deck

TI_SHA = "7192f0f1383b70beaa154313ca9d73fad91a855ce4b2f67eb3ccd3414f654b42"
TI_MODEL = Path.home() / ".cache/renegade/ti/TL431-slvm071b.lib"
HIGH = 26.92019737485784
# RA/RB are the low-trip corner, the 22 nF capacitor is +5%, and the sensor delay
# is the longest modeled. The TI shunt macromodel represents a nominal device.
CASES = (
    (HIGH, 0.1, .225, 11.4),
    (16.25, 0.1, .225, 11.4),
    (HIGH, 0.1, .095, 11.4),
    (16.25, 22, .225, .25),
    (HIGH, 22, .225, 11.4),
    (HIGH, 47, .225, 11.4),
)


def make_deck(case, ref_type, adi_library, ti_model, repeat_off_ms=0):
    raw, resistance, clear, knee = case
    base, _ = bus.build(("original", raw, 120, knee, .10, .5, 25), adi_library)
    controller = (HERE / "u4-uv-supervisor.cir").read_text().replace("@SENSE_NODE@", "bus")
    if ref_type == "ti":
        begin = controller.index(".subckt TL431X")
        end = controller.index(".ends TL431X", begin) + len(".ends TL431X")
        controller = controller[:begin] + f'.lib "{ti_model}"' + controller[end:]
        line = "XREF kat 0 ref TL431X vref=2.48253 iref=0 vsat=2.0 mode=0"
        assert controller.count(line) == 1
        controller = controller.replace(line, "XREF kat 0 ref TL431")
    for old, new in [
        ("0 0 inp 0 inp temp", "0 0 inp 0 enable temp"),
        ('.lib "', controller + '\n.lib "'),
        (".105 1 .10501 0", f"{clear} 1 {clear + .00001} 0"),
        ("1e-12+10*V(ctl)", f"1e-12+{1 / resistance}*V(ctl)"),
        (".tran 0 .14 0 10u", ".tran 0 .37 0 10u"),
    ]:
        assert base.count(old) == 1, old
        base = base.replace(old, new, 1)
    probes = {
        "before": "FIND V(bus) AT=.049",
        "bus_end": "FIND V(bus) AT=.369",
        "enable_end": "FIND V(enable) AT=.369",
        "latch_end": "FIND V(mlat) AT=.369",
        "latch_before_clear": f"FIND V(mlat) AT={clear - .0001}",
        "latched_time_s": "INTEG if(V(mlat)>.5,1,0) FROM=0 TO=.369",
        "energy_before_clear": f"INTEG {POWER} FROM=.05 TO={clear}",
        "power_after": f"AVG {POWER} FROM=.345 TO=.365",
        "fuse1": "MAX V(s1lat)",
        "fuse2": "MAX V(s2lat)",
        "U4_floor": "MIN V(inp) FROM=.035 TO=.049",
        "clamp_V": "MAX V(sense)",
    }
    if repeat_off_ms:
        # Repeat individually short faults with the supply energized. The clear time
        # is the first removal, in seconds. Reapply until the 345 ms observation.
        start = 0.05
        on = clear - start
        points = ["0 0"]
        while start < .345:
            stop = min(start + on, .345)
            points.extend((f"{start:.8f} 0", f"{start+.00001:.8f} 1",
                           f"{stop:.8f} 1", f"{stop+.00001:.8f} 0"))
            start = stop + repeat_off_ms / 1000
        old_line = next(x for x in base.splitlines() if x.startswith("Vfault ctl 0"))
        base = base.replace(old_line, "Vfault ctl 0 PWL(" + " ".join(points) + ")")
        probes.update(
            mean_fault_W=f"AVG {POWER} FROM=.05 TO=.345",
            min_recovered_bus="MIN V(bus) FROM=.363 TO=.369",
            mean_package_W=f"AVG ({POWER}-V(inp)*.02117*limit(V(res)/11.4,0,1)) FROM=.05 TO=.345",
        )
    base = base[:base.rindex(".end")] + ".save V(mlat) V(enable) V(sense)\n"
    return base + "".join(f".meas tran {k} {v}\n" for k, v in probes.items()) + ".end\n", probes


def simulate(case, args):
    raw, resistance, clear, knee, repeat_off_ms = case
    case = (raw, resistance, clear, knee)
    deck, probes = make_deck(case, args.reference, args.library, args.ti_model, repeat_off_ms)
    keys = ("raw_V", "short_ohm", "clear_s", "guard_knee_V")
    row = dict(zip(keys, case), reference=args.reference, deck_sha256=sha256(deck.encode()).hexdigest())
    if repeat_off_ms:
        row.update(repeat_off_ms=repeat_off_ms)
    return solve_deck(deck, probes, args.executable, row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", choices=("behavioral", "ti"), required=True)
    parser.add_argument("--library", type=Path, default=VENDOR)
    parser.add_argument("--ti-model", type=Path, default=TI_MODEL)
    parser.add_argument("--executable", default="/Applications/LTspice.app/Contents/MacOS/LTspice")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", choices=("single", "repeated"), default="single")
    args = parser.parse_args()
    jobs = [(*case, 0) for case in CASES]
    if args.suite == "repeated":
        jobs = [(HIGH, .1, .05 + on_ms / 1000, 11.4, off_ms)
                for on_ms in (45, 85) for off_ms in (5, 12, 25)]
    assert sha256((args.library / "LT3086.sub").read_bytes()).hexdigest() == MODEL_HASHES["LT3086.sub"]
    if args.reference == "ti":
        assert sha256(args.ti_model.read_bytes()).hexdigest() == TI_SHA
    with ThreadPoolExecutor(args.workers) as pool, args.output.open("w", buffering=1) as out:
        for row in pool.map(lambda case: simulate(case, args), jobs):
            print(json.dumps(row), file=out)
