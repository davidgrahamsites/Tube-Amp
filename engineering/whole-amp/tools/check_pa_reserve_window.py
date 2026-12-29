"""Exercise the effects-return inputs with the smaller negative rail from CB-372."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch

AMP = Path(__file__).resolve().parents[1]
SIM = AMP / "simulation"
sys.path.insert(0, str(AMP / "three-board-layout/tools"))
import check_pa_tracking_clamp as tracking

original_circuit = tracking.circuit


def reserve_circuit(deck, mode, models, gain, *, source_magnitude, bleed):
    assert mode == "reserve"
    deck = original_circuit(deck, mode, models, gain)
    deck = tracking.pa.replace_line(deck, "Dreserve local_neg neg15 DI_US1G",
                                    "Dreserve local_neg local_source DI_US1G\n"
                                    f"Elocal_source local_source 0 neg15 0 {source_magnitude / 15}")
    return tracking.pa.replace_line(deck, "RBLEED port 0 1meg", f"RBLEED port 0 {bleed}")


def test(job):
    models, source, site, corner, stop = job
    # Use the higher 680 kΩ bleed tolerance for fault motion, as in CB-218.
    factory = partial(reserve_circuit, source_magnitude=source, bleed=680000*1.02)
    with patch.object(tracking, "circuit", factory):
        row = tracking.fault((models, "reserve", site, 8, corner, 130, "at_fault", stop, 4),
                             mute_delay_us=1.369)
    row["source_magnitude_V"] = source
    row["pin_limits_met"] = row["max_pin_upper_excess_V"] <= 0 and row["min_pin_lower_margin_V"] >= 0
    row["quiet_receiver"] = row["receiver_change_V"] <= .700
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic", "us1g", "bav", "pnp"):
        parser.add_argument(name, type=Path)
    models = tuple(vars(parser.parse_args()).values())
    path = SIM / "pa-feed-negative-budget.json"
    budget = json.loads(path.read_text())
    candidate, = [r for r in budget["rows"] if r["each_series_resistor_ohm"] == 680]
    assert candidate["minimum_loaded_positive_pin_V"] > 300
    assert candidate["maximum_negative_magnitude_at_absolute_limit_V"] > 5.7
    jobs = [(models, source, site, corner, 8)
            for source, site, corner in product((4.3, 5.7), ("pin", "pin_both", "pin_to_reserve"), (-1, 1))]
    jobs += [(models, source, "pin_both", 1, 100) for source in (4.3, 5.7)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(test, jobs))
    record = dict(checkpoint="CB-373", hardware_verified=False, layout_adopted=False,
                  effective_capacitance_uF=80, assumed_capacitor_esr_ohm=.3, temperature_C=85,
                  imposed_mute_delay_us=1.369, source_sha256={path.name:sha256(path.read_bytes()).hexdigest()},
                  model_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in models},
                  scope="Candidate local source tracks the auxiliary negative rail proportionally. "
                        "The actual source circuit and insulated tab are unselected. CB-189 supplies "
                        "the 80 µF reserve, 0.3 Ω ESR, and input clamp. The pin-to-reserve test "
                        "imposes zero voltage between the PA supply pins; it has no model of fault energy.",
                  rows=rows)
    (SIM / "pa-reserve-window.json").write_text(json.dumps(record, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
