"""Compare selected-port loss in the full GND maps and exact forward branch records."""
import argparse
from math import hypot
from hv_source import BASE,REF,RESULT,read,sha
from hv_build import GEO,save
from hv_transfer import TARGET,ground_record
from hv_losses import verify,originals


def polarity(label,a,b,current):
    # A purely resistive link model is linear. Reversing the stimulus reverses V,
    # preserves R, and preserves I²R in every link. No second solve is implied.
    return dict(port=label,calculation_A=current,old_mohm=a,new_mohm=b,delta_mohm=b-a,
                delta_percent=100*(b/a-1),new_signed_mV=[current*b,-current*b],
                new_for_either_sign_W=current**2*b/1000,change_W=current**2*(b-a)/1000)


def local(group,parts):
    centers = {}
    for ref in ("C29","C30","J1106","J1107","D3","D4","D5","D6","D510","D511"):
        for number,net,x,y,*_ in parts[ref]["pads"]:
            if number:
                tag = ref+"."+number
                assert tag not in centers
                centers[tag] = [net,x,y]
    regions = {}
    for tag,(net,x,y) in centers.items():
        plane = [0.]*8
        barrel = 0.
        for layer,i,j,power in group["tile_W"]:
            if hypot(.5*(i+.5)-x,.5*(j+.5)-y)<=6.:
                plane[layer] += power
        for layer,u,v,power in group["hole_W_by_layer"]:
            if hypot(u-x,v-y)<=6.:
                barrel += power
        regions[tag] = dict(net=net,x_mm=x,y_mm=y,hole_W=barrel,foil_W=plane,
                            total_W=sum(plane)+barrel)
    return regions


def compare():
    raw = verify()
    data = read(GEO)
    previous = read(REF/TARGET)
    assert previous["pcb_hash"]==BASE and read(REF/GEO.name)["parts"]==data["parts"]
    new = ground_record(data["pcb_hash"])
    old = previous["group"]
    assert old["calculation_A"]==new["calculation_A"]==.01
    assert old["source"]=="J1107.1" and old["sink"]=="C29.2"
    ground = polarity([old["source"],old["sink"]],old["mohm"],new["mohm"],.01)
    signals = {}
    for name,original in originals().items():
        rows = []
        for a,b in zip(original["paths"],raw["groups"][name]["paths"]):
            rows.append(polarity([a["source"],a["sink"]],a["reduced"]["mohm"],
                                 b["reduced"]["mohm"],original["amp"]))
        signals[name] = rows
    return dict(inputs={f:sha(RESULT/f) for f in (TARGET,"local-losses.json",GEO.name)},
        earlier_ground=sha(REF/TARGET),ground=ground,signals=signals,
        old_GND_regions=local(old,data["parts"]),new_GND_regions=local(new,data["parts"]),
        old_omitted_W=old["watts"]*old["omitted_fraction"],new_omitted_W=new["watts"]*new["omitted_fraction"],
        limits=["Each drive current is an independent test. Do not add different trials.",
                "Reverse signs follow from passive linear V = IR. One numerical solve per drive.",
                "The selected ground path is J1107.1 to C29.2. J1106.3 belongs to B_RAW.",
                "Regions count 0.5 mm tile centers and barrel centers within 6 mm. They may overlap.",
                "The planes omit only the recorded small-loss tails. No thermal solution."],
        release=False,hardware_verified=False)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    report = compare()
    out = RESULT/"return.json"
    if cli.parse_args().record:
        save(out,report)
    assert read(out)==report
    print("hv_returns.py  /  GND",report["ground"])
    for key in ("J1107.1","C29.2","C30.2"):
        print(key,report["old_GND_regions"][key]["total_W"],report["new_GND_regions"][key]["total_W"])

