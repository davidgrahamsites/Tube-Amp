"""Solve the isolated C material and board loads. Use the B numerical methods with C inputs."""
from contextlib import contextmanager,ExitStack
from pathlib import Path
from unittest.mock import patch
import sys,gc
import numpy as np
import model_c as m
from model_c import E,B,BOARD,read,sha
import loads_b as loads
import material_b as mat
import trays_b as trays
B_E=B/"analysis/evidence"
identity_b=mat.identity


def identity():
    inputs=identity_b()
    assert inputs[BOARD.name]==sha(BOARD)
    return {**inputs,**{p.name:sha(p) for p in map(Path,[__file__,m.__file__])}}


@contextmanager
def adapted():
    with m.native(),ExitStack() as s:
        m.identify()
        for module in (loads.wires,loads,mat,trays):
            s.enter_context(patch.object(module,"E",E))
            if hasattr(module,"BOARD"):
                s.enter_context(patch.object(module,"BOARD",BOARD))
        files=[BOARD if p==B/"board"/BOARD.name else p for p in loads.FILES]
        assert BOARD in files and not any(B/"board" in p.parents for p in files)
        s.enter_context(patch.object(loads,"FILES",files+[Path(__file__),Path(m.__file__)]))
        s.enter_context(patch.object(loads,"identify",m.identify))
        s.enter_context(patch.object(loads,"OUT",E/"board-loads.json"))
        s.enter_context(patch.object(mat,"identity",identity))
        yield


def grids(work,check):
    for thin in (False,True):
        mode="thin" if thin else "nominal"
        name=f"material-{mode}.json"
        with mat.adapted():
            mat.common.make(work/"carrier-b",thin,check)
        current,old=(read(folder/name) for folder in (E,B_E))
        assert current["inputs"]==identity()
        assert current["plated"]==old["plated"]==85
        assert current["core_mm2"]==old["core_mm2"]
        delta=np.subtract(current["layers_mm2"],old["layers_mm2"])
        assert np.allclose(delta[1:],0,atol=1.e-7) and 3.2<delta[0]<3.9
        if not thin:
            assert abs(delta[0]-read(m.PROOF/"geometry.json")["front_copper_change_mm2"])<1.e-6
        b,_,_=m.n.build(thin)
        for step in mat.common.H:
            grid=mat.common.solid.Grid.create("T05",mat.load(work,thin,step),0)
            pads=mat.terminals(b,grid)
            assert all(abs(weights.sum()-1)<1.e-10 for _,weights in pads.values())
            del grid
        print("thermal_c.py",mode,delta.tolist(),len(pads),"checked" if check else "saved",flush=True)


if __name__=="__main__":
    assert __debug__
    work=m.Cache(sys.argv[1])
    check="--check" in sys.argv
    with adapted():
        for task in sys.argv[2:]:
            if task=="--check":continue
            if task=="grids":grids(work,check)
            elif task=="loads":loads.run(work,check)
            else:
                mode,step,env=task.split(":")
                assert mode in ("nominal","thin") and float(step) in trays.STEPS and env in mat.plate.AIR
                trays.run(work,mode,float(step),env,check)
            print("thermal_c.py",task,"verified" if check else "complete",flush=True)
            gc.collect()
