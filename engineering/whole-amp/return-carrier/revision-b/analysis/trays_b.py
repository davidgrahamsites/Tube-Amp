"""Check the four B control options on the same copper under steady repeat loads."""
from pathlib import Path
import sys
import json
import gc
import numpy as np
import material_b as geom
import loads_b as heat
from native_b import E, read, sha, build
from material_b import plate

STEPS=(1.,.5,.25,.125)
CACHE = "carrier-b/carrier-thermal"


def receipt(mode, step, env):
    return E / f"tray-{mode}-{step:g}-{env}.json"


def select(rows,mode,step,env):
    if step==1:
        return set(rows)
    guide = read(receipt(mode,1.,env))["results"]
    assert set(guide)==set(rows)
    keep = set()
    for code in heat.MODES:
        names = [k for k,v in rows.items() if v["controls"]==code]
        hot = max(names,key=lambda k:guide[k]["peak_C"])
        keep.add(hot)
        if step >= .25:
            # Compare the same limiting high, idle, driver, and remote bypass paths.
            for signal,khz,feed,stress in (("idle",424,"C20",False),("bound-high",424,"C20",True),
                    ("bound-low",376,"C20",False),("bound-low",376,"C24",True)):
                keep.add(heat.name(mode,signal,khz,feed,stress,code))
    assert keep <= set(rows)
    return keep


def metadata(mode,step,env):
    assert mode in ("thin","nominal") and step in STEPS
    paths = [Path(__file__),Path(plate.__file__),heat.OUT,E/("material-"+mode+".json")]
    if step < 1.:
        paths.append(receipt(mode,1,env))
    return dict(mode=mode,step_mm=step,environment=env,air_C=plate.AIR[env][0],
                h_W_m2K=list(plate.AIR[env][1:]),inputs={p.name:sha(p) for p in paths},
                geometry=geom.identity(),release=False,hardware_verified=False)


def verify(work,mode,step,env,rows):
    path = receipt(mode,step,env)
    doc = read(path)
    results, peak = doc.pop("results"), doc.pop("hottest")
    assert doc == metadata(mode,step,env)
    assert set(results)==select(rows,mode,step,env)
    assert peak==max(results,key=lambda k:results[k]["peak_C"])
    for key,r in results.items():
        assert abs(r["total_W"]-rows[key]["total_board_W"])<1.e-8
        assert abs(r["total_W"]-sum(r["faces_W"].values()))<1.e-7
        assert r["minimum_C"] >= doc["air_C"] and r["max_residual_W"]<1.e-8
        assert r["max_C"] == r["peak_C"] >= max(z["peak_C"] for z in r["terminals"].values())
        assert len(r["terminals"])==57
    if step==.25:
        with np.load(work/CACHE/(path.stem+".npz"),allow_pickle=False)as cache:
            assert set(cache.files)=={k+t for k in results for t in ("_temp","_flow")}
            for k,r in results.items():
                assert abs(float(np.nanmax(cache[k+"_temp"]))-r["peak_C"]) < .00001
                np.testing.assert_allclose(np.nansum(cache[k+"_flow"],axis=(1,2),dtype=float),
                                           [x["net_W"] for x in r["through"]],atol=1.e-6)
    print("trays_b.py verified",path.stem,len(results),peak,round(results[peak]["peak_C"],4),flush=True)


def inputs(work,thin,step,chosen,rows):
    # Finish projecting the current before assembling a large thermal matrix.
    reader = heat.wires.open_reader(work,thin)
    assert read(heat.OUT)["electrical"].items() >= reader.files.items()
    tiles = {}
    for item in heat.sweep(work,reader,chosen):
        assert json.loads(json.dumps(item.detail))==rows[item.name]
        source = item.tiles(reader)
        # The source tiles occupy the same positions in every cooling run.
        tiles[item.name] = source[source[:,4]>0]
    assert set(tiles)==chosen
    return tiles


def solve(work,mode,step,env,rows):
    path = receipt(mode,step,env)
    stamp = metadata(mode,step,env)
    thin = mode=="thin"
    chosen = select(rows,mode,step,env)
    # Coarse loads are streamed. Keep only selected tile sets for the finer grids.
    streamed = step>=1.
    if streamed:
        reader = heat.wires.open_reader(work,thin)
        assert read(heat.OUT)["electrical"].items() >= reader.files.items()
        def source():
            for item in heat.sweep(work,reader,chosen):
                assert json.loads(json.dumps(item.detail))==rows[item.name]
                yield item.name,item.tiles(reader)
    else:
        projected = inputs(work,thin,step,chosen,rows)
        def source():
            yield from projected.items()
    spec = geom.load(work,thin,step)
    board,_,_ = build(thin)
    grid = geom.common.solid.Grid.create("T05",spec,0)
    contacts = geom.terminals(board,grid)
    del board,grid
    gc.collect()
    model = plate.Plate(spec,env,contacts)
    results, saved = {}, {}
    seed = None
    for n,(key,tiles) in enumerate(source(),1):
        rhs = model.inputs(rows[key],tiles)
        rec,seed,temp,flow = model.calculate(rhs,seed)
        rec["peak_C"] = rec["max_C"]
        for ref,(nodes,weight) in contacts.items():
            value = dict(mean_C=float(model.air+seed[nodes]@weight),peak_C=float(model.air+np.max(seed[nodes])))
            if ref in rec["terminals"]:
                assert rec["terminals"][ref]==value
            rec["terminals"][ref] = value
        results[key]=rec
        if step==.25:
            saved[key+"_temp"]=temp.astype(np.float32)
            saved[key+"_flow"]=flow.astype(np.float32)
        if step<1. or n%36==0:
            print("trays_b.py case",path.stem,n,len(chosen),key,round(rec["max_C"],4),flush=True)
        del rhs,temp,flow
    assert set(results)==chosen and metadata(mode,step,env)==stamp
    if saved:
        np.savez_compressed(work/CACHE/(path.stem+".npz"),**saved)
    stamp.update(results=results,hottest=max(results,key=lambda k:results[k]["peak_C"]))
    path.write_text(json.dumps(stamp,allow_nan=False,separators=(",",":"))+"\n")


def run(work,mode,step,env,check):
    load = read(heat.OUT)
    assert load["inputs"]==heat.sources()
    rows = {k:r for k,r in load["results"].items() if r["foil"]==mode}
    assert len(rows)==288
    if not check and not receipt(mode,step,env).exists():
        solve(work,mode,step,env,rows)
    gc.collect()
    verify(work,mode,step,env,rows)


if __name__=="__main__":
    assert __debug__
    for item in sys.argv[2:]:
        if item=="--check":
            continue
        mode,pitch,env=item.split(":")
        run(Path(sys.argv[1]),mode,float(pitch),env,"--check" in sys.argv)
        gc.collect()
