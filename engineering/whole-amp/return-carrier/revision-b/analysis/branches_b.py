"""Apply DC bias and switching moments to the B copper. Sinks are positive at a terminal."""
from unittest.mock import patch
import numpy as np
import closed_b as control
import native_b
from native_b import BOARD, E
from closed_b import first
import planes_b as plane

SOURCES = ("J2", "C20", "C21", "C24")


def open_reader(work, thin):
    with patch.object(first.lm, "E", E), patch.object(first.lm, "BOARD", BOARD):
        reader = first.lm.Reader(work / "carrier-b", thin)
    for name, terms in plane.LABELS.items():
        assert reader.items[name].terminals == terms[1:]
    return reader


def planes(m, feed, extra, analog, support=None, ctrl=None):
    # Reference contacts remain at the U2 left bridge. Keep the right power channel off.
    assert feed in SOURCES and min(extra,analog) >= -1.e-14
    p,n,low,c17,c18,bus,dc = np.eye(7)
    line = bus if feed == "J2" else m[5,-1]*dc
    shared = 0. if support is None else support["support_rail_A"]
    input_A = line + (shared+extra+analog)*dc
    g = {"C17.2":-c17, "C18.2":-c18, "J2.2":input_A}
    v = {"J2.1":-input_A, "U2.17":analog*dc}
    for part in plane.BYPASS:
        leakage = support["bulk_A_each"] if support and part in ("C21", "C24") else 0.
        flow = (bus-line if feed == part else p*0) - leakage*dc
        g[part+".2"] = flow
        v[part+".1"] = -flow
    pins = 0.
    if support is not None:
        r = ctrl["branches"]
        pins = 2*ctrl["sink"]
        v.update({"R1.1":support["R1_A"]*dc, "U1.8":support["U1_A"]*dc,
                  "R8.1":r[8]*dc, "J4.1":ctrl["j4"]*dc, "R13.1":r[13]*dc})
        c2 = support["support_W"]["C2"]/support["mid_V"]
        g.update({"U1.4":-support["U1_A"]*dc, "R2.2":-(support["R1_A"]-c2)*dc,
                  "C2.2":-c2*dc, "J5.2":-ctrl["j5"]*dc})
        g.update({"R"+str(k)+".2":-r[k]*dc for k in [10,12,15,16]})
    # Verify both current sums before using second moments. Do not integrate the absolute currents.
    assert np.max(abs(sum(v.values()) + bus + extra*dc)) < 1.e-12
    assert np.max(abs(sum(g.values()) - bus + c17 + c18 - (extra+analog+pins)*dc)) < 1.e-12
    def rows(net, amps):
        terms = plane.LABELS[net][1:]
        assert set(amps) <= set(terms)
        return [amps.get(t,p*0.) for t in terms]
    coefficients = {"LO_P":[-p,low], "LO_N":[-n,-low], "OUTPL":[p,p*0], "OUTNL":[n,n*0],
                    "GND":rows("GND",g), "BENCH_15V":rows("BENCH_15V",v)}
    return {k:np.asarray(a) @ m @ np.asarray(a).T for k,a in coefficients.items()}


def reference(reader, freq, stress, feed, esr):
    calm, switch, choke = first.at_rest(freq, stress)
    shift = np.eye(7)
    shift[5,-1] = -calm[5,-1]
    centered = shift @ calm @ shift.T
    ref = first.total_lc(calm,switch,choke,esr)
    copper = sum(first.copper(reader, planes(centered,feed,0.,0.)).values())
    assert copper > 0 and abs(centered[5,-1]) < 1.e-12
    return ref, copper


def steady_load(reader, signal, ctrl, row, m, feed, extra, analog):
    small = control.currents(reader, signal, ctrl, row)
    cu = 0.
    for _ in range(6):
        paths = {**small, **planes(m,feed,extra+cu/15,analog,signal,ctrl)}
        losses = first.copper(reader, paths)
        old, cu = cu, sum(losses.values())
    assert abs(cu-old)<1.e-11 and all(k in losses for k in ("MUTE","MODE_BD","LO_P","GND"))
    return cu, losses, paths
