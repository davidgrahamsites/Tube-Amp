"""Replace support and plane losses in the short-drive T05-B power balance."""
from pathlib import Path
import sys
import json
import numpy as np
import branches_b as wires
from branches_b import first, control
from native_b import E, BOARD, read, sha, CARRIER, identify

OUT = E/"board-loads.json"
CODES = ("idle","bound-low","bound-high")
FREQUENCIES = (376,400,424)
MODES = tuple(control.OPTIONS)
FILES = [Path(p) for p in (__file__,wires.__file__,control.__file__,first.__file__,
         control.candidate.__file__,control.SOURCE,BOARD,first.RAW,control.candidate.DEST)]


def sources():
    inputs = {str(p.relative_to(CARRIER.parent)): sha(p) for p in FILES}
    return {**first.paths(), **inputs}


def name(metal, code, khz, feed, stress, kind):
    return f"{metal}-{code}-{khz}-{feed}-{'stress' if stress else 'base'}-{kind}"


def allocate(reader, code, khz, trace, feed, stress, kind):
    if trace is None:
        assert code == "idle"
        m, switch, choke = first.at_rest(khz, stress)
        circuit, fingerprint, delivered = None, None, 0.
    else:
        m, circuit, fingerprint, delivered = trace
        q = circuit["request"]
        assert q["R4_ohm"] == 5100 and q["Cg_pF"] == 784.0 and q["grade"] == "three"
        switch, choke = q["switch_ohm"], q["choke_ohm"]
    esr = first.CONFIG["dynamic"]["C17_C18_ESR_ohm"][2 if stress else 1]
    support, controls = control.adjusted(circuit, stress, kind)
    idle, rest = wires.reference(reader, khz, stress, feed, esr)
    residual_idle = support["U2_idle_bundle_W"] - sum(idle.values()) - rest
    assert residual_idle > 0
    active = first.total_lc(m, switch, choke, esr)
    heat = support["support_W"].copy()
    for k, v in active.items():
        assert heat[k] == 0.
        heat[k] = float(v)
    # The pulse fixture already has switch and winding losses. Remove only its lumped board copper.
    embedded = 0.
    if circuit:
        x = circuit["request"]["copper"]
        embedded = x["actual_before_ohm"]*(m[0,0]+m[1,1])+x["actual_pair_ohm"]*m[2,2]
    n = 2 if stress and circuit else 0
    core = first.EXTRAS["choke_excess_W_each"][n]
    chip = first.EXTRAS["chip_excess_W"][n]
    analog = support["U2_AVCC_reserve_W"] if stress else 0.
    heat["U2"] += residual_idle + support["U2_pin_W"] + chip + analog
    heat["L1"] += core
    heat["L2"] += core
    extra = (residual_idle + 2*core + chip + active["C17"] + active["C18"] - embedded)/15
    cu, nets, paths = wires.steady_load(reader, support, controls, circuit, m, feed, extra, analog/15)
    total = sum(heat.values()) + cu
    current = m[5,-1] + support["support_rail_A"] + extra + (cu+analog)/15
    outside = 15*m[5,-1] - active["U2"] - active["L1"] - active["L2"] - embedded
    balance = 15*current + support["J1_import_W"] - support["external_contacts_W"] - outside - total
    assert abs(balance)<1.e-8 and outside >= -1.e-7 and len(heat)==61 and min(heat.values())>=0.
    assert min(extra, total, current, cu)>0.
    if not circuit:
        expect = .285 + support["support_total_W"]+support["U2_pin_W"]+analog + cu-rest
        assert abs(total-expect)<1.e-9
    else:
        assert outside>delivered>0.
    key = name(reader.mode,code,khz,feed,stress,kind)
    row = dict(code=code,frequency_khz=khz,feed=feed,stress=stress,foil=reader.mode,trace=fingerprint,
        controls=kind,control_nominal_ohm=control.OPTIONS[kind],contact_and_pin_model=controls,
        parts_W=heat,copper_by_net_W=nets,copper_W=cu,total_board_W=total,active_15V_A=current,
        idle_switch_and_LC_W=idle,idle_AC_copper_W=rest,remaining_idle_W=residual_idle,
        U2_pin_W=support["U2_pin_W"],added_AVCC_W=analog,additional_unknown_W=2*core+chip,
        copper_in_deck_W=embedded,C_ESR_ohm=esr,switch_ohm=switch,choke_ohm=choke,
        excess_W_each=core,feed_rms_A=float((m[5,5]-m[5,-1]**2)**.5),off_board_and_storage_W=outside,
        receiving_port_W=delivered,import_W=support["J1_import_W"],contacts_W=support["external_contacts_W"],
        residual_W=balance,unassigned_nets=sorted(reader.items.keys()-paths.keys()))
    return first.Record(key, row, paths)


def sweep(work, reader, chosen=None):
    for code in CODES:
        for freq in FREQUENCIES:
            trace = None
            for stress in (False,True):
                for feed in wires.SOURCES:
                    for control_set in MODES:
                        tag = name(reader.mode,code,freq,feed,stress,control_set)
                        if chosen is not None and tag not in chosen:
                            continue
                        if trace is None and code != "idle":
                            trace = first.ex.record(work,code,freq)
                        yield allocate(reader,code,freq,trace,feed,stress,control_set)


def run(work, check):
    check_parts = set(identify())
    control.test()
    results, files = {}, {}
    for thin in [False,True]:
        reader = wires.open_reader(work,thin)
        files.update(reader.files)
        for row in sweep(work,reader):
            assert row.name not in results and set(row.detail["parts_W"]) == check_parts
            results[row.name] = row.detail
        for code in MODES:
            subset = [k for k,r in results.items() if r["foil"]==reader.mode and r["controls"]==code]
            assert len(subset)==72
            key = max(subset,key=lambda k:results[k]["total_board_W"])
            hot, = sweep(work,reader,{key})
            reference = hot.tiles(reader)
            assert abs(reference[:,4].sum()-results[key]["copper_W"])<1.e-9
            print("loads_b.py",key,results[key]["total_board_W"],results[key]["copper_W"],flush=True)
    assert len(results)==576
    doc = dict(inputs=sources(),electrical=files,results=results,release=False,hardware_verified=False)
    text = json.dumps(doc, allow_nan=False, separators=(",",":"))+"\n"
    if check:
        assert read(OUT)==json.loads(text)
    else:
        OUT.write_text(text)
    print("loads_b.py", len(results), "electrical records", sha(OUT)[:14], flush=True)


if __name__ == "__main__":
    assert __debug__
    run(Path(sys.argv[1]), "--check" in sys.argv)
