"""Rebuild the limiting control-supply cases and retain both regulator load corners."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import check_return_raw_clock as raw
import check_return_wire_feed as wire
import trench_bridge_feed as bridge

RESULTS = wire.RESULTS


def read(name):
    return json.loads((RESULTS / name).read_bytes())


def replay(request):
    group, index = request
    captured = {}
    original = bridge.test_case

    def capture(*args, **kwargs):
        row = original(*args, **kwargs)
        captured["corners"] = row["feed_inputs"].copy()
        return row

    with patch.object(bridge, "test_case", capture):
        if group == "playing":
            prior = read("return-wire-feed.json")["rows"][index]
            run = wire.run_case(index, prior["integration"])
        else:
            prior = read("return-raw-clock.json")["rows"]["empty"][index]
            loads = read("return-clock-power.json")["rows"]["empty"][index]
            control = read("return-hold-charger.json")["groups"]["running"][index]
            run = raw.solve(("empty", index, prior["integration"], loads, control))
    assert run["deck_sha256"] == prior["deck_sha256"]
    assert abs(run["U4_min_V"]-prior["U4_min_V"]) < 1e-5
    assert all(abs(run["junction_C"][k]-v) < 1e-5 for k,v in prior["junction_C"].items())
    assert len(captured["corners"]) == 2
    return dict(group=group,index=index,deck_sha256=run["deck_sha256"],
                positive_min_V=run["positive_range_V"][0], **captured)


def main():
    groups = {"playing":read("return-wire-feed.json")["rows"],
              "empty":read("return-raw-clock.json")["rows"]["empty"]}
    jobs = []
    for name, rows in groups.items():
        indices = {min(rows, key=lambda r:r["U4_min_V"])["index"]}
        indices.update(max(rows,key=lambda r:r["junction_C"][k])["index"] for k in rows[0]["junction_C"])
        jobs.extend((name, index) for index in sorted(indices))
    with ProcessPoolExecutor(max_workers=3) as pool:
        runs = list(pool.map(replay, jobs))
    files = [Path(__file__),Path(wire.__file__),Path(raw.__file__),Path(bridge.__file__),
             *(RESULTS/f for f in ("return-wire-feed.json","return-raw-clock.json",
                                   "return-clock-power.json","return-hold-charger.json"))]
    data = dict(checkpoint="CB-485", hardware_verified=False, runs=runs,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files})
    (RESULTS/"control-feed-replays.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
    print(f"{len(runs)} limiting steady supply decks reproduced")


if __name__ == "__main__":
    main()
