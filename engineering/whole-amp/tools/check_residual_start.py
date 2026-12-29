"""Connect the CB-440 voltage proof to the existing reserve and primary sequencers."""
from hashlib import sha256
import json
from pathlib import Path

from check_reserve_start_sequence import Inputs, Interlock as Reserve
from check_primary_start_proof import COMMANDS, Contactor, Interlock as Primary
from check_residual_monitor import STEP, SIM, low, readiness


def trial(fault):
    reserve=Reserve()
    primary=Primary()
    contacts=[Contactor(15,12),Contactor(15,12)]
    state={"tick":0,"mirror":[True,True],"ac":False}
    fired=halted=pending_veto=False
    ever_pulse=ever_request=ever_closed=False
    cutoff=None
    changes=[]
    def observations():
        nonlocal fired
        for tick in range(2000):
            state["tick"]=tick
            nodes=[0.,0.,0.,0.]
            valid=True
            if fault=="midpoint hidden":nodes[1]=12
            if fault in ("open screen pickup in A","both share broken screen pickup"):nodes[2]=60
            inputs=[nodes[:],nodes[:]]
            if fault=="open screen pickup in A":inputs[0][2]=1.65
            if fault=="both share broken screen pickup":inputs[0][2]=inputs[1][2]=1.65
            if fault==reserve.state and reserve.state in ("charging","pulse","recovery","ready") and not fired:
                fired=True
                inputs[0][2]=inputs[1][2]=12
            if fault=="bad frame in pulse" and reserve.state=="pulse":valid=False
            if fault=="rail rebound with K1 alone" and primary.state=="pick_k1":
                inputs[0][0]=inputs[1][0]=60
            if fault=="one frame rebound between contact polls" and primary.state=="test_k2" and not fired:
                fired=True
                inputs[0][2]=inputs[1][2]=12
            if fault=="lost readout with K2 alone" and primary.state=="test_k2":valid=False
            state["rail_ok"]=valid and all(low(v) for v in inputs)
            resting=all(state["mirror"]) and not state["ac"]
            yield tick*STEP,(tick,tick),(True,valid),state["rail_ok"],resting
    for t,isolated in readiness(observations()):
        tick=state["tick"]
        # The operator deliberately requests after the cold dwell. A failed
        # proof cannot retry until a new reset and subsequent run request.
        old=reserve.state
        reset=tick==280
        run=tick==1120
        now=reserve.step(Inputs(tick,reset=reset,stage_isolated=isolated,run=run,
                                load_released=old!="pulse"),tick)
        if now!=old:changes.append([round(t,6),"reserve",now])
        ever_pulse |= now=="pulse"
        if now=="playing":ever_request=True
        observing=primary.state in ("ready","test_k2","release_k2","pick_k1")
        if ever_request and observing and (state["ac"] or not state["rail_ok"]):
            pending_veto=True
        if tick%4:continue
        # CB-438 "playing" grants a request to exercise K1/K2 only. Audio
        # permission after handoff belongs to CB-439 and is not asserted here.
        request=now=="playing" and not halted
        old=primary.state
        unexpected=pending_veto or ((state["ac"] or not state["rail_ok"]) and observing)
        primary.tick(True,request,unexpected,state["mirror"],state["ac"])
        if request and primary.state=="off" and old!="off":
            halted=True;cutoff=round(t,6)
        if old!=primary.state:changes.append([round(t,6),"primary",primary.state])
        command=COMMANDS.get(primary.state,(False,False))
        for i,k in enumerate(contacts):k.step(command[i],False)
        state["mirror"]=[k.mirror for k in contacts]
        if fault=="K2 mirror stuck closed":state["mirror"][1]=True
        state["ac"]=all(k.closed for k in contacts)
        if fault=="AC during K2-only exercise" and primary.state=="test_k2":state["ac"]=True
        ever_closed |= all(k.closed for k in contacts)
    return dict(fault=fault,reserve_pulsed=ever_pulse,primary_request=ever_request,actual_pair_closed=ever_closed,
                final_primary=primary.state,reserve_state=reserve.state,exercise_trip_s=cutoff,transitions=changes)


def main():
    faults=("cold","midpoint hidden","open screen pickup in A","charging","pulse","recovery","ready",
            "bad frame in pulse","one frame rebound between contact polls","rail rebound with K1 alone","lost readout with K2 alone","K2 mirror stuck closed","AC during K2-only exercise","both share broken screen pickup")
    rows=[trial(f) for f in faults]
    for r in rows:
        assert r["actual_pair_closed"]==(r["fault"] in ("cold","both share broken screen pickup")),r
        if r["fault"] in ("one frame rebound between contact polls","rail rebound with K1 alone","lost readout with K2 alone","K2 mirror stuck closed","AC during K2-only exercise"):assert r["exercise_trip_s"] is not None
    paths=[Path(__file__),*(Path(__file__).with_name(p) for p in ("check_reserve_start_sequence.py","check_primary_start_proof.py","check_residual_monitor.py"))]
    result=dict(checkpoint="CB-440",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},rows=rows,
                scope="The signed two-lane monitor drives CB-438 stage_isolated through charge, pulse, recovery and readiness. A fresh CB-438 request starts CB-293 contact exercises. The cold bias test uses ideal known charge and current. Contact times are model inputs. After the paired primary closes the separate CB-439 native-bias and release tests are still required for audio.")
    (SIM/"residual-monitor-start.json").write_text(json.dumps(result,indent=1)+"\n")
    for r in rows:print(r["fault"],r["primary_request"],r["actual_pair_closed"],r["exercise_trip_s"])


if __name__=="__main__":
    main()
