"""Compare the complete reference and trial Power ground planes at the same grid width."""
from pathlib import Path
import gc,json,sys,resource
from capture_board import board,check,L,E,read,sha,OLD,META
sys.path.insert(0,str(L/"current"))
from adapter import load_board,finish,version
import plane
from ground_store import storage
from capture_board import staging
REF=L/"clearance/evidence/power-plane.json"
KEYS=("net","source","sink","calculation_A","allocated","full_plane")


def manifest():
    rec=check()
    ref=read(REF)
    assert ref["pcb_hash"]==sha(OLD) and ref["solver_hash"]==sha(Path(plane.__file__))
    assert ref["revision"]==version() and ref["group"]["grid_mm"]==.075
    return dict(inputs={p.name:sha(p) for p in (Path(__file__),Path(__file__).with_name('ground_store.py'),Path(plane.__file__),META,REF,L/"current/adapter.py",
               L/"current/dissipation.py",L/"current/foil.py")},revision=ref["revision"],
               source=rec["source"],trial=rec["trial"],release=False,hardware_verified=False)


def output(key,um):
    assert key in ("source","trial") and um==75
    return E/f"ground-{key}-{um}.json"


def run(key,um,path):
    stamp=manifest()
    assert sha(path)==stamp[key]
    print("ground_trial.py",key,um,"µm, start",flush=True)
    b=load_board(path)
    assert len(b.stackup.copper)==8 and not b.warnings and not b.stackup.defaults_used
    with storage(staging.CACHE):
        rec=plane.trial(finish(b),"power",um/1000)
    assert not rec["warnings"],rec["warnings"]
    assert manifest()==stamp
    data=dict(**stamp,tag="power",pcb_hash=stamp[key],solver_hash=stamp["inputs"]["plane.py"],group=rec)
    output(key,um).write_text(json.dumps(data,separators=(",",":"),allow_nan=False)+"\n")
    print("ground_trial.py peak MiB",round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1048576),flush=True)


def verify(key,um):
    rec=read(output(key,um))
    assert all(rec[k]==v for k,v in manifest().items()) and rec["pcb_hash"]==rec[key]
    s=rec["group"]
    base=read(REF)["group"]
    assert all(s[k]==base[k]for k in KEYS)
    assert s["grid_mm"]==um/1000 and not s["warnings"]
    assert s["residual"]<1.e-6 and abs(s["omitted_fraction"])<.0005
    assert abs(s["watts"]-s["mohm"]*.001*s["calculation_A"]**2)<1.e-6*s["watts"]
    print("ground_trial.py",key,um,s["source"],s["sink"],round(s["mohm"],8),s["residual"],flush=True)


if __name__=="__main__":
    assert __debug__
    for k in sys.argv[1:]:
        if k=="--check":continue
        key,value=k.split(":")
        h=int(value)
        if "--check" not in sys.argv:
            if key=="source":run(key,h,OLD)
            else:
                with board() as p:run(key,h,p)
        verify(key,h)
        gc.collect()
