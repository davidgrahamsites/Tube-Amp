"""Exercise the LTC6994-1 power-up output as the effects-return RUN permission."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

SIM = Path(__file__).resolve().parents[1] / "simulation"


@dataclass
class Timer:
    """Digital behavior from the LTC6994-1 startup and edge diagrams."""
    delay_ns: float
    falling_mode: bool
    ready: bool = False
    output: bool = False
    pending: float | None = None
    previous_input: bool = False

    def sample(self, now, ready, pin):
        # A pending timed transition occurs before a strictly later external event.
        if self.pending is not None and self.pending <= now:
            self.output = not self.falling_mode
            self.pending = None
        if not ready:
            self.output = False
            self.pending = None
        elif not self.ready:
            self.output = pin  # OUT copies IN once the chip recognizes DIVCODE.
        elif pin != self.previous_input:
            if pin == self.falling_mode:
                self.pending = None
                self.output = pin
            else:
                self.pending = now + self.delay_ns
        self.ready = ready
        self.previous_input = pin
        return self.output


def evaluate(events, delay, falling=True):
    pins = dict(ready=False, power_good=False, other_good=True, positive=False, negative=False, arm=False)
    timer = Timer(delay, falling)
    trace = []
    run = False
    for ns, label, updates, expected in sorted(events):
        if timer.pending is not None and timer.pending <= ns:
            out = timer.sample(timer.pending, pins["ready"], timer.previous_input)
            if out != falling:
                run = False  # The asynchronous clear acts even between external sample points.
        arm_before = pins["arm"]
        pins.update(updates)
        trip = pins["positive"] or pins["negative"]
        out = timer.sample(ns, pins["ready"], not trip if falling else trip)
        clear_n = pins["power_good"] and pins["other_good"] and (out if falling else not out)
        if not clear_n:
            run = False
        elif pins["arm"] and not arm_before:
            run = True
        trace.append(dict(ns=ns, event=label, timer_OUT=out, clear_n=clear_n,
                          RUN=run, expected_RUN=expected))
    return trace


def startup_events(ready, good_offset, startup_fault, delay):
    healthy_after = max(ready, ready + good_offset)
    return [
        (0, "power applied", {"positive": startup_fault}, False),
        (ready + good_offset, "independent permission rises", {"power_good": True}, False),
        (ready - 5000, "press ARM during startup", {"arm": True}, False),
        (ready, "timer recognizes input", {"ready": True}, False),
        (healthy_after + 5000, "startup fault clears", {"positive": False}, False),
        (healthy_after + 10000, "release held ARM", {"arm": False}, False),
        (healthy_after + 15000, "fresh ARM while healthy", {"arm": True}, True),
        (healthy_after + 15500, "release ARM", {"arm": False}, True),
        (healthy_after + 20000, "positive short pulse begins", {"positive": True}, True),
        (healthy_after + 20820, "positive short pulse ends", {"positive": False}, True),
        (healthy_after + 21245, "negative short pulse begins", {"negative": True}, True),
        (healthy_after + 22065, "negative short pulse ends", {"negative": False}, True),
        (healthy_after + 26000, "both comparators assert", {"negative": True, "positive": True}, True),
        (healthy_after + 26000 + delay - 1, "just before qualification", {}, True),
        (healthy_after + 26000 + delay + 1, "qualified fault", {}, False),
        (healthy_after + 28200, "ARM during fault", {"arm": True}, False),
        (healthy_after + 28500, "first comparator clears", {"positive": False}, False),
        (healthy_after + 29000, "second comparator clears with ARM held", {"negative": False}, False),
        (healthy_after + 32000, "release ARM after trip", {"arm": False}, False),
        (healthy_after + 33000, "fresh manual rearm", {"arm": True}, True),
        (healthy_after + 35000, "independent trip", {"other_good": False}, False),
        (healthy_after + 38000, "independent trip clears with ARM held", {"other_good": True}, False),
    ]


def brownout_events(retains_timer):
    return [
        (0, "applied", {}, False),
        (10000, "healthy", {"power_good": True, "ready": True}, False),
        (11000, "manual rearm", {"arm": True}, True),
        (15000, "independent rail guard drops", {"power_good": False}, False),
        (16000, "timer retains state or resets", {"ready": retains_timer}, False),
        (20000, "rail recovers with ARM held", {"power_good": True}, False),
        (25000, "timer responsive with ARM held", {"ready": True}, False),
        (26000, "release ARM", {"arm": False}, False),
        (27000, "fresh rearm", {"arm": True}, True),
    ]


def checked(trace):
    assert all(v["RUN"] == v["expected_RUN"] for v in trace), trace
    return trace


def main():
    inputs = SIM / "return-detector-inputs.json"
    timing = json.loads(inputs.read_text())["timing_by_setting"]["82.5"]
    delays = (timing["earliest_timer_ns"], timing["latest_timer_ns"])
    launches = []
    # Start times are stress scenarios, not production timing tolerances.
    for ready, offset, fault, delay in product((400000,825000,8000000), (-10000,10000), (False,True), delays):
        trace = checked(evaluate(startup_events(ready, offset, fault, delay), delay))
        launches.append(dict(timer_ready_ns=ready, power_good_offset_ns=offset,
                             startup_fault=fault, timer_delay_ns=delay, checks=len(trace)))
    example = startup_events(825000, -10000, False, delays[1])
    original = evaluate(example, delays[1], falling=False)
    counterexample = next(r for r in original if r["RUN"] and not r["expected_RUN"])
    assert counterexample["event"] == "press ARM during startup"
    never_ready = [(0, "no timer response", {"power_good": True}, False),
                   (1000000, "first arm", {"arm": True}, False),
                   (20000000, "release", {"arm": False}, False),
                   (30000000, "second arm", {"arm": True}, False)]
    unsampled_trip = [(0, "healthy", {"power_good": True, "ready": True}, False),
                      (100, "arm", {"arm": True}, True),
                      (10000, "fault begins", {"negative": True}, True),
                      (15000, "fault ends after internal timer event", {"negative": False}, False)]
    checked(evaluate(unsampled_trip, delays[1]))
    faults = SIM / "return-playing-faults.json"
    matrix = json.loads(faults.read_text())
    # In a powered timer, complementing both signal polarities preserves each qualifying interval.
    detector = SIM / "return-bridge-detector.json"
    original_terms = json.loads(detector.read_text())["timing_terms_ns"]
    new_terms = dict(original_terms)
    del new_terms["input_OR"], new_terms["trip_NOR"]
    new_terms.update(input_NOR=5., permission_AND=5.)
    extra_ns = sum(new_terms.values()) - sum(original_terms.values())
    revised, original_timing = [], []
    for row in matrix["runs"]:
        timing_row = row["runs"][-1]["result"]["timing"]
        original_timing.append(timing_row["command_us"])
        revised.append((timing_row["overdrive_crossing_ns"] + delays[1] + sum(new_terms.values())) / 1000)
    assert max(abs((a-b)*1000-extra_ns) for a,b in zip(revised,original_timing)) < 1e-9
    result = dict(checkpoint="CB-401", hardware_verified=False, sources=[
                  "https://www.analog.com/media/en/technical-documentation/data-sheets/LTC6994-1-6994-2.pdf",
                  "https://www.ti.com/lit/ds/symlink/sn74lvc1g02.pdf",
                  "https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf",
                  "https://www.ti.com/lit/ds/symlink/sn74lvc1g74.pdf"],
                  DIVCODE=15, POL=1, NDIV=1, RSET_kohm=82.5, delay_limits_ns=delays,
                  scope="Powered logic-level events. Independent rail permission is imposed. No analog power ramp, latch setup/hold coincidence, stuck-high output, or specimen verification.",
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (inputs,faults,detector,Path(__file__))},
                  verified_launches=len(launches), launches=launches, sample_trace=checked(evaluate(example,delays[1])),
                  original_early_arm_counterexample=counterexample,
                  timing_terms_ns=new_terms, added_delay_allocation_ns=extra_ns,
                  unsampled_trip=checked(evaluate(unsampled_trip,delays[1])),
                  no_response=checked(evaluate(never_ready,delays[1])),
                  brownouts=[dict(retains_timer=v,trace=checked(evaluate(brownout_events(v),delays[1]))) for v in (False,True)],
                  loaded_command_range_us=[min(revised),max(revised)],
                  worst_prior_carrier_history_command_ns=timing["worst_phase_command_ns"] + extra_ns)
    (SIM/"return-timer-startup.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
