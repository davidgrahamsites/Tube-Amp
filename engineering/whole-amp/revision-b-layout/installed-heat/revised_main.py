"""Use the latch-corrected Main drawing in the established six-layer and port solvers."""
import sys,json
from pathlib import Path
from contextlib import contextmanager,ExitStack
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path[:0]=[str(L/'lid-room')]
import main_grid as grid
import main_paths as paths
import main_ground as ground
from main_grid import sha,read,mesh,HOLD
NATIVE=L/'mated-review/main/Main_B.kicad_pcb'
CHECK=E/'project.json'
GEO=E/'main-geometry.json'
AUDIT=E/'main-audit.json'
STACK=E/'main-stack.json'
BASE_FILES=grid.inputs


def verify():
    geo,audit=read(GEO),read(AUDIT)
    root=read(CHECK)
    assert root['replay']and root['candidate']['main/Main_B.kicad_pcb']==sha(NATIVE)
    assert root['trials']['main']==sha(grid.REVIEW)
    assert all(sha(L/p)==v for p,v in audit['inputs'].items())
    assert audit['pcb_hash']==geo['pcb_hash']==sha(NATIVE)==root['boards']['main']['board_hash']
    assert (audit['numbered_pads'],audit['all_pads'])==(338,374)
    assert geo['edge_circles']==read(grid.OLD)['openings']['circles_mm']
    assert geo['unchanged_rows_from']==read(grid.REVIEW)['readback']['board_hash']
    assert all(not row[k] for row in (root,geo,audit)for k in HOLD)
    return geo,audit


def inputs():
    files=[CHECK,Path(__file__),GEO,AUDIT,grid.OLD,grid.REVIEW,L/'current/adapter.py',
        Path(grid.__file__),Path(grid.vm.__file__),Path(mesh.__file__),L/'lid-room/leads.py']
    return {str(k.relative_to(L)):sha(k)for k in files}


@contextmanager
def mode():
    revised=dict(verify=verify,inputs=inputs,E=E,GEO=GEO,AUDIT=AUDIT,BOARD=NATIVE,STACK=STACK,
        PATHS=E/'main-paths.json',TABLE=E/'main-paths.npz',PLANE=E/'main-ground.json')
    with ExitStack()as pool:
        for mod in (grid,paths,ground):
            pool.enter_context(patch.multiple(mod,**{k:v for k,v in revised.items()if hasattr(mod,k)}))
        yield


def run(folder,choice,test):
    with mode():
        verify()
        if choice=='grid':
            stage=folder/'board/mated'
            if not test:grid.build(stage)
            print('revised_main.py grid',grid.check(stage)['actual_gain_mm2'],flush=True)
        elif choice=='paths':
            if not test:paths.build()
            data=paths.validate(True)
            print('revised_main.py paths',len(data['groups']),[k for k,r in data['branches'].items()
                  if not r['within_copper_budget']],flush=True)
        else:
            assert choice=='plane'
            paths.validate()
            if not test:ground.build(folder)
            ground.confirm(read(ground.PLANE))


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),sys.argv[2],'--check'in sys.argv)
