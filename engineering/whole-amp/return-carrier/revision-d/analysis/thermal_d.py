"""Replay the same set of thermal loads on D to isolate the R5 land change."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import sys,gc
import numpy as np
import model_d as m
from model_d import E,BOARD,read,sha
sys.path.insert(0,str(m.C/'analysis'))
import thermal_c as previous
from thermal_c import mat,loads,trays

PARENT=m.C/'analysis/evidence'


@contextmanager
def adapted():
    with patch.multiple(previous,m=m,E=E,BOARD=BOARD),previous.adapted():
        assert loads.E==mat.E==trays.E==E and loads.OUT==E/'board-loads.json'
        assert loads.identify==m.identify and loads.BOARD==mat.BOARD==BOARD
        with patch.object(loads,'FILES',[*loads.FILES,Path(__file__)]):
            yield


def grids(work,check):
    for thin in (False,True):
        mode='thin' if thin else 'nominal'
        name=f'material-{mode}.json'
        with mat.adapted():
            mat.common.make(work/'carrier-b',thin,check)
        current,old=(read(p/name)for p in (E,PARENT))
        assert current['inputs']==previous.identity()
        assert current['plated']==old['plated']==85 and current['core_mm2']==old['core_mm2']
        delta=np.subtract(current['layers_mm2'],old['layers_mm2'])
        assert np.allclose(delta[1:],0,atol=1.e-7) and .65<delta[0]<1.1
        if not thin:
            assert abs(delta[0]-read(m.PROOF/'geometry.json')['front_copper_change_mm2'])<1.e-6
        board,_,_=m.n.build(thin)
        for h in mat.common.H:
            grid=mat.common.solid.Grid.create('T05',mat.load(work,thin,h),0)
            pads=mat.terminals(board,grid)
            assert all(abs(weights.sum()-1)<1.e-10 for _,weights in pads.values())
            del grid
        print('thermal_d.py',mode,delta.tolist(),len(pads),'checked' if check else 'saved',flush=True)


def main():
    work=m.Cache(sys.argv[1])
    check='--check' in sys.argv
    with adapted():
        for task in sys.argv[2:]:
            if task=='--check':continue
            if task=='grids':grids(work,check)
            elif task=='loads':loads.run(work,check)
            else:
                mode,step,env=task.split(':')
                assert mode in ('nominal','thin') and float(step) in trays.STEPS and env in mat.plate.AIR
                trays.run(work,mode,float(step),env,check)
            print('thermal_d.py',task,'verified' if check else 'complete',flush=True)
            gc.collect()


if __name__=='__main__':
    assert __debug__
    main()
