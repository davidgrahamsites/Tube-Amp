"""Compare equal and unequal AC series losses in two saved T05 filter examples."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path


HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
REV = ROOT / "engineering/whole-amp/revision-b"
OUTPUT = HERE.parents[1] / "evidence/rosenberg-filter.json"
MODEL = REV / "return-ripple/network.py"
LOAD = REV / "return-ripple/evidence/load.json"
FITS = REV / "evidence/choke-fitted.json"
PAIRS = REV / "carrier-match/evidence/pairing.json"
CASE = "1000-0.7-0-20000-2400"
FREQUENCY = 376000
ORDERS = (1, 3, 5, 7, 9)
ADDED_MOHM = ((0, 0), (10, 10), (10, 0), (0, 10))


def model():
    """Load only the existing two-leg solver. Leave the import search path alone."""
    spec = importlib.util.spec_from_file_location("t05_ripple_network", MODEL)
    net = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(net)
    return net


def inputs(net):
    load, fits, pairs = (json.loads(p.read_bytes()) for p in (LOAD, FITS, PAIRS))
    assert all(not doc["hardware_verified"] and not doc["release"] for doc in (load, fits, pairs))
    entry, = (r for r in fits["cases"] if r["case"] == CASE)
    q = entry["request"]
    assert (q["part"], q["low"], q["pf"], q["L_uH"], q["C_nF"]) == ("744325650", 0.7, 1000, 6.487, 679.32)
    w = entry["fit"]["winding"]
    wire = net.Winding(w["Rlowcopper"], w["Rhighcopper"], w["Lleak"], q["pf"])
    points = {row["hz"]: row for row in load["samples"] if row["hz"] in {FREQUENCY*k for k in ORDERS}}
    assert len(points) == len(ORDERS)
    x2 = pairs["choices"]["X2"]
    assert x2["parts"] == [6.37, 6.63, 693.6, 666.4]
    return q, wire, points, x2


def compare(net, q, wire, points, label, parts, reference=None):
    lp, ln, cp, cn = parts
    rows = []
    for rp, rn in ADDED_MOHM:
        p, n = (net.Leg(l*1e-6, c*1e-9, q["choke_ohm"] + extra/1000, q["switch_ohm"])
                for l, c, extra in ((lp, cp, rp), (ln, cn, rn)))
        s = net.spectrum(FREQUENCY, ORDERS, p, n, wire, points)
        # The archived X2 reference stores a signed peak phasor. Compare that harmonic only.
        if reference is not None and (rp, rn) == (0, 0):
            h = net.harmonic(FREQUENCY, p, n, wire, points[FREQUENCY])
            v = 1000 * net.source(FREQUENCY, 1) * h["winding"]
            assert abs(v - complex(*reference)) < 1e-10
        loss = sum(r*i*i for r, i in zip((p.choke, n.choke), s["choke_Arms"]))
        assert math.isclose(loss*1000, s["choke_mW"], rel_tol=1e-12)
        rows.append(dict(added_mohm_P_N=[rp, rn],
                         winding_mV_RMS=round(1000*s["winding_Vrms"], 9),
                         choke_pair_mW=round(s["choke_mW"], 9)))
    assert rows[1]["choke_pair_mW"] > rows[0]["choke_pair_mW"]
    return dict(id=label, L_uH_P_N=[lp, ln], C_nF_P_N=[cp, cn], cases=rows)


def calculate():
    net = model()
    q, wire, points, x2 = inputs(net)
    aligned = compare(net, q, wire, points, "aligned", [q["L_uH"]]*2 + [q["C_nF"]]*2)
    crossed = compare(net, q, wire, points, "X2", x2["parts"], x2["hot_1000pF_0p7ohm_376kHz_signed_mVpk"])
    a, b, c, d = (r["winding_mV_RMS"] for r in aligned["cases"])
    assert a == b == 0 and c == d and 0.210 < c < 0.211
    a, b, c, d = (r["winding_mV_RMS"] for r in crossed["cases"])
    assert d < a < b < c
    return dict(
        motivation={"video_id": "Ds4NIU65NHc", "manifest": "sources/rosenberg/manifest.json"},
        source_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in (HERE, MODEL, LOAD, FITS, PAIRS)},
        source_case=CASE, choke_part=q["part"], rail_V=net.RAIL, duty_fraction=0.5,
        drive="Both bridge outputs switch together at idle.",
        edge_ns=net.EDGE*1e9, carrier_Hz=FREQUENCY, odd_orders=list(ORDERS),
        hot_choke_ohm=q["choke_ohm"], switch_ohm=q["switch_ohm"],
        winding=dict(hot_low_ohm=wire.low, hot_high_ohm=wire.high, leakage_H=wire.leakage,
                     shunt_pF=wire.pF, magnetizing_H=net.LMAG, turns_ratio=net.TURNS),
        assumption="Add a hypothetical 10 mΩ per selected choke at each of five frequencies. "
                   "Hold inductance, capacitance, winding load, switch resistance and drive fixed.",
        scope="The pair loss covers the modeled series resistances of the two chokes only. "
              "This comparison cannot establish magnetic loss, temperature, audible noise or an acceptance limit.",
        hardware_verified=False, release=False, cases=8, comparisons=[aligned, crossed])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare with the saved receipt without writing.")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use normal Python mode so the electrical checks run.")
    result = calculate()
    assert sum(len(row["cases"]) for row in result["comparisons"]) == result["cases"]
    if args.check:
        if json.loads(OUTPUT.read_bytes()) != result:
            raise SystemExit("The saved filter comparison differs from the current sources or results.")
    else:
        OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{'Checked' if args.check else 'Saved'} 8 filter cases. No hardware verification.")


if __name__ == "__main__":
    main()
