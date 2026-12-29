"""Find the U4 feed resistance window and check candidate tolerances and fault stress."""
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import protected_input_short
from check_board_feed_split import fault_cases, summarize
from check_return_driver_feed import FEED_LIMITS
from check_return_mode_feed import trial_manifest
from check_return_protection_margin import U4_SINK_K_W
from loaded_bridge_feed import ACTUAL
from logic_heatsink import JC
from replay_control_feed import RESULTS, read
from split_regulator_sinks import evaluate as junctions

BASE = 7.2
TOL = dict(FEED_LIMITS)[BASE]
OLD_LOW, OLD_HIGH = BASE*(1-TOL), BASE*(1+TOL)
THETA = {"U4": U4_SINK_K_W + JC["U4"] + 1 - .25, "U5":.5, "U6":.5, "U7":.5}
# Each row contains resistance, initial tolerance, test TCR in ppm/K, relative and absolute life allowances.
FAMILIES = {
    "Yageo MFR3WS 3.3": (3.3,.01,100,.015,.05),
    "VO MF2WS 3.6": (3.6,.01,300,.015,.05),
    "VO SQP 3.6": (3.6,.05,300,.05,.05),
}


def wire_resistance():
    data = json.loads(ACTUAL.read_bytes())
    return .01724*(1+.00393*80)*data["feed_pair_length_mm"]/(70*data["feed_pair_width_mm"])


def analyze_feeds():
    groups = {"playing":read("return-wire-feed.json")["rows"],
              "empty":read("return-raw-clock.json")["rows"]["empty"]}
    manifest = trial_manifest()[3]["mode_load"]
    trace = wire_resistance()
    records = []
    for name, cases in groups.items():
        assert len(cases) == len(manifest) == 72
        for index,(case,scenario) in enumerate(zip(cases,manifest,strict=True)):
            assert case["index"] == index and case["passed"]
            wiring = scenario[0][3]
            series = wiring.get("series_ohm",.24)
            overhead = series*wiring.get("iq_A",.0034)
            vmin = case["U4_min_V"]
            amps = (case["positive_range_V"][0]-overhead-vmin)/(OLD_HIGH+trace+series)
            assert amps > 0
            upper = OLD_HIGH + (vmin-13)/amps
            lower = max(OLD_LOW-(97-t)/(THETA[k]*amps**2) for k,t in case["junction_C"].items())
            records.append(dict(group=name,index=index,positive_min_V=case["positive_range_V"][0],
                                original_input_V=vmin, original_junction_C=case["junction_C"],
                                feed_current_upper_A=amps,series_ohm=series,quiescent_drop_V=overhead,
                                min_pair_from_heat_ohm=lower,max_pair_from_input_ohm=upper))
    return records


def supply_corner(row,low,high):
    amps = row["feed_current_upper_A"]
    # Each IC keeps its original upper temperature if the new resistance reduces U4 heat.
    added_W = max(0.,OLD_LOW-low)*amps**2
    temps = {k:v+THETA[k]*added_W for k,v in row["original_junction_C"].items()}
    return row["original_input_V"] - amps*(high-OLD_HIGH), temps


def check_limits(rows,low,high):
    results = [supply_corner(row,low,high) for row in rows]
    return dict(cases=len(rows), passed=sum(v>=13 and max(temp.values())<=97 for v,temp in results),
                min_U4_V=min(v for v,_ in results),
                junction_upper_C={k:max(t[k] for _,t in results) for k in THETA},
                max_continuous_one_resistor_W=max(row["feed_current_upper_A"]**2*(high/2) for row in rows))


