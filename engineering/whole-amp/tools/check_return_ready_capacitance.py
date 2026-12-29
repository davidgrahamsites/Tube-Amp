"""Replay the CB-415 limiting pedal case with added isolation capacitance."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path

from check_return_pedal_pwm import SIM, STOP_US, change, checked_models, digest, fundamental
from check_return_pedal_pwm import pedal_deck, pwl, simulate, store, switching_leg
from return_pedal_reference import fixture_hash


def run(models, capture, ref, extra_pf):
    deck = pedal_deck(models, 91)
    for suffix, sign in (("p", 1), ("n", -1)):
        node = "src" + suffix
        deck = change(deck, f"E{node} {node} 0 signal 0 {5 * sign}",
                      pwl("V" + node, node, switching_leg(capture["command_samples_V"], sign)))
    for suffix in ("", "B20"):
        gate = f"Vctl13{suffix} cmd13{suffix} island13{suffix}"
        deck = change(deck, gate + " -18",
                      gate + f" -15.75\nRextra415{suffix} plus18{suffix} island13{suffix} 675000")
    # The signed CB-415 deck identified supplier includes by their original paths.
    # Content is checked independently before the pool starts.
    archived = deck
    for current, original in ((models.sic, "renegade-sic.cb296"),
                              (models.diode, "renegade-us1g.cb296"),
                              (models.model, "renegade-tlv9152.cb387")):
        archived = archived.replace(f'.include "{current}"', f'.include "/tmp/{original}"')
    if sha256(archived.encode()).hexdigest() != ref["deck_sha256"]:
        raise ValueError("Control deck differs from CB-415")
    if extra_pf:
        for suffix in ("", "B20"):
            old = f"Cisol13{suffix} island13{suffix} 0 6p"
            deck = change(deck, old, old + f"\nCready429{suffix} island13{suffix} 0 {extra_pf:g}p")
    step = ref["max_step_ns"]
    t, v = simulate(deck, step*1e-9, ("fx_return", "island13", "island13b20"))
    levels = {k:fundamental(t, wave) for k, wave in v.items()}
    if not extra_pf and abs(levels["fx_return"]-ref["receiver_fundamental_Vpk"]) > .001:
        raise ValueError("CB-415 control replay differs by more than 1 mV")
    return dict(added_pF_per_island=extra_pf,total_pF_per_island=6+extra_pf,
                max_step_ns=step, last_time_us=float(t[-1]), fundamental_Vpk=levels,
                content_normalized_sha256=fixture_hash(deck))


def main(args):
    receipt = SIM / "return-pedal-pwm.json"
    trim = SIM / "return-equalizer-trim.json"
    data = json.loads(receipt.read_text())
    models = checked_models(json.loads(trim.read_text()), args.sic, args.diode, args.tlv)
    capture = next(r for r in data["captures"] if r["cap_pF"] == 91)
    controls = [r for r in data["rows"] if r["added_shunt_ohm"] == 675000 and r["cap_pF"] == 91]
    if len(controls) != 2:
        raise ValueError("Expect both original limiting controls")
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, models, capture, ref, cap) for cap in (0, 1.5, 3) for ref in controls]
        for job in as_completed(futures):
            row = job.result()
            rows.append(row)
            print(row["added_pF_per_island"],row["max_step_ns"],row["fundamental_Vpk"]["fx_return"],flush=True)
    checks=[]
    low, high = data["receiver_target_Vpk"]
    for cap in (0, 1.5, 3):
        pair = sorted((r for r in rows if r["added_pF_per_island"] == cap), key=lambda r:r["max_step_ns"])
        peaks = [r["fundamental_Vpk"]["fx_return"] for r in pair]
        checks.append(dict(added_pF_per_island=cap, step_change_V=abs(peaks[0]-peaks[1]),
                           floor_margin_V=peaks[0]-low, both_in_target=all(low<=p<=high for p in peaks),
                           both_finished=all(abs(r["last_time_us"]-STOP_US)<1e-5 for r in pair),
                           within_1mV=abs(peaks[0]-peaks[1]) < .001))
    sources=[Path(__file__), Path(__file__).with_name("check_return_pedal_pwm.py"), trim, receipt,
             args.sic, args.diode, args.tlv, SIM.parent/"aux-supply/results/return-ready-link.json"]
    store(SIM/"return-ready-capacitance.json",dict(checkpoint="CB-429",hardware_verified=False,
        source_sha256={p.name:digest(p) for p in sources},receiver_target_Vpk=[low,high],
        checks=checks,rows=sorted(rows,key=lambda r:(r["added_pF_per_island"],r["max_step_ns"])),
        scope="Two equal capacitive paths to ideal central ground. 6 pF existing per floating source, "
              "with 0, 1.5 or 3 pF added. Actual common-mode coupling, gate supply, digital switching "
              "feedthrough, magnetic losses, hot component leakage and installed capacitance remain open."))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic","diode","tlv"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--workers",type=int,default=3)
    main(parser.parse_args())
