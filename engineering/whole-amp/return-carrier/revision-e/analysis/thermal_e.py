"""Verify the changed solder area and recompute the original thermal cases on the T05-E board."""
from pathlib import Path
from contextlib import contextmanager
from dataclasses import replace
from unittest.mock import patch
import sys,gc
import numpy as np
import model_e as m
from model_e import E,BOARD,read,sha
import inputs_e as inputs
sys.path.insert(0,str(m.HOME.parent/'revision-c/analysis'))
import thermal_c as common
from thermal_c import mat,loads,trays
PARENT=m.PREV/'analysis/evidence'


def terminals(board,grid):
    # The shared plate adapter queries 55 electrical contacts at a time.
    def subset(skip):
        return mat.plate.terminals(replace(board,footprints=[f for f in board.footprints if f.ref not in skip]),grid)
    front=subset({'R15','R16','R17'})
    back=subset({'R1','R2','R3'})
    for key in front.keys() & back.keys():
        assert all(np.array_equal(x,y)for x,y in zip(front[key],back[key],strict=True))
    points={**front,**back}
    assert len(points)==58 and set(points)=={p.ref for p in board.footprints if not p.ref.startswith('H')}
    return points


def verify(work,mode,step,env,rows):
    path=trays.receipt(mode,step,env)
    data=read(path)
    cases=data.pop('results')
    top=data.pop('hottest')
    assert data==trays.metadata(mode,step,env)
    assert set(cases)==trays.select(rows,mode,step,env)
    assert top==max(cases,key=lambda k:cases[k]['peak_C'])
    for key,r in cases.items():
        assert abs(r['total_W']-rows[key]['total_board_W'])<1.e-8
        assert abs(r['total_W']-sum(r['faces_W'].values()))<1.e-7
        assert r['minimum_C']>=data['air_C'] and r['max_residual_W']<1.e-8
        assert r['max_C']==r['peak_C']>=max(z['peak_C']for z in r['terminals'].values())
        assert len(r['terminals'])==58 and 'R17'in r['terminals']
    if step==.25:
        with np.load(work/trays.CACHE/(path.stem+'.npz'),allow_pickle=False)as saved:
            assert set(saved.files)=={k+t for k in cases for t in ('_temp','_flow')}
            for k,r in cases.items():
                assert abs(float(np.nanmax(saved[k+'_temp']))-r['peak_C'])<.00001
                np.testing.assert_allclose(np.nansum(saved[k+'_flow'],axis=(1,2),dtype=float),
                                            [x['net_W']for x in r['through']],atol=1.e-6)
    print('thermal_e.py checked',path.stem,len(cases),top,round(cases[top]['peak_C'],4),flush=True)


@contextmanager
def adapted():
    with patch.multiple(common,m=m,E=E,BOARD=BOARD),common.adapted():
        assert loads.E==mat.E==trays.E==E and loads.OUT==E/'board-loads.json'
        files=[*loads.FILES,Path(__file__),Path(inputs.__file__),Path(m.old.__file__)]
        with patch.multiple(loads,FILES=files,allocate=inputs.allocate),patch.object(mat,'terminals',terminals), \
             patch.object(loads.control,'currents',inputs.currents),patch.object(loads.wires,'open_reader',inputs.Reader), \
             patch.multiple(trays,build=m.build,verify=verify):
            yield


def grids(work,check):
    for thin in (False,True):
        mode='thin' if thin else 'nominal'
        name=f'material-{mode}.json'
        with mat.adapted():
            mat.common.make(work/'carrier-b',thin,check)
        current,old=(read(p/name)for p in (E,PARENT))
        assert current['inputs']==common.identity()
        assert current['plated']==old['plated']==85 and current['core_mm2']==old['core_mm2']
        delta=np.subtract(current['layers_mm2'],old['layers_mm2'])
        assert np.allclose(delta[1:],0,atol=1.e-7) and 1.4<delta[0]<1.95
        if not thin:
            assert abs(delta[0]-read(m.PROOF/'geometry.json')['front_copper_change_mm2'])<1.e-6
        board,_,_=m.n.build(thin)
        for h in mat.common.H:
            grid=mat.common.solid.Grid.create('T05',mat.load(work,thin,h),0)
            pads=mat.terminals(board,grid)
            assert all(abs(weights.sum()-1)<1.e-10 for _,weights in pads.values())
            del grid
        print('thermal_e.py',mode,delta.tolist(),len(pads),'checked' if check else 'saved',flush=True)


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
            print('thermal_e.py',task,'verified' if check else 'complete',flush=True)
            gc.collect()


if __name__=='__main__':
    assert __debug__
    main()