def validate(rows,replays):
    index = {(r["group"],r["index"]):r for r in rows}
    for replay in replays:
        row = index[replay["group"],replay["index"]]
        assert abs(max(c["U4_input_A"] for c in replay["corners"])-row["feed_current_upper_A"]) < 1e-9
        for low,high in [(OLD_LOW,OLD_HIGH),(6.,7.5884),(6.45,7.03),(6.7,7.9)]:
            lower_voltage, upper_temp = supply_corner(row,low,high)
            observed = []
            for c in replay["corners"]:
                amps = c["U4_input_A"]
                voltage = replay["positive_min_V"]-row["quiescent_drop_V"]-amps*(high+wire_resistance()+row["series_ohm"])
                watts = c["base_watts"].copy()
                watts["U4"] -= amps**2*(low-BASE*(1-c["tolerance"]))
                temps = junctions(watts,70,U4_SINK_K_W,2.9,1,.5)
                for ref in ("U4","U7"):
                    temps[ref] -= .25*watts[ref]
                observed.append((voltage,temps))
            assert abs(min(v for v,_ in observed)-lower_voltage)<1e-5
            for k,upper in upper_temp.items():
                exact = max(t[k] for _,t in observed)
                assert exact<=upper+1e-5
                if low<=OLD_LOW: assert abs(exact-upper)<1e-5


def evaluate_family(spec, rows, allow_low, allow_high):
    ohms,tol,ppm,life,absolute = spec
    choices = []
    for delta in (0,45,100):
        thermal = delta*ppm*1e-6
        for aged in (False,True):
            frac = life if aged else 0
            offset = absolute if aged else 0
            low = (ohms*(1-tol)*(1-frac)-offset)*(1-thermal)
            high = (ohms*(1+tol)*(1+frac)+offset)*(1+thermal)
            choices.append(dict(rise_K=delta,life_test_allowance=aged,
                                installed_pair_ohm=[2*low,2*high],
                                permitted_room_pair_ohm=[(allow_low/(1-thermal)+2*offset)/(1-frac),
                                                        (allow_high/(1+thermal)-2*offset)/(1+frac)],
                                **check_limits(rows,2*low,2*high)))
    low,high = [r/2 for r in choices[-1]["installed_pair_ohm"]]
    def installed(value,sign):
        assert value == ohms
        return low if sign==-1 else high
    with patch.object(protected_input_short,"installed",installed):
        faults = fault_cases((ohms,ohms))
    limits = summarize(faults)
    limits["highest_initial_one_resistor_W"] = max(r["initial_feed_A"]**2*max(r["feed_ohm"]) for r in faults)
    return dict(value_ohm=ohms, initial_tolerance=tol, ppm_per_K=ppm, test_life_fraction=life,
                test_life_absolute_ohm=absolute, trials=choices, fault_limits=limits)


def main():
    rows = analyze_feeds()
    replay = read("control-feed-replays.json")["runs"]
    validate(rows,replay)
    lower = max(rows,key=lambda r:r["min_pair_from_heat_ohm"])
    upper = min(rows,key=lambda r:r["max_pair_from_input_ohm"])
    lo,hi = lower["min_pair_from_heat_ohm"],upper["max_pair_from_input_ohm"]
    families = {k:evaluate_family(v,rows,lo,hi) for k,v in FAMILIES.items()}
    paths = [Path(__file__),ACTUAL,*(RESULTS/n for n in ("return-wire-feed.json","return-raw-clock.json","control-feed-replays.json")),
             *(Path(__file__).with_name(n+".py") for n in ("check_board_feed_split","protected_input_short",
                "trench_bridge_feed","check_return_driver_feed","check_return_protection_margin","split_regulator_sinks"))]
    out = dict(checkpoint="CB-485",hardware_verified=False,
               scope="144 steady rectifier/load records. Hold current demands, cooling, protection delays and wiring fixed. Resistance is the sum of the two feeds at actual operating temperature. The empty case bounds charger demand and does not simulate a startup waveform. Equal-nominal pairs; resistance limits and dissipation vary independently. Sustained-short checks reuse CB-483. Life-test changes and temperature are bounding assumptions, not lifetime guarantees.",
               cases=len(rows),source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
               baseline_installed_pair_ohm=[OLD_LOW,OLD_HIGH],allowable_installed_pair_ohm=[lo,hi],
               limiting_heat=lower, limiting_input=upper, limiting_decks_replayed=len(replay), families=families, records=rows)
    (RESULTS/"control-feed-resistance.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print("Installed resistance range",lo,hi)
    for name,f in families.items():
        print(name,[(t["rise_K"],t["life_test_allowance"],t["passed"],round(t["min_U4_V"],4)) for t in f["trials"]])


if __name__ == "__main__":
    main()
