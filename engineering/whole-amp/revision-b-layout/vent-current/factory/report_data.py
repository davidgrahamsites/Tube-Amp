"""Read only signed copper maps. Compare matched loads across the three Main layouts."""
from pathlib import Path
import argparse
import numpy as np
from wide_sources import (BASE,CENTER,E,FIRST,HERE,OUT,TARGET,read,sha,write)

NAME = "comparison.json"


def coefficients(folder,net):
    groups = read(folder/"main-ports.json")["groups"]
    a = np.asarray(groups[net]["terminal_ohm"])
    vec = np.zeros(len(a))
    if net=="COIL_CH":
        vec[:] = 1.
    else:
        assert net=="B_PRE"
        vec[0] = 1.
    return float(vec@a@vec)*1000.


def one(folder,identity):
    assert read(folder/"main-geometry.json")["pcb_hash"]==identity
    ports = read(folder/"main-ports.json")
    assert ports["pcb_hash"]==identity and ports["basis_file_hash"]==sha(folder/"main-ports.npz")
    refs = read(folder/"main-branches.json")["groups"]
    foil = read(folder/"main-foil.json")["groups"]
    ground = read(folder/"main-plane.json")["group"]
    assert ground["grid_mm"]==.075 and ground["full_plane"]
    assert (ground["source"],ground["sink"])==("JM903.2","C901.2")
    probes = {name:[r["source"],r["sink"],r["mohm"]] for name,r in foil.items() if name in NETWORKS}
    result = dict(pcb_hash=identity,coil_pair_mohm=coefficients(folder,"COIL_CH"),
        B_PRE_first_mohm=coefficients(folder,"B_PRE"),ground_mohm=ground["mohm"],
        ground_tiles=len(ground["tile_W"]),ground_omitted_fraction=ground["omitted_fraction"],
        worst_mohm={k:refs[k]["worst_mohm"] for k in ("COIL_CH","B_PRE")},
        branch_mohm={k:{q["sink"]:[q["nominal"]["mohm"],q["reduced"]["mohm"]] for q in refs[k]["paths"]}
                     for k in ("COIL_CH","B_PRE")},sensitivity_mohm=probes)
    if folder==E:
        assert probes["DR_P3"][:2]==["J1003.1","R21.2"]
        result["DR_P3_aggregate_mohm"] = probes["DR_P3"][2]
    else:
        manifest = read(folder/"thermal-inputs.json")
        assert all(value==sha(folder/name) for name,value in manifest["products"].items())
        check = read(folder/"split-check.json")
        assert check["manifest_sha256"]==sha(folder/"thermal-inputs.json")
        result["signed_cases"] = sum(v["signed_cases"] for v in check["physical"].values())
        result["DR_P3_aggregate_mohm"] = 1000*check["DR_P3"]["equivalent_ohm"]
        result["same_pin_DR_P3_mohm"] = read(CENTER/"small-nets.json")["prior_pair_DR_P3"]["mohm"]
        result["vent_gaps_mm"] = [{layer:q["gap_mm"] for layer,q in v["nearest"].items()}
                                  for v in read(folder/"copper.json")["vents"]]
    result["plate_load_total_nW_at_1mA"] = result["B_PRE_first_mohm"]+result["DR_P3_aggregate_mohm"]
    return result


NETWORKS = tuple(sorted(set(read(OUT/"copper.json")["copper"]["changed"])-{"GND"}))


def comparison():
    orig,center,wide = (one(d,p) for d,p in ((E,BASE),(CENTER,FIRST),(OUT,TARGET)))
    assert orig["coil_pair_mohm"]==center["coil_pair_mohm"]
    assert wide["plate_load_total_nW_at_1mA"]==center["plate_load_total_nW_at_1mA"]
    assert all(e["worst_mohm"]["B_PRE"]<500 and e["worst_mohm"]["COIL_CH"]<250 for e in (orig,center,wide))
    changes = {}
    for start,end,key in ((orig,center,"centered_from_B1"),(center,wide,"wide_from_centered"),(orig,wide,"wide_from_B1")):
        changes[key] = {k:100*(end[k]/start[k]-1) for k in
                 ("ground_mohm","coil_pair_mohm","B_PRE_first_mohm","DR_P3_aggregate_mohm","plate_load_total_nW_at_1mA")}
    return dict(B1=orig,centered=center,wide=wide,change_percent=changes,
        method=["COIL_CH uses the same 1 A vector for both K1.16 and K2.16. Scale by current per relay squared.",
            "Plate-load example uses 1 mA total, with equal split for the two nominal resistors.",
            "Independent point probes differ from loaded signed maps. Sensitivity is not assigned dissipation."],
        inputs={str(p.relative_to(E.parent)):sha(p) for p in
            [Path(__file__),E/"main-foil.json",E/"main-ports.json",E/"main-branches.json",E/"main-plane.json",
             CENTER/"split-check.json",OUT/"split-check.json"]},hardware_verified=False,release=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    result = comparison()
    if args.record:
        write(OUT/NAME,result)
    assert read(OUT/NAME)==result
    print("report_data.py  /  percentage change",result["change_percent"])
