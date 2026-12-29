"""Check the loaded T05-K audio response against two explicit references."""
from hashlib import sha256
import json
from math import log10
from pathlib import Path

DATA = Path(__file__).resolve().parents[2]/"playing-level/evidence"
E = Path(__file__).resolve().parent/"evidence"


def db(value, reference):
    return 20*log10(value/reference)


def summarize():
    original = json.loads((DATA/"original.json").read_text())
    assert len(original["Hz"]) == 1399 and (original["Hz"][0],original["Hz"][-1]) == (20,20000)
    ref = {(r["presence_ohm"],r["state"]):r for r in original["rows"]}
    assert len(ref) == 6
    trials = []
    for bank,file in ((783,"tone"),(781,"adjust"),(780,"limit")):
        data = json.loads((DATA/(file+".json")).read_text())
        assert len(data["rows"]) == 30 and data["points_Hz"] == [80,1000,5000,10000,20000]
        pairs = []
        for r in data["rows"]:
            key = (r["presence_ohm"],r["state"])
            k = r["at_points"]["fx_return"]
            prev = ref[key]["at_points"]["fx_return"]
            assert all(abs(db(a,b)-change)<1e-9 for a,b,change in zip(k,prev,r["delta_dB"]["fx_return"],strict=True))
            pairs.append((db(k[-1],prev[-1]),db(k[-1],k[1]),r["delta_deg"][-1]))
            assert abs(r["worst"]["20000"]["dB"]) < 0.5
            if key == (12500,"active") and r["case"] == "nominal":
                example = dict(k_1k=k[1], k_20k=k[-1], previous_20k=prev[-1],
                               vs_previous_db=pairs[-1][0], vs_1k_db=pairs[-1][1],
                               phase_vs_previous_deg=pairs[-1][2])
        bounds = [[min(col),max(col)] for col in zip(*pairs)]
        trials.append(dict(pF=bank, cases=len(pairs), vs_previous_db=bounds[0],
                           vs_1k_db=bounds[1], phase_vs_previous_deg=bounds[2],
                           worst_80Hz_to_20kHz=max((r["worst"]["20000"] for r in data["rows"]), key=lambda a:abs(a["dB"])),
                           nominal_example=example))
    inputs = {n:sha256((DATA/n).read_bytes()).hexdigest() for n in
              ("tone.json","adjust.json","limit.json","original.json")}
    return dict(references=inputs, samples_per_curve=1399, trials=trials)


if __name__ == "__main__":
    print(json.dumps(summarize(), indent=2, allow_nan=False))
