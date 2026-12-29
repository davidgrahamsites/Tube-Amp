"""Check FB-512 independent AC pilot start and cold rearm."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import bootstrap

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"evidence/limits.json"
DEST=HERE/"evidence/pilot.json"


def run():
    model=bootstrap.obtain()
    source=json.loads(BASE.read_text())
    branches=bootstrap.fuse(model,source)
    rail=bootstrap.supply()
    startup=bootstrap.powerup()
    assert startup["fresh"]==20 and startup["blocked"]==700
    assert model["max_refined_difference"]<.005
    assert branches[1]["with_AUX"][0]["spare_A2s"]<0
    for b in branches:
        v=b["with_AUX"][1]
        assert v["cutoff"]==28.5 and v["single_ok"] and v["spare_A2s"]>1.
        assert max(b["modules_A2s"])<b["low_fuse_budget"]
        assert max(b["modules_A2s"])*4>b["low_fuse_budget"] or b["line_V"]==120
    # 35.75 ms at a constant 150 mA. Do not charge with gate power already on.
    hold_charge=(rail["total_A"]-.8+.15)*max(rail["static_V"])
    assert hold_charge<rail["allocated_W"] and rail["demand_W"]>rail["at_70C_W"]
    return dict(hardware_verified=False,upstream=sha256(BASE.read_bytes()).hexdigest(),
                model_hash=sha256(bootstrap.MODEL.read_bytes()).hexdigest(),input=model,
                fuses=branches,dc=rail,power_on=startup,charging_W=hold_charge,
                extra_heat_W=16+max(b["pair_resistor_heat_W"] for b in branches),
                rolling_trip_A2s=28.5)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--save",action="store_true")
    a=run()
    data=json.dumps(a,allow_nan=False,indent=1,default=float)+"\n"
    if cli.parse_args().save:
        DEST.write_text(data)
    if DEST.read_text()!=data:
        raise SystemExit("Result or upstream source changed.")
    print(a["dc"],a["power_on"],a["charging_W"],a["extra_heat_W"])
    print([b["with_AUX"][1] for b in a["fuses"]])

