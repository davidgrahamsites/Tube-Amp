"""Separate fast tracking lag from the steady PA input-clamp voltage during rail loss."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from unittest.mock import patch

from check_pa_reserve_window import SIM, reserve_circuit, tracking


def test_circuit(deck, mode, models, gain, *, lead_pF, divider_scale):
    deck = reserve_circuit(deck, mode, models, gain, source_magnitude=4.3, bleed=680000*1.02)
    if lead_pF:
        # Limit reverse base motion when the positive supply drops rapidly.
        parts = f"Ctrack_lead chiprail8 track_ref {lead_pF}p\nDbase_floor local_neg track_ref DI_BAV199\n"
        deck = tracking.pa.replace_line(deck, ".end", parts + ".end")
    if divider_scale != 1:
        for ref, a, b, r in (("Rtrack1","chiprail8","track_mid",220),
                             ("Rtrack2","track_mid","track_ref",220),
                             ("Rtrack3","track_ref","local_neg",100)):
            deck = tracking.pa.replace_line(deck,f"{ref} {a} {b} {r}k",
                                            f"{ref} {a} {b} {r*divider_scale:g}k")
    return deck


def run(job):
    models, site, lead, scale = job
    factory = partial(test_circuit, lead_pF=lead, divider_scale=scale)
    with patch.object(tracking, "circuit", factory):
        row = tracking.fault((models, "reserve", site, 8, 1, 130, "at_fault", 8, 4),
                             mute_delay_us=1.369, tracking_detail=True)
    row.update(lead_pF=lead,divider_scale=scale)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic", "us1g", "bav", "pnp"):
        parser.add_argument(name, type=Path)
    models = tuple(vars(parser.parse_args()).values())
    source = SIM / "pa-reserve-window.json"
    prior = json.loads(source.read_text())
    methods = ((0, 1), (100, 1), (470, 1), (0, .1))
    sites = ("pin", "pin_both", "pin_to_reserve")
    jobs = [(models, site, lead, scale) for site, (lead, scale) in product(sites, methods)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(run, jobs))
    for r in rows:
        if r["lead_pF"] == 0 and r["divider_scale"] == 1:
            baseline, = [b for b in prior["rows"] if b["fault"]==r["fault"] and b["source_magnitude_V"]==4.3
                         and b["resistor_corner"]==1 and b["stop_ms"]==8]
            assert r["deck_sha256"] == baseline["deck_sha256"]
            for key in ("max_pin_upper_excess_V","min_pin_lower_margin_V","receiver_change_V"):
                assert abs(r[key]-baseline[key]) < .0001
    result = dict(checkpoint="CB-374", hardware_verified=False, layout_adopted=False,
                  scope="Diagnostic at the CB-373 weak negative source and high feedback corner. The capacitor "
                        "tests retain DC resistance. The tenfold lower-resistance divider is a diagnostic "
                        "with additional standing current. Compare peak and final pin excess before choosing a circuit.",
                  rows=rows, source_sha256={source.name:sha256(source.read_bytes()).hexdigest()})
    (SIM / "pa-tracking-response.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
