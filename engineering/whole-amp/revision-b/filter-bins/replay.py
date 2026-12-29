"""Load and authenticate solved T05 records. Refuse a missing input. No simulation."""
import argparse
import csv
import hashlib
from html import unescape
from io import StringIO
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

import metrics as met

HERE = Path(__file__).resolve().parent
R = HERE.parent
ROOT = R.parents[2]
sys.path.insert(0, str(R/"signal"))
import bin_snapshot as snap
import carrier_record as carrier


def load(path):
    return json.loads(path.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def csv_text(rows):
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def validate(deck, q, cal, end):
    """Check the exact values on the rebuilt circuits used by the saved measurements."""
    cards = {x.split()[0]:x for x in deck.splitlines() if x.strip()}
    def value(k):
        return float(cards[k].split()[-1])
    sign = 2*q["edge"]-1
    allowance = q["allowance"]
    for leg in "pn":
        met.same(value("Rbridge"+leg), met.LEG)
        met.same(value("Lfilter"+leg), 10e-6*(1+sign*allowance["inductor"]))
        met.same(value("Cfilter"+leg), 680e-9*(1+sign*allowance["capacitor"]))
    met.same(value("Lmag"), .1)
    met.same(value("Lleak"), {0:10.,500:8.661212807,1000:7.799288355}[q["pf"]]*1e-6)
    met.same(value("Eturns"), 250**.5)
    met.same(value("Fload"), value("Eturns"))
    met.same(value("RLOW1"), cal["drifted_leg_ohm" if end else "effective_leg_ohm"])
    assert cards["Rpedal"] == "Rpedal pedal tip 100" and cards["Clead"] == "Clead tip 0 500p"
    assert cards["Csetoff"] == "Csetoff acin eqmid 20p" and value("Rsetoff") == 1e10
    if q["pf"]:
        assert cards["Cport"] == "Cport port 0 %sp" % q["pf"]
    else:
        assert "Cport" not in cards
    for side in ("low", "high"):
        met.same(value("R"+side+"copper"), q[side]*(1+.00393*q["rise"]*end))
    for idx, key in enumerate(("Clpfb","Clpg"), 5):
        met.same(value(key), cal["corner"]["after" if end else "before"][idx])
    if end:
        met.same(value("RLOW2"), cal["rf_ohm"])


def compare_report(chokes):
    """Verify the four rounded lines and original data without coupling to page navigation."""
    prior = load(R/"evidence/choke-check.json")
    html = (R/"filter-loss.html").read_text()
    displayed = [[unescape(x.strip()).replace("−","-") for x in re.findall(r"<td>([^<]*)</td>", tr)]
                 for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)]
    rows = []
    for pair in prior["pairs"]:
        for which in ("before", "after"):
            a = pair[which]
            t = a["record"]
            x, = [r for r in chokes if r["case"]==pair["case"] and r["variant"]==t["variant"]]
            assert t["deck"] == x["transient"] and t["peak_V"] == x["output_Vpk"]
            met.same(t["margin_V"], x["margin_V"])
            met.same(a["nominal"]["peak"]["A"], x["U6_return_A"])
            line = ["%.3f mΩ" % (1000*x["choke_ohm"]), "%.3f V" % x["output_Vpk"],
                    "%+.3f V" % x["margin_V"], "%.3f mA" % (1000*x["U6_return_A"])]
            entry, = [s for s in displayed if s[1:] == line]
            rows.append(entry)
    assert len(rows) == 4
    assert prior["pairs"][0]["before"]["record"] == load(R/"evidence/carrier-load.json")["record"]
    return rows


def inputs():
    paths = [Path(__file__), Path(met.__file__), R/"evidence/choke-check.json",
             R/"evidence/carrier-load.json", R/"evidence/bridge-budget.json", R/"evidence/aux-limits.json",
             R.parent/"simulation/return-mode-current.json", R.parent/"simulation/mable-filter-trial.json",
             R.parent/"simulation/return-filter-parts.json"]
    return dict(files={str(p.relative_to(R.parent)):sha(p.read_bytes()) for p in paths},
                circuit=snap.b.f.dependencies(), cycle=carrier.jobs.params(),
                budget_hash=carrier.sha(Path(carrier.budget.__file__)),
                carrier_hash=carrier.sha(Path(carrier.__file__)))


