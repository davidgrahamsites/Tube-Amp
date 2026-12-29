"""Route both closed controls through their own B pads. Keep unissued resistor trials separate."""
import sys
from pathlib import Path
from math import fsum
import numpy as np
import native_b as native
import material_b
import heat_load as first
import candidate

D = first.D
SOURCE = native.CARRIER.parent / "revision-b/control-margin/results.json"
RECORD = native.read(SOURCE)
OPTIONS = {k: v["dc"]["R10_R13_R15_ohm"] for k, v in RECORD["cases"].items()}
assert OPTIONS["B"] == [100000, 22000, 43200]
assert not RECORD["release"] and not RECORD["hardware_verified"]
close = first.support.close


def dc_state(code, stress, supply, ideal=False):
    condition = D["control"]["control"]["assumptions"]
    factor = .99 if stress else 1.
    sink = condition["high_sink_uA"]*1.e-6 if stress else 0.
    contact = 0. if ideal else condition["contact_ohm"][int(stress)]
    a, b, c = OPTIONS[code]
    r = {k: v*factor for k, v in {8:100000, 9:100000, 10:a, 11:100000, 12:33000,
                                  13:b, 14:100000, 15:c, 16:33000}.items()}
    # ENABLE contact supplies R10 and the R11, R12 divider. MODE_BD stays on the local rail.
    series = r[11]+r[12]
    cmd = (supply-contact*sink*r[12]/series) / (1+contact*(1/r[10]+1/series))
    i10, i11 = cmd/r[10], (cmd+sink*r[12])/series
    i12 = i11-sink
    j4 = i10+i11
    close(j4*contact, supply-cmd)
    sd = i12*r[12]
    i8 = (supply+sink*r[16])/(r[8]+r[16])
    i16 = i8-sink
    mode = i16*r[16]
    # PLAY pulls the command low. Hold low-state pin bias at zero in the heat calculation.
    play = (supply*contact)/(r[13]+contact+r[13]*contact/(r[14]+r[15]))
    i13, i14 = (supply-play)/r[13], play/(r[14]+r[15])
    j5 = i13-i14
    mute = i14*r[15]
    close(j5*contact, play)
    assert min(sd, mode)>2. and mute<.8
    resistors = {8:i8, 9:0., 10:i10, 11:i11, 12:i12, 13:i13, 14:i14, 15:i14, 16:i16}
    losses = {"R"+str(k): r[k]*v*v for k,v in resistors.items()}
    pin = (sd+mode)*sink
    outside = (j4*j4+j5*j5)*contact
    total = j4+i8+i13
    close(total*supply, fsum(losses.values())+pin+outside)
    return dict(loss=losses, branches=resistors, pin_W=pin, outside_W=outside, current_A=total,
                V=dict(SDZ=sd, MUTE=mute, MODSEL=mode), sink=sink, j4=j4, j5=j5)


def adjusted(row, stress, code):
    baseline = first.support.scenario(D, row, stress)
    current = dc_state(code, stress, baseline["rail_V"])
    heat = dict(baseline["support_W"], **current["loss"])
    rail = baseline["support_rail_A"]-baseline["control_A"]+current["current_A"]
    chip = baseline["U2_signal_input_W"]+current["pin_W"]
    total = fsum(heat.values())
    close(15*rail+baseline["J1_import_W"], total+chip+current["outside_W"])
    assert len(heat) == 61 and min(heat.values()) >= 0
    result = dict(baseline, support_W=heat, support_rail_A=rail, support_total_W=total,
                  control_A=current["current_A"], control_V=current["V"],
                  J4_A=current["j4"], J5_A=current["j5"], U2_control_input_W=current["pin_W"],
                  U2_pin_W=chip, external_contacts_W=current["outside_W"])
    if code == "B":
        reference = candidate.board_trial(D, baseline)
        for k in ("support_W","control_V"):
            for name, watts in result[k].items():
                close(watts, reference[k][name])
        for k in ("J4_A","J5_A","U2_pin_W","external_contacts_W","support_rail_A","control_A"):
            close(result[k], reference[k])
    return result, current


def currents(reader, op, ctrl, row):
    # Reuse phasors for U1. Replace the four command paths and add the pin-12 shunt.
    values = first.lm.steady(reader, op, row)
    r, v = ctrl["branches"], ctrl["sink"]
    def set_flow(k, entries):
        terminals = reader.items[k].terminals
        assert set(entries) <= set(terminals)
        col = np.array([entries.get(t,0.) for t in terminals])
        values[k] = np.outer(col, col)
    set_flow("SD_CMD", {"R10.1":r[10], "R11.1":r[11]})
    set_flow("SDZ", {"R12.1":r[12], "U2.2":v})
    set_flow("MODE_BD", {"R8.2":-r[8], "U2.1":v})
    set_flow("MUTE_CMD", {"R13.2":-r[13], "R14.1":r[14]})
    set_flow("MUTE", {"R15.1":r[15], "U2.12":0.})
    return values


def test():
    intent = native.identify()
    assert [intent["R"+str(k)]["value"] for k in range(8,17)] == [
            "100k","100k","100k","100k","33k","22k","100k","43.2k","33k"]
    for name in OPTIONS:
        for stress in (False, True):
            supply = 15.75 if stress else 15.
            doc = RECORD["cases"][name]["dc"]["high" if stress else "nominal"]
            row = dc_state(name, stress, supply, True)
            close(supply*row["current_A"], doc["total_mW"]/1000)
            for k, v in row["loss"].items():
                close(v, doc["R_mW"].get(k,0)/1000)
            case, _ = adjusted(None, stress, name)
            print("closed_b.py", name, stress, "controls at 15 V, mW", 15000*case["control_A"])


if __name__ == "__main__":
    assert __debug__
    test()
