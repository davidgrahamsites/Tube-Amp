"""Locate the lower-rail excursion without changing the CB-376 transfer circuit."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from check_pa_input_transfer import SIM, transfer_circuit, tracking


def compare(job):
    models, baseline = job
    mode, site = baseline["circuit"], baseline["fault"]
    nets = ("cap_internal","branch_plus","branch_minus","mute_ref","cmd13","island13")
    factory = partial(transfer_circuit, variant="transfer")
    def measure(stop_ms, refine):
        with patch.object(tracking,"circuit",factory):
            return tracking.fault((models,mode,site,8,1,130,"at_fault",stop_ms,refine),
                                  mute_delay_us=1.369,input_observations=nets)
    original = measure(8,4)
    assert original["deck_sha256"]==baseline["deck_sha256"]
    for key in ("raw_upper_excess_V","raw_lower_margin_V","receiver_change_V"):
        assert abs(original[key]-baseline[key]) < .0001
    # Retain the whole event and a further 50 µs after the observed minimum.
    stop = min(8.,max(1.10,original["input_low_point"]["time_s"]*1000+.05))
    refined = measure(stop,20)
    assert refined["deck_sha256"]==baseline["deck_sha256"]
    result=dict(circuit=mode, fault=site, deck_sha256=original["deck_sha256"], runs=[])
    for row in (original,refined):
        low=row["input_low_point"]
        command=low["cmd13"]-low["island13"]
        result["runs"].append(dict(stop_ms=row["stop_ms"],max_step_us=row["max_step_us"],
            onset_to_lower_peak_us=(low["time_s"]-.001)*1e6, command_at_lower_peak_V=command,
            switch_handover_complete=command>-.05, pin_minus_reference_V=min(low["plus"],low["minus"])-low["mute_ref"],
            reference_minus_lower_rail_V=low["mute_ref"]-low["lower_supply_V"], lower_margin_V=row["raw_lower_margin_V"],
            upper_excess_V=row["raw_upper_excess_V"], observations_at_low=low, observation_ranges_V=row["observation_ranges_V"]))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("sic","us1g","bav","pnp"):
        parser.add_argument(name,type=Path)
    models=tuple(vars(parser.parse_args()).values())
    source=SIM/"pa-input-transfer.json"
    receipt=json.loads(source.read_text())
    assert receipt["complete"]
    cases=[r for r in receipt["rows"] if r["variant"]=="transfer"]
    assert len(cases)==5
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(compare,[(models,r) for r in cases]))
    payload=dict(checkpoint="CB-377",hardware_verified=False,source_sha256={source.name:sha256(source.read_bytes()).hexdigest()},
                 scope="Exact five CB-376 transfer circuits, each at the full observation window and a fivefold "
                       "finer time step through the event. Compare the local reference itself with the pin-to-reference drop.",
                 rows=rows)
    (SIM/"pa-transfer-excursion.json").write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
