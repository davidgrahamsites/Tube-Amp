"""Isolate T05-C terminals, cache, identity and outputs. Reuse the same numerical methods as B."""
from pathlib import Path
from contextlib import ExitStack,contextmanager
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
C=HERE.parent
B=C.parent/"revision-b"
BOARD=C/"board/T05_Return.kicad_pcb"
E=HERE/"evidence"
PROOF=C/"evidence"
sys.path[:0]=[str(B/"analysis"),str(C)]
import native_b as n
from native_b import read,sha,base
import planes_b as planes
basis_b=n.basis


class Cache:
    def __init__(self, work):
        self.work=Path(work).resolve()
        assert C.parents[3] not in self.work.parents

    def __truediv__(self, name):
        path=Path(name)
        assert not path.is_absolute() and ".." not in path.parts
        if path.parts[0]=="carrier-b":
            path=Path("carrier-c",*path.parts[1:])
        return self.work/path


def identify():
    rec=read(PROOF/"seal.json")
    assert rec["parent"]==sha(B/"evidence/seal.json")
    for folder,field in [(C/"board","files"),(PROOF,"evidence"),(C,"sources")]:
        assert all(sha(folder/k)==v for k,v in rec[field].items())
    assert not rec["release"] and not rec["hardware_verified"]
    assert read(PROOF/"geometry.json")["board_sha256"]==sha(BOARD)
    assert base.version()==read(B/"evidence/seal.json")["proof"]["loopviz"]
    assert all(not read(PROOF/"drc.json")[k] for k in ("violations","schematic_parity","unconnected_items"))
    doc=read(PROOF/"intent.json")
    assert doc==read(PROOF/"identity.json")["components"]
    before=read(B/"evidence/intent.json")
    assert {r for r in doc if doc[r]["footprint"]!=before[r]["footprint"]}=={"R3","R4","R6","R15"}
    assert all(dict(d,footprint=before[r]["footprint"])==before[r] for r,d in doc.items())
    return doc


def basis(paths,thin):
    stamp=basis_b([__file__,*paths],thin)
    assert stamp["board"]==sha(BOARD)
    return stamp


@contextmanager
def native():
    with ExitStack() as stack:
        for module in (n,planes):
            for key,v in dict(BOARD=BOARD,E=E).items():
                stack.enter_context(patch.object(module,key,v))
        for key,v in dict(identify=identify,basis=basis,PROOF=PROOF).items():
            stack.enter_context(patch.object(n,key,v))
        yield


if __name__=="__main__":
    assert __debug__
    import gc
    check="--check" in sys.argv
    with native():
        identify()
        for p in sys.argv[2:]:
            if p=="--check":continue
            if p=="paths":
                n.copper(check)
            else:
                rail,mode,um=p.split(":")
                assert mode in ("nominal","thin") and um in ("160","80") and rail in planes.LABELS
                planes.run(Cache(sys.argv[1]),rail,mode=="thin",int(um)/1000,check)
            print("model_c.py",p,"checked" if check else "saved",sha(BOARD)[:12],flush=True)
            gc.collect()
