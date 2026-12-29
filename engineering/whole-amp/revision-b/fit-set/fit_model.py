"""Build the revised active filter for each port and winding with one original cold setting."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
R = HERE.parent
E = HERE/"evidence"
sys.path.insert(0,str(R/"driven"))
import fitted as drive
from fitted import bound, sha, read

bank = bound.solve.choice
rm = bound.r.rm
TONES = {20000:2400, 1000:1200, 20:1200}
ROUTE = R.parent/"return-carrier/revision-b/analysis/evidence/junctions.json"
STAMP = {**drive.STAMP, "junctions_b.json":sha(ROUTE), Path(__file__).name:sha(Path(__file__))}
AC = "VINPUT pedal 0 DC 0 AC 1"


def add(net, q, copper, cold):
    # Use the physical resistance of each series section. Preserve the switching resistors separately.
    left, pair = copper
    bridge = (q["room_switch_ohm"]+q["cal_choke_ohm"]) if cold else q["switch_ohm"]+q["choke_ohm"]
    winding = q["low"] if cold else q["low"]*(1+.00393*q["rise_K"])
    for name, expected, extra in (("Rbridgep",bridge,left),("Rbridgen",bridge,left),("Rlowcopper",winding,pair)):
        line, = [t for t in net.splitlines() if t.startswith(name+" ")]
        previous = float(line.split()[-1])
        assert abs(previous-expected)<1.e-10
        net = rm.replace(net, name, previous+extra)
    return net


def split(q, cold, warm, transient):
    assert q["hz"] in TONES and q["side"] in (0,1)
    before, pair = bound.UPPER if q["side"] else bound.LOWER
    k = 1.2358
    nominal = [x/k for x in bound.NOMINAL]
    actual = [x/(k if q["side"] else 1.) for x in (before,pair)]
    q["copper"] = dict(before_at_80C_ohm=before,pair_at_80C_ohm=pair,factor=k,spread=1.,
        cold_before_ohm=nominal[0],cold_pair_ohm=nominal[1],actual_before_ohm=actual[0],
        actual_pair_ohm=actual[1],nominal_at_80C_ohm=list(bound.NOMINAL))
    return add(cold,q,nominal,True), add(warm,q,actual,False), add(transient,q,actual,False)


def build(folder, member):
    assert read(ROUTE)["rows"] == read(drive.ROUTE)["rows"]
    assert 1 <= member <= 54
    q, fit, deck = bound.r.build(folder,"selected",member,"three",cg=784.,wire=split)
    assert q["hz"] in TONES and q["steps"] == TONES[q["hz"]]
    assert q["grade"]=="three" and q["R4_ohm"]==5100 and q["feedback_ohm"]==46000
    assert q["Cf_pF"]==1200 and q["Cg_pF"]==(784. if (q["pf"],q["low"])==(1000,.7) else bank.BASE[member-1]["Cg_pF"])
    assert 110.6 < fit["trim_ohm"] < 4359.4
    assert abs(fit["initial_Vrms"]-rm.TARGET)<1.e-6
    assert fit["transient"]==rm.fixture_hash(deck)
    if member in (1,2):
        source = drive.load(drive.address(folder,drive.NAMES[member]))[0]
        assert source["request"]==q and source["fixture"]==fit["transient"]
    return q, fit, deck


def tone(source, target):
    q, fit, deck = source
    old = rm.trial.signal_source("pedal",q["hz"],1.35)
    new = rm.trial.signal_source("pedal",target,1.35)
    assert deck.count(old)==1
    ac = deck.replace(old,AC)
    assert rm.fixture_hash(ac)==fit["final"]
    changed = rm.trial.change(ac,AC,new)
    assert changed.replace(new,old)==deck
    return dict(q,hz=target,steps=TONES[target]), changed
