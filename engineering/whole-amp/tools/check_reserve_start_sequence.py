"""CB-438 reference startup interlock. Simulate permission, not a physical actuator."""
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import math
from pathlib import Path

SIM = Path(__file__).resolve().parents[1] / "simulation"
DWELL = 200  # consecutive 4 kS/s sample intervals, 50 ms
WATCHDOG = 8  # proposed 2 ms timeout on an independently powered 4 kHz clock
TIMEOUT = 40000  # provisional 10 s limit for preflight


@dataclass(frozen=True)
class Inputs:
    tick: int
    reset: bool = False
    supply_allowed: bool = True
    stage_isolated: bool = True
    valid: bool = True
    bias_ok: bool = True
    charged: bool = True
    load_released: bool = True
    pulse_valid: bool = True
    run: bool = False


class Interlock:
    """The caller supplies a unique acquisition tick and an independent reset edge."""
    def __init__(self):
        self.state = "latched"
        self.previous = None
        self.last_valid_heartbeat = None
        self.dwell_start = None
        self.phase_start = 0
        self.cycle_start = 0
        self.reason = "reset required"

    def latch(self, reason):
        self.state = "latched"
        self.reason = reason
        self.dwell_start = None

    def dwell(self, tick, condition):
        if not condition:
            self.dwell_start = None
        elif self.dwell_start is None:
            self.dwell_start = tick
        return self.dwell_start is not None and tick - self.dwell_start >= DWELL

    def check_heartbeat(self, supervisor_tick):
        if self.last_valid_heartbeat is not None and supervisor_tick - self.last_valid_heartbeat >= WATCHDOG:
            self.latch("acquisition heartbeat timed out")
        return self.state

    def step(self, i, supervisor_tick):
        prev = self.previous
        self.previous = i
        fresh_reset = i.reset and (prev is None or not prev.reset)
        fresh_run = i.run and prev is not None and not prev.run
        if not i.valid or (prev is not None and i.tick != prev.tick + 1):
            self.latch("invalid or missing acquisition")
        elif not i.supply_allowed:
            self.latch("source or control permission lost")
        elif self.state != "playing" and not i.stage_isolated:
            self.latch("output-stage isolation unproved")
        elif fresh_reset:
            self.latch("reset clears prior proof")
            if i.stage_isolated and not i.run:
                self.state = "charging"
                self.cycle_start = i.tick
        elif self.state in ("charging", "pulse", "recovery") and i.tick-self.cycle_start >= TIMEOUT:
            self.latch("preflight timeout")
        elif self.state == "charging":
            if not i.load_released:
                self.latch("load active before test")
            elif self.dwell(i.tick, i.bias_ok and i.charged):
                self.state = "pulse"
                self.phase_start = i.tick
                self.dwell_start = None
        elif self.state == "pulse":
            if not i.bias_ok:
                self.latch("grid or source lost during pulse")
            elif i.tick-self.phase_start >= DWELL:
                if i.pulse_valid:
                    self.state = "recovery"
                    self.phase_start = i.tick
                else:
                    self.latch("current or capacitance rejected")
        elif self.state == "recovery":
            if not i.bias_ok:
                self.latch("grid or source lost during recovery")
            elif i.tick-self.phase_start >= 20:  # 5 ms allowance for opening
                if not i.load_released:
                    self.latch("test load failed to release")
                elif self.dwell(i.tick, i.charged):
                    self.state = "ready"
        elif self.state in ("ready", "playing"):
            if not (i.bias_ok and i.charged and i.load_released):
                self.latch("bias or test load outside run limits")
            elif self.state == "ready" and fresh_run:
                self.state = "playing"
        if i.valid and (prev is None or i.tick == prev.tick+1):
            self.last_valid_heartbeat = supervisor_tick
        return self.state


def exercise(name, schedule, expected, timing, proof_ok=True, duration=None):
    gate = Interlock()
    changes = []
    charge, recovery = timing
    pulses = 0
    recover_start = None
    reset_at = 0
    end = duration or charge+recovery+1800
    for tick in range(end):
        reset = tick == 0
        incoming = Inputs(tick, reset=reset,
                          charged=tick-reset_at >= charge,
                          pulse_valid=proof_ok)
        if gate.state == "pulse":
            incoming = replace(incoming, charged=False, load_released=False)
        if gate.state == "recovery":
            incoming = replace(incoming, charged=tick-recover_start >= recovery)
        overrides = schedule(tick, gate.state, changes)
        deliver = overrides.pop("deliver", True)
        incoming = replace(incoming, **overrides)
        old = gate.state
        new = gate.check_heartbeat(tick)
        if deliver:
            new = gate.step(incoming, tick)
        if old != new:
            changes.append(dict(tick=tick, state=new, reason=gate.reason if new=="latched" else ""))
            if new == "charging":
                reset_at=tick
            if new == "pulse":
                pulses+=1
            if new == "recovery":
                recover_start=tick
    observed = [r["state"] for r in changes]
    if observed != expected:
        raise AssertionError((name, observed, expected))
    return dict(case=name, expected=expected, transitions=changes, test_pulses=pulses,
                play_permissions=observed.count("playing"))


