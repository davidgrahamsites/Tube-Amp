"""Create compact receipts on the existing 80 °C resistance maps. No heat solver is started."""
import json
import sys
from pathlib import Path
from math import isclose
from reference import compact,verify,rd

HERE=Path(__file__).resolve().parent
OUT=HERE/"results.json"


def short(item):
    r=item.detail
    return dict(name=item.name,mode=r["foil"],drive=r["kind"],endpoint=r["code"],khz=r["frequency_khz"],
                controls=r["controls"],input_peak_V=r["pedal_Vpk"],rail_V=r["rail_V"],rail_mA=1000*r["active_rail_A"],
                load_mW=1000*r["total_board_W"],foil_mW=1000*r["copper_W"],
                pins_mW=1000*r["U2_pin_W"],input_mW=1000*r["import_W"],output_mW=1000*r["pulse_output_W"],
                remaining_idle_mW=1000*r["remaining_idle_W"],outside_mW=1000*r["off_board_and_storage_W"],
                receiving_mW=1000*r["receiving_port_W"],contact_mW=1000*r["contacts_W"],
                parts_mW={f:1000*r["parts_W"][f] for f in ("U1","U2","L1","L2","C17","C18","R10","R13","R15","R16")})


def table(work,reader):
    replay=verify(work,reader)
    max_abs=0.
    samples={}
    matched={}
    peak={}
    count=0
    for item in rd.sweep(work,reader):
        r=item.detail
        assert len(r["parts_W"])==61 and min(r["parts_W"].values())>=0.
        assert r["rail_V"]==15.75 and not r["hardware_verified"] and not r["release"]
        assert abs(r["idle_envelope_W"]-.3110625)<1.e-10
        edge=abs(r["active_rail_A"]*r["rail_V"]+r["import_W"]-r["contacts_W"]-r["off_board_and_storage_W"]-
                 sum(r["parts_W"].values())-sum(r["copper_by_net_W"].values()))
        max_abs=max(max_abs,edge)
        assert edge<1.e-9
        if r["stress"] and r["ideal_contact"] and r["controls"]=="equal":
            for f in ("R10","R13"):
                assert isclose(r["parts_W"][f],15.75**2/5049,rel_tol=1.e-12)
        count+=1
        label=r["kind"]+("-fixed" if r["pedal_Vpk"]==1.35 else "-increased" if r["kind"]=="direct" else "")
        key=label+"-"+r["controls"]
        if key not in peak or peak[key]["load_mW"]<1000*r["total_board_W"]:
            peak[key]=short(item)
        if (reader.mode=="thin" and r["frequency_khz"]==424 and r["feed"]=="C20" and r["stress"]
                and r["ideal_contact"] and (r["code"] in ("idle","bound-low") or r["kind"]=="direct")):
            samples[item.name]=short(item)
        if (reader.mode=="thin" and r["kind"]=="direct" and r["code"]=="bound-low"
                and r["frequency_khz"]==424 and r["feed"]=="C20" and r["stress"]
                and not r["ideal_contact"] and r["pedal_Vpk"]==1.35):
            baseline=rd.record(work,reader,drive="reference",controls=r["controls"],contact="stress").detail
            def select(row):
                return dict(power_mW=row["total_board_W"]*1000,rail_mA=row["active_rail_A"]*1000,
                            U2_mW=row["parts_W"]["U2"]*1000,copper_mW=row["copper_W"]*1000,
                            contact_mW=row["contacts_W"]*1000,R10_mW=row["parts_W"]["R10"]*1000,
                            R13_mW=row["parts_W"]["R13"]*1000)
            matched[r["controls"]]={"15":select(baseline),"15.75":select(r)}
    assert count==24*len(list(rd.scenarios()))
    return dict(rows=count,baseline=replay,max_balance_W=max_abs,
                peaks={k:dict(name=x["name"],load_mW=x["load_mW"],rail_mA=x["rail_mA"]) for k,x in peak.items()},
                samples=samples,matched=matched)


def make(work):
    controls=rd.ROOT/"revision-b/control-margin/results.json"
    board=rd.checked()
    paths=[*rd.CODE,Path(__file__),HERE/"reference.py",rd.model.OUT,controls,
           rd.ROOT/"simulation/return-mode-current.json",rd.ROOT/"return-carrier/heat-inputs/conditions.json",
           rd.Y/"planes_b.py"]
    direct={}
    for endpoint,khz,drive in rd.scenarios(active_only=True):
        p=rd.direct_path(endpoint,khz,drive)
        paths.extend([p,HERE/f"command-{endpoint}-{drive}.json"])
        doc=rd.read(p)
        r=doc["reading"]
        direct[p.name]=dict(average_level_Vpk=r["level_Vpk"],min_Vpk=min(r["levels_Vpk"]),
            max_Vpk=max(r["levels_Vpk"]),command_error_V=doc["sample_error_V"],
            filter_A=r["watts"]["filter_A"],pulse_error_W=r["watts"]["error_W"])
    entries={str(p.relative_to(rd.ROOT)):rd.sha(p) for p in paths}
    groups={s:table(work,compact(s=="thin")) for s in ("thin","nominal")}
    return dict(scope="High local supply. Abstract contacts and existing T05-B pads only.",
        inputs=entries,board=rd.sha(rd.BOARD),electrical=board["electrical"],direct=direct,
        groups=groups,release=False,hardware_verified=False)


if __name__=="__main__":
    assert __debug__
    product=make(Path(sys.argv[1]))
    s=json.dumps(product,indent=1,allow_nan=False,sort_keys=True)+"\n"
    if sys.argv[2:]==["--save"]:
        OUT.write_text(s)
    elif len(sys.argv)>2:raise SystemExit("Unexpected option")
    assert OUT.read_text()==s
    print("summary.py",len(product["direct"]),"direct pulses")
    for label,row in product["groups"].items():
        print(label,row["baseline"],row["rows"],"high rail rows",row["max_balance_W"],"W")
