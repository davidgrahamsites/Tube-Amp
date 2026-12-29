"""CB-432. Move the timing supply off the two cascaded control regulators."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from check_return_clock_power import RESULTS, RUN_A
from check_return_hold_charger import UNHELD_SENSE_A
from check_return_mode_feed import trial_manifest
from check_return_protection_feed import summarize
from check_return_protection_margin import revised
import screen_envelope

FEED_OHM = 5100.


def solve(job):
    group, i, method, base, ref = job
    ceiling = base["raw_ceiling_V"]
    timer_A = RUN_A if group == "playing" else ceiling / (FEED_OHM * .99)
    charger_A = base["raw_charger_A"]
    case = trial_manifest()[3]["mode_load"][i]
    original = screen_envelope.spice.load
    errors = []
    for precision in ("reltol=1e-7 abstol=1e-11 vntol=1e-8", "reltol=1e-8 abstol=1e-12 vntol=1e-9",
                      "reltol=1e-9 abstol=1e-13 vntol=1e-10"):
        def integrate(deck):
            tight = "reltol=1e-9 abstol=1e-13 vntol=1e-10"
            assert deck.count(tight) == 1
            return original(deck.replace(tight, precision))
        try:
            with patch.object(screen_envelope.spice, "load", integrate):
                row = revised(case, ref["audio_A"], .120, method, held_A=UNHELD_SENSE_A,
                              raw_positive_A=charger_A+timer_A)
        except AssertionError as e:
            if "Timestep too small" not in str(e):
                raise
            errors.append(precision + " transient stopped early")
            continue
        assert row["positive_range_V"][1] < ceiling
        assert abs(row["load_A"]["IP"] - ref["load_A"]["IP"] - timer_A - charger_A + .010) < 1e-6
        if group == "playing" and method == base["integration"]:
            # Input power routing changes U4 and U5 demand. The raw rectifier
            # still supplies the same total positive current in normal use.
            assert abs(row["positive_range_V"][0]-base["positive_range_V"][0]) < .005
        return dict(row,index=i,raw_ceiling_V=ceiling,timer_raw_A=timer_A,
                    held_charger_raw_A=charger_A,earlier_attempts=errors)
    raise RuntimeError((group,i,errors))


def main(sheet):
    timing = RESULTS/"return-clock-power.json"
    prior = json.loads(timing.read_text())
    controls = json.loads((RESULTS/"return-hold-charger.json").read_text())["groups"]["running"]
    groups = {g:[None]*len(v) for g,v in prior["rows"].items() if g in ("playing","empty")}
    with ProcessPoolExecutor(max_workers=6, max_tasks_per_child=1) as pool:
        jobs = {pool.submit(solve,(g,i,"gear",r,controls[i])):(g,i) for g in groups
                for i,r in enumerate(prior["rows"][g])}
        for n,f in enumerate(as_completed(jobs),1):
            g,i = jobs[f]
            groups[g][i] = f.result()
            if n % 18 == 0: print(f"{n}/{len(jobs)} supply cases",flush=True)
        cross = []
        for g,rows in groups.items():
            indices = {min(range(len(rows)),key=lambda i:rows[i][k]) for k in ("U4_min_V","U5_min_V")}
            indices.add(max(range(len(rows)),key=lambda i:max(rows[i]["junction_C"].values())))
            checks = [(i,pool.submit(solve,(g,i,"trap_half",prior["rows"][g][i],controls[i]))) for i in sorted(indices)]
            for i,job in checks:
                row=job.result()
                assert row["checks"]==rows[i]["checks"]
                assert max(abs(row[k]-rows[i][k]) for k in ("U4_min_V","U5_min_V")) < .005
                assert max(abs(v-rows[i]["junction_C"][k]) for k,v in row["junction_C"].items()) < .01
                cross.append(dict(group=g,index=i,row=row))
    sources = [timing,Path(__file__),sheet]
    out = dict(checkpoint="CB-432", hardware_verified=False,
               sources_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
               regulator="TPS7B8133-Q1", datasheet="https://www.ti.com/lit/ds/symlink/tps7b81-q1.pdf",
               feed_ohm=FEED_OHM, tolerance=.01, steady_input_floor_V=16-RUN_A*FEED_OHM*1.01,
               global_empty_limit_A=27/(FEED_OHM*.99), steady_input_ceiling_V=27,
               feed_short_W=27**2/(FEED_OHM*.99),
               groups={g:summarize(rows) for g,rows in groups.items()}, rows=groups, integration_checks=cross,
               scope="Same loads, REFRESH, worst active timing allowance, both gate converters and pinned held-rail tests as the U5 trial. Resistor after the board-side raw rail and before all timing-branch input bypass. No native schematic edits or physical verification.")
    (RESULTS/"return-raw-clock.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(out["groups"],flush=True)


if __name__ == "__main__":
    args=ArgumentParser(description=__doc__)
    args.add_argument("datasheet",type=Path)
    main(args.parse_args().datasheet)
