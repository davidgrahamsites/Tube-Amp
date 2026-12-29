"""Supply clamp base current on demand without the tenfold divider's DC load."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from unittest.mock import patch

from check_pa_reserve_window import SIM, reserve_circuit, tracking


def buffered_circuit(deck, mode, models, gain, *, source_magnitude):
    deck = reserve_circuit(deck, mode, models, gain, source_magnitude=source_magnitude, bleed=680000*1.02)
    change = tracking.pa.replace_line
    deck = change(deck,"Rtrack2 track_mid track_ref 220k","Rtrack2 track_mid divider_ref 220k")
    deck = change(deck,"Rtrack3 track_ref local_neg 100k","Rtrack3 divider_ref local_neg 100k")
    additions = ("Rbuffer_link track_ref divider_ref 47k\n"
                 "Qbase_sink local_neg divider_ref track_ref MMBT5401\n"
                 "Dbase_reverse divider_ref track_ref DI_BAV199\n")
    return change(deck, ".end", additions + ".end")


def test(job):
    models, source, site, sign, stop = job
    candidate = partial(buffered_circuit, source_magnitude=source)
    with patch.object(tracking, "circuit", candidate):
        r = tracking.fault((models,"reserve",site,8,sign,130,"at_fault",stop,4),
                           mute_delay_us=1.369,tracking_detail=True)
    r.update(source_magnitude_V=source,
             pin_limits_met=r["max_pin_upper_excess_V"]<=0 and r["min_pin_lower_margin_V"]>=0,
             quiet_receiver=r["receiver_change_V"]<=.700)
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic", "us1g", "bav", "pnp"):
        parser.add_argument(name,type=Path)
    models = tuple(vars(parser.parse_args()).values())
    paths = [SIM / n for n in ("pa-reserve-window.json","pa-tracking-response.json")]
    prior = json.loads(paths[0].read_text())
    jobs = [(models,v,site,sign,8) for v,site,sign in product((4.3,5.7),("pin","pin_both"),(-1,1))]
    jobs += [(models,4.3,"pin_to_reserve",1,8),(models,4.3,"pin_both",1,100),(models,5.7,"pin_both",1,100)]
    target = SIM / "pa-buffered-tracking.json"
    result = dict(checkpoint="CB-375", hardware_verified=False, layout_adopted=False,
                  complete=False, case_count=len(jobs), rows=[],
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
                  scope="On-demand PNP sink at the tracking divider. The 540 kΩ total divider resistance, "
                        "680 kΩ bleed, 80 µF reserve and CB-373 mute timing remain in the receiver fixture.")
    with ProcessPoolExecutor(max_workers=2) as pool:
        work = {pool.submit(test,job):job[1:] for job in jobs}
        for done in as_completed(work):
            row = done.result()
            v,site,sign,stop = work[done]
            ref, = [r for r in prior["rows"] if r["source_magnitude_V"]==v and r["fault"]==site
                    and r["resistor_corner"]==sign and r["stop_ms"]==stop]
            row["reference_deck_sha256"] = ref["deck_sha256"]
            result["rows"].append(row)
            result["rows"].sort(key=lambda r:(r["stop_ms"],r["source_magnitude_V"],r["fault"],r["resistor_corner"]))
            result["complete"] = len(result["rows"])==len(jobs)
            partial_path = target.with_suffix(".partial")
            partial_path.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
            partial_path.replace(target)


if __name__ == "__main__":
    main()
