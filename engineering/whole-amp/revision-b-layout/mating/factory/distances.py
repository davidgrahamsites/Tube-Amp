"""Independent local copper dimensions. Native KiCad still checks the complete design."""
import sys

from work import B1, E, PLAN, read
sys.path.insert(0, str(B1 / "constraints"))
from domain import entry, distance, gap
from spacing import geometry_gap

BANK_A = ("R501", "R544", "R545", "R502")
BANK_B = ("R546", "R547", "R548", "R549")


def to_trace(pad, t):
    _,_,a,b,c,d,w = t
    def at(u):
        return geometry_gap(pad,[a+(c-a)*u,b+(d-b)*u,w,w,.5*w])
    lo,hi = 0.,1.
    for _ in range(48):
        left,right = (2*lo+hi)/3,(lo+2*hi)/3
        if at(left) < at(right):
            hi = right
        else:
            lo = left
    return min(at(0),at(1),at((lo+hi)/2))


def check(parts):
    policy = entry("power")
    plan = read(PLAN)
    raw = read(E / "power-routing.json")
    remove = set(plan["remove_track_indices"])
    traces = [t for i,t in enumerate(raw["tracks"]) if i not in remove]+plan["tracks"]
    candidates = {}
    for pin,net,*p in parts["J1107"]["pads"]:
        checks = []
        kind = policy[net]["level"] if net else "process"
        for ref, part in parts.items():
            for other,n,*q in part["pads"]:
                if not n or policy[n]["level"] not in ("bulk","red","mid"):
                    continue
                limit = distance(kind,policy[n]["level"])
                sep = geometry_gap(p[:5],q[:5])
                label = ref+"."+other
                checks.append((round(sep-limit,5), label, n, round(sep,5), limit))
        for t in traces:
            n,k,x,y,u,v,w = t
            if policy[n]["level"] not in ("bulk","red","mid"):
                continue
            if not (min(x,u)-18 < p[0] < max(x,u)+18 and min(y,v)-18 < p[1] < max(y,v)+18):
                continue
            limit = (distance if k in (0,7) else gap)(kind,policy[n]["level"])
            sep = to_trace(p[:5],t)
            label = str(k)+" / "+str((x,y,u,v))
            checks.append((round(sep-limit,5), label, n, round(sep,5), limit))
        checks.sort()
        assert checks and checks[0][0] >= 0, checks[:3]
        candidates[pin] = dict(net=net, minimum_spare=checks[:4],
                               nearest=sorted(checks,key=lambda v:v[3])[:4])
    retention = {n: parts[n]["origin"] for n in BANK_A+BANK_B}
    original = read(E / "power-geometry.json")["parts"]
    assert all(parts[n] == original[n] for n in retention)
    sep = []
    for a in BANK_A:
        for b in BANK_B:
            for p in parts[a]["pads"]:
                for q in parts[b]["pads"]:
                    if p[1] == q[1]: continue
                    rule = distance(policy[p[1]]["level"],policy[q[1]]["level"])
                    if "GND" in (p[1],q[1]): continue
                    measured = geometry_gap(p[2:7],q[2:7])
                    assert measured >= rule
                    sep.append((round(measured,5), a+"."+p[0], b+"."+q[0], rule))
    return dict(J1107=candidates, bank_fixed=retention, nearest_different_bulk_pads=min(sep))

