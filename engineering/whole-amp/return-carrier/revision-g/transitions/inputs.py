"""Read T05-G and the earlier calculations. Do not write upstream work."""
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = HERE.parents[2]
RC = W / "revision-b/return-control/evidence"
RS = W / "revision-b/return-safing/evidence"
FEED = W / "revision-b-layout/carrier-feed/evidence"
FILES = {
    "active": FEED/"active-feed.json", "reserve": FEED/"reserve.json",
    "china": FEED/"china.json", "bank": FEED/"bank.json",
    "control": RC/"results.json", "timers": RC/"fault.json", "pins": RC/"two-timer.json",
    "safety": RS/"limits.json", "bridge": W/"revision-b/evidence/bridge-budget.json",
    "stopped": W/"revision-b/control-rail/evidence.json",
}
EXTRA = [FEED.parent/"active_feed.py", FEED.parent/"reserve.py", 
         RC/"feed-two.csv", RC/"parts-two.csv", RC.parent/"drive.py", RC.parent/"power.py",
         RC.parent/"fault_budget.py", RC.parent/"startup.py"]


def get():
    data = {k: json.loads(p.read_bytes()) for k,p in FILES.items()}
    c, t, a, res = (data[k] for k in ("control","timers","active","reserve"))
    for item in (c,t,a,res):
        assert (item["hold"] if "hold" in item else item is c and not item["release"]) and not item["hardware_verified"] and not item["order"]
    logic=data["pins"]["components"]
    assert logic["D1"]["pins"]=={"A":"RAW","K":"VP"}
    assert logic["D2"]["pins"]=={"A":"RAW","K":"CHARGE"}
    assert all(logic[f"CA{j}"]["tag"]=="100u" for j in "ABCDE")
    assert all(logic[f"RA{j}{k}"]["tag"]=="499" for j in "ABC" for k in "AB")
    assert all(logic[f"RL{j}{k}"]["tag"]=="1k1" for j in range(1,5) for k in "AB")
    assert [logic[f"RS10{j}"]["tag"] for j in "ABCD"]==["33k","33k","5k1","1k"]
    assert [logic["U2"]["pins"][str(i)] for i in [17,18,19,31,32]]==["VP"]*5
    assert logic["U1"]["pins"]["8"]=="VA" and logic["RF12"]["tag"]=="5k1"
    need = {("LM73100RPWR","C3210761"),("NXK 25V330 8*11.5","C165678")}
    listings = {r["model"]:r for source in ("china","bank") for r in data[source]["rows"]}
    for model,code in need:
        assert listings[model]["record"]["productCode"]==code
    assert data["stopped"]["isolated_when_stopped"]["residual"]["left_for_U2_outputs_and_other_uA"] > 0
    power = t["variants"]["two"]["power"]
    static = power["VP_stopped_new_uA"] - 500 - 3*50
    assert isclose(res["fixed_stopped_uA"],static)
    assert isclose(a["remaining_at_322_uA"],3000-static-322-4*82.5)
    assert isclose(a["steady"]["base_mA"],data["bridge"]["available_A"]*1000)
    assert a["steady"]["points"]==576*36 and a["steady"]["repeated"]==6912
    return dict(control=c, two=power, safety=data["safety"]["power"], steady=a["steady"],
                reserve=res, startup=a["startup"], source=a["supply"],
                receipts={str(p.relative_to(W)):sha256(p.read_bytes()).hexdigest()
                          for p in [*FILES.values(),*EXTRA]})