def solve_forbidden(*args, **kwargs):
    raise RuntimeError("This check accepts saved cases only.")


def records(model):
    if not __debug__ or not sys.dont_write_bytecode or Path.cwd().resolve()!=ROOT:
        raise RuntimeError("Start with python3 -B from the project root. Enable assertions.")
    for required in ("t05-temp", "t05-bridge"):
        if not (model/required).is_dir():
            raise FileNotFoundError(model/required)
    initial = inputs()
    limits = load(R.parent/"simulation/return-filter-parts.json")["target_Vpk"]
    allowance = load(R/"evidence/bridge-budget.json")["available_A"]
    meter = carrier.jobs.Cache(model)
    fixed, chokes, cache_hashes, current_check = [], [], {}, []
    for row in snap.jobs(model, ["screen","fine","audio"]):
        q = row["request"]
        name = snap.identity(row)
        cold, stable, tone = snap.deck(model,row)
        validate(cold,q,row["calibration"],False)
        validate(stable,q,row["calibration"],True)
        assert "Bpedal pedal 0 V=1.35*" in tone
        file = model/"t05-temp"/(row["key"][:32]+".json")
        cache_hashes[name] = sha(file.read_bytes())
        fixed.append(met.fixed(name,row,limits[str(q["hz"])]))
        if (q["hz"],q["steps"]) != (20000,1200):
            continue
        for kind, choke in met.CHOKES.items():
            check = tone
            if kind != "reference":
                for leg in "pn":
                    check = snap.rm.replace(check,"Rbridge"+leg,met.SWITCH+choke)
            data = meter.query(row,kind,read_only=True)
            assert snap.rm.fixture_hash(check)==data["deck"]
            cache_hashes[name+"-"+kind] = snap.digest(data)
            chokes.append(met.resistance(fixed[-1],data,allowance))
            current_check.append(carrier.load_case(data))
    assert len(cache_hashes)==126
    check = carrier.budget_cases(current_check)
    nominal, = [s for s in check["scenarios"] if s["rail_V"]==15 and not s["right_enabled"]
                and s["unmodeled_W"]==0]
    met.same(nominal["peak"]["A"], max(s["U6_return_A"] for s in chokes))
    assert nominal["over"] == sum(s["allowance_left_A"]<0 for s in chokes)
    result = met.summarize(fixed,chokes)
    result["filter_loss_rows"] = compare_report(chokes)
    result["limit_A"] = allowance
    result["cal_target_Vrms"] = snap.rm.TARGET
    result["max_cal_error_Vrms"] = max(abs(x["cal_Vrms"]-snap.rm.TARGET) for x in fixed)
    assert result["max_cal_error_Vrms"] < .00005
    assert initial == inputs()
    result["sources"] = initial
    result["ordered_cache_digest"] = sha(json.dumps(cache_hashes, sort_keys=True).encode())
    result["scope"] = "72 fixed records. Separate meter checks for 18 of them and 36 changed-resistance cases. No hardware assignment."
    result["hardware_verified"] = result["release"] = False
    output = {"cases.csv":csv_text(fixed),"chokes.csv":csv_text(chokes)}
    result["tables"] = {name:sha(value.encode()) for name,value in output.items()}
    output["evidence.json"] = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n"
    return output, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model",type=Path)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    with patch.object(snap.b.f,"simulate",solve_forbidden), patch.object(carrier.jobs,"simulate",solve_forbidden):
        products, summary = records(args.model)
    for name,text in products.items():
        path = HERE/name
        if args.check:
            if path.read_bytes()!=text.encode():
                raise SystemExit("Review changed inputs for "+name)
        else:
            path.write_bytes(text.encode())
    print("Voltage inside:", summary["fixed_inside"], "of", summary["records"],
          "fixed. Failure counts by choke:", {k:len(v) for k,v in summary["voltage_failures"].items()})
    print("Shared failed endpoints:", summary["failed_same_edge"], "Opposite edges:", summary["failed_opposite_edges"])
    print("Four loss-report lines match. Meter repeats: 18. Changed-resistance cases: 36.")
