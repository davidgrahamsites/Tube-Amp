"""Apply independently solved rail currents to the sealed B geometry. Keep every drive separate."""
from pathlib import Path
from itertools import product
import gc,json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
E=HERE/"evidence"
D=HERE.parent
R=D.parent/"revision-b/rail-drive"
sys.path.insert(0,str(R))
import rail_drive as rd
from rail_drive import sha,read
import material_b as mat
import native_b as native
from material_b import plate

MODE=("nominal","thin")
PITCH=(1.,.5,.25,.125)
CONTACTS=("base","stress","ideal")
PROBES=("U1","U2","R3","R4","R6","R10","R13","R14","R15","R16","L1","L2","C17","C18","C20","C24")


def file(drive,endpoint,khz,mode,env,h):
    return E/f"load-{drive}-{endpoint}-{khz}-{mode}-{env}-{h:g}.json"


def cases(drive):
    for c,source,control in product(CONTACTS,rd.wires.SOURCES,rd.NAMES):
        if c=="ideal" and drive=="reference":continue
        yield f"{control}-{source}-{c}",dict(feed=source,controls=control,contact=c)


def choose(scan,params):
    drive,endpoint,khz,mode,env,h=params
    if h==1:return set(scan)
    guide=read(file(drive,endpoint,khz,mode,env,1.))["results"]
    assert set(scan)==set(guide)
    hot=set()
    for group in rd.NAMES:
        labels=[k for k in scan if k.startswith(group+"-")]
        for node in ("U2","R10","R13"):
            hot.add(max(labels,key=lambda k:guide[k]["terminals"][node]["peak_C"]))
    return hot


def stamp(params):
    drive,endpoint,khz,mode,env,h=params
    assert mode in MODE and env in plate.AIR and h in PITCH
    paths=[Path(__file__),Path(mat.__file__),Path(plate.__file__),Path(native.__file__),rd.model.OUT,
            native.E/f"material-{mode}.json",native.PROOF/"seal.json",*rd.CODE]
    if drive in rd.INPUTS:
        paths+=[rd.direct_path(endpoint,khz,drive),R/f"command-{endpoint}-{drive}.json"]
    if h<1:paths+=[file(drive,endpoint,khz,mode,env,1.)]
    return dict(board_sha256=sha(native.BOARD),drive=drive,endpoint=endpoint,khz=khz,mode=mode,air=env,
            boundary=list(plate.AIR[env]),step_mm=h,rail_V=15. if drive=="reference" else rd.VHIGH,
            inputs={str(p.relative_to(D.parent)):sha(p) for p in paths},release=False,hardware_verified=False)


def assemble(work,params,chosen,scan):
    drive,endpoint,khz,mode,env,h=params
    reader=rd.open_reader(work,thin=mode=="thin")
    blocks=[]
    for label,q in scan.items():
        if label not in chosen:continue
        rec=rd.record(work,reader,drive=drive,endpoint=endpoint,khz=khz,**q)
        info=rec.detail
        arrays=rec.tiles(reader)
        assert abs(info["copper_W"]-arrays[:,4].sum())<1.e-9
        assert abs(sum(info["parts_W"].values())+info["copper_W"]-info["total_board_W"])<1.e-9
        blocks.append((label,info,arrays[arrays[:,4]>0]))
    return blocks


def calculate(work,params,blocks):
    drive,endpoint,khz,mode,env,h=params
    thin=mode=="thin"
    spec=mat.load(work,thin,h)
    b,_,_=native.build(thin)
    grid=mat.common.solid.Grid.create("T05",spec,0)
    contacts=mat.terminals(b,grid)
    assert len(contacts)==57
    del grid,b
    gc.collect()
    model=plate.Plate(spec,env,contacts)
    seed=None
    records={}
    for label,info,tiles in blocks:
        rec,seed,temps,flows=model.calculate(model.inputs(info,tiles),seed)
        parts={}
        for ref in PROBES:
            j,p=contacts[ref]
            parts[ref]=dict(mean_C=float(model.air+seed[j]@p),peak_C=float(model.air+max(seed[j])),
                            watts=info["parts_W"][ref])
        rec.update(terminals=parts,rail_A=info["active_rail_A"],copper_W=info["copper_W"])
        assert len(flows)==3 and abs(np.nanmax(temps)-rec["max_C"])<1e-8
        records[label]=rec
        del temps,flows
    return records


def run(work,params,verify):
    key=stamp(params)
    path=file(*params)
    scan=dict(cases(params[0]))
    chosen=choose(scan,params)
    blocks=assemble(work,params,chosen,scan)
    gc.collect()
    if not verify:
        results=calculate(work,params,blocks)
        assert stamp(params)==key
        path.write_text(json.dumps(dict(**key,results=results),separators=(",",":"),allow_nan=False)+"\n")
    proof=read(path)
    rows=proof.pop("results")
    assert proof==key and set(rows)==chosen
    for name,info,tiles in blocks:
        r=rows[name]
        assert abs(sum(r["faces_W"].values())-r["total_W"])<1e-7
        assert abs(r["total_W"]-info["total_board_W"])<1.e-9 and r["max_residual_W"]<1.e-7
        assert abs(r["copper_W"]-tiles[:,4].sum())<1.e-9 and r["rail_A"]==info["active_rail_A"]
        assert len(r["through"])==3
        for v in r["through"]:
            assert abs(v["down_W"]-v["up_W"]-v["net_W"])<1.e-7
        for ref,p in r["terminals"].items():
            assert p["watts"]==info["parts_W"][ref] and plate.AIR[key["air"]][0]<p["mean_C"]<=p["peak_C"]+1e-9
            assert p["peak_C"]<=r["max_C"]+1.e-9
    worst=max(rows,key=lambda k:rows[k]["max_C"])
    print("solve_rail.py",path.stem,"verified" if verify else "solved",len(rows),worst,round(rows[worst]["max_C"],5),flush=True)


if __name__=="__main__":
    assert __debug__
    work=Path(sys.argv[1])
    for part in sys.argv[2:]:
        if part=="--check":continue
        drive,endpoint,khz,mode,env,step=part.split(":")
        run(work,(drive,endpoint,int(khz),mode,env,float(step)),"--check" in sys.argv)
        gc.collect()
