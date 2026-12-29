"""Measure the revised ground on the full plane before retaining any KiCad drawing."""
from return_trial import BASE,E,HERE,L,sha,inspect,TARGET,HOLD
import sys,json
from pathlib import Path
import film_ground as parent
from film_ground import plane,finish,load_board,storage,read,version
CTRL=parent.PLANE
FILE=E/'ground.json'


def header(path):
    inspect()
    assert sha(TARGET)==BASE==read(CTRL)['pcb_hash']
    files=[CTRL,Path(plane.__file__),Path(__file__),HERE/'return_trial.py',L/'can-performance/ground_store.py']
    return dict(prior=BASE,pcb_hash=sha(path),revision=version(),solver_hash=sha(Path(plane.__file__)),
        inputs={str(f.relative_to(L)):sha(f)for f in files},tag='power',**HOLD)


def check(group):
    old=read(CTRL)['group']
    assert all(group[k]==old[k]for k in ('net','source','sink','grid_mm','calculation_A','allocated','full_plane'))
    assert group['grid_mm']==.075 and group['full_plane'] and not group['warnings']
    assert group['residual']<1.e-6 and abs(group['omitted_fraction'])<.0005
    assert abs(group['watts']-group['mohm']*.001*group['calculation_A']**2)<group['watts']*1.e-6
    print('return_plane.py',old['mohm'],group['mohm'],group['residual'],flush=True)


def run(folder,verify):
    path=folder/'board/return/PowerControl_B.kicad_pcb'
    expected=header(path)
    if not verify:
        b=load_board(path)
        assert not b.warnings and not b.stackup.defaults_used and len(b.vias)==77
        assert len(b.edge.interiors)==17 and b.stackup==load_board(TARGET).stackup
        with storage(folder):
            group=plane.trial(finish(b),'power',.075)
        check(group)
        assert expected==header(path)
        FILE.write_text(json.dumps(dict(**expected,group=group),sort_keys=True,allow_nan=False)+'\n')
    d=read(FILE)
    assert all(d[k]==v for k,v in expected.items())
    check(d['group'])


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),'--check'in sys.argv)
