"""Replay existing Renegade supply and audio fixtures for the AMC3330 comparison."""

import json
from pathlib import Path
from unittest.mock import patch

from check_return_hold_charger import GROUPS, UNHELD_SENSE_A
from check_return_protection_feed import RESULTS
from check_return_protection_margin import revised
from check_return_mode_feed import trial_manifest
import screen_envelope
from check_return_ready_capacitance import run as replay_barrier
from check_return_pedal_pwm import SIM, STOP_US, checked_models


def supply_case(index, current_each, method, precision="standard"):
    original = screen_envelope.spice.load

    def integrate(deck):
        prefix = "reltol=1e-9 abstol=1e-13 vntol=1e-10"
        if deck.count(prefix) != 1:
            raise ValueError("Unrecognized CB-408 precision")
        settings = {
            "standard": "reltol=1e-7 abstol=1e-11 vntol=1e-8",
            "refined": "reltol=1e-8 abstol=1e-12 vntol=1e-9",
            "tight": prefix,
        }
        return original(deck.replace(prefix, settings[precision]))

    base = json.loads((RESULTS / "return-hold-charger.json").read_text())["groups"][
        "running"
    ][index]
    raw_amps, watts = GROUPS["running"]
    case = trial_manifest()[3]["mode_load"][index]
    with patch.object(screen_envelope.spice, "load", integrate):
        row = revised(
            case,
            base["audio_A"],
            watts,
            method,
            held_A=UNHELD_SENSE_A + 2 * current_each,
            raw_positive_A=raw_amps,
        )
    if not current_each and abs(row["U5_min_V"] - base["U5_min_V"]) > 0.005:
        raise ValueError("CB-408 control mismatch")
    return dict(row, index=index, extra_U5_A=2 * current_each, precision=precision)


def audio_case(inputs, extra_pf, step_ns):
    src = json.loads((SIM / "return-pedal-pwm.json").read_text())
    trim = json.loads((SIM / "return-equalizer-trim.json").read_text())
    models = checked_models(trim, *map(Path, inputs))
    drive = next(r for r in src["captures"] if r["cap_pF"] == 91)
    ref = next(
        r
        for r in src["rows"]
        if r["added_shunt_ohm"] == 675000
        and r["cap_pF"] == 91
        and r["max_step_ns"] == step_ns
    )
    r = replay_barrier(models, drive, ref, extra_pf)
    if abs(r["last_time_us"] - STOP_US) > 1e-5:
        raise ValueError("Incomplete simulated waveform")
    return r