def main():
    proofs=SIM/"bias-reserve-proof.json"
    limits=SIM/"bias-reserve-limits.json"
    proof=json.loads(proofs.read_bytes())["rows"]
    rc=json.loads(limits.read_bytes())["sequence"]
    def delays(initial):
        r=next(r for r in rc if r["grid_V"]==38 and r["C_uF"]==10 and
               r["branch_ohm"]==101000 and r["start_cap_V"]==initial)
        return math.ceil(r["charge_s"]*4000),math.ceil(r["post_charge_s"]*4000)

    cold,hot=delays(0),delays(36)
    ready=["charging","pulse","recovery","ready"]
    play=ready+["playing"]
    def normal(t,state,history):
        return {"run":state in ("ready","playing"), "stage_isolated":state!="playing"}
    rows=[exercise("cold fresh request",normal,play,cold),
          exercise("charged restart with fresh proof",normal,play,hot),
          exercise("request held through recovery",lambda t,s,h:{"run":t>0},ready,hot),
          exercise("request only during pulse",lambda t,s,h:{"run":s=="pulse"},ready,hot),
          exercise("reset held with old request",lambda t,s,h:{"reset":True,"run":True},[],hot),
          exercise("isolation missing even with stored bias",lambda t,s,h:{"stage_isolated":False},[],hot),
          exercise("loss of isolation while waiting",lambda t,s,h:{"stage_isolated":s!="ready"},ready+["latched"],hot),
          exercise("lost source permission while playing",lambda t,s,h:{**normal(t,s,h),"supply_allowed":s!="playing"},play+["latched"],hot),
          exercise("invalid frame during pulse",lambda t,s,h:{"valid":s!="pulse"},ready[:2]+["latched"],hot),
          exercise("stale acquisition at release",lambda t,s,h:{"tick":t-1 if s=="recovery" else t},ready[:3]+["latched"],hot),
          exercise("failed load release",lambda t,s,h:{"load_released":s not in ("pulse","recovery")},ready[:3]+["latched"],hot),
          exercise("charge never reaches threshold",lambda t,s,h:{"charged":False},["charging","latched"],hot,duration=TIMEOUT+2),
          exercise("loss of live bias",lambda t,s,h:{**normal(t,s,h),"bias_ok":s!="playing"},play+["latched"],hot)]
    def silent_reader(t,state,h):
        playing=next((r["tick"] for r in h if r["state"]=="playing"), None)
        return {**normal(t,state,h), "deliver": playing is None or t<=playing}
    silence=exercise("all ADC frames cease during playing",silent_reader,play+["latched"],hot)
    elapsed=silence["transitions"][-1]["tick"]-silence["transitions"][-2]["tick"]
    assert elapsed==WATCHDOG
    silence["watchdog_us"]=elapsed*250
    rows.append(silence)
    good=next(r for r in proof if r["mains_V"]==242 and r["effective_uF"]==10 and r["fault"]=="healthy")
    assert good["decision"]=="reserve ready"
    for fault in ("cap open","load open"):
        r=next(r for r in proof if r["fault"]==fault)
        rows.append(exercise(fault,normal,ready[:2]+["latched"],hot,r["decision"]=="reserve ready"))
    for fault in ("cap short","load welded","source failed"):
        r=next(r for r in proof if r["fault"]==fault)
        assert min(r["pre_magnitudes_V"])<35.05
        rows.append(exercise(fault,lambda t,s,h,r=r:{"charged":False,"load_released":r["idle_shunt_A"]<=50e-6},
                             ["charging","latched"],hot,duration=TIMEOUT+2))
    def restart(t,state,h):
        first=next((r["tick"] for r in h if r["state"]=="playing"),None)
        if first is not None and t==first+1:
            return {"supply_allowed":False}
        if first is not None and t==first+2:
            return {"reset":True}
        return normal(t,state,h)
    # Allow two full charge/proof cycles in this scenario.
    rows.append(exercise("primary loss then deliberate restart",restart,play+["latched"]+play,(0,20)))
    deps=(Path(__file__),proofs,limits)
    out=dict(checkpoint="CB-438",hardware_verified=False,
             scope="Ideal confirmed stage isolation and source permission. Sample-indexed reference logic, independent ideal watchdog clock times out at 2 ms if acquisitions stop altogether. Actual hardware timing, power and response remain unverified. No HV actuator, primary timing or physical ADC modeled. Conditional timing starts after bias is available.", rows=rows,
             source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in deps})
    (SIM/"bias-reserve-start.json").write_text(json.dumps(out,indent=1)+"\n")
    print(len(rows),"sequencing cases passed")


if __name__=="__main__":
    main()
