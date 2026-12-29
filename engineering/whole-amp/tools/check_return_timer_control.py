"""Check the previous timer against the same fast reciprocal choke pair and powered RUN interface."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys

from check_return_bridge_detector import DELAYS
from check_return_bridge_pulse import SIM, hammond_bridge, injected_bridge
from check_return_bridge_waveform import FILTER_L
from check_return_choke_timing import run_resolved


def main(sic,diode):
    inputs=SIM/"return-detector-inputs.json"
    front=json.loads(inputs.read_text())
    controls=SIM/"return-bridge-pulse.json"
    basis=json.loads(controls.read_text())
    net=injected_bridge(hammond_bridge(str(sic),str(diode),"active",10e-6,1,.2104))
    assert sha256(net.encode()).hexdigest()==basis["healthy_control_deck_sha256"]
    for node in ("p","n"):
        line=f"Lfilter{node} leg{node} f{node} "
        assert net.count(line+str(FILTER_L)+"\n")==1
        net=net.replace(line+str(FILTER_L)+"\n",line+"8u\n")
    # The 228 ns sample-grid ceiling agrees with the vendor-independent passive check.
    sensed_ns=max(r["reached_overdrive_ns"] for r in front["crossings"])
    assert 227 < sensed_ns <= 228
    delay=(228+2000*1.01*1.062+sum(DELAYS.values()))/1000
    jobs=[(net,"on_fault",sign,8.,step) for sign in (-1,1) for step in (20,5)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(partial(run_resolved,delay=delay),jobs))
    for a,b in zip(rows[::2],rows[1::2],strict=True):
        assert a["quiet"]==b["quiet"] and abs(a["receiver_peak_motion_V"]-b["receiver_peak_motion_V"])<.01
    # PRE remains inactive, D is high. /CLR overrides a rearm clock.
    runs=[]
    q=False
    last_arm=False
    for action,bridge_trip,other_trip,arm,expected in [
        ("power interlock active",False,True,False,False),("valid, waiting",False,False,False,False),
        ("qualified rearm edge",False,False,True,True),("arm released",False,False,False,True),
        ("bridge trip",True,False,False,False),("rearm while tripped",True,False,True,False),
        ("trip clears with clock held",False,False,True,False),("release rearm",False,False,False,False),
        ("new qualified rearm",False,False,True,True),("independent trip",False,True,True,False)]:
        clear=bridge_trip or other_trip
        if clear:q=False
        elif arm and not last_arm:q=True
        assert q==expected
        runs.append(dict(action=action,bridge_trip=bridge_trip,other_trip=other_trip,qualified_arm=arm,RUN=q))
        last_arm=arm
    result=dict(checkpoint="CB-397",hardware_verified=False,reference_timer_kohm=100.,
                reference_delay_us=delay,positive_choke_uH=8,negative_choke_uH=8,rows=rows,
                powered_latch_steps=runs,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (inputs,controls)},
                scope="Two 8 us fault polarities at the historical timer setting. Logic states are functional expectations while supplies are valid. The independent startup and brownout interlock is an input to this table.")
    (SIM/"return-timer-control.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main(*(Path(s) for s in sys.argv[1:]))
