"""Use all Power ground copper at 0.075 mm, with disk-backed raster storage."""
from film_paths import *
from power_paths import load_board, finish
import power_ground as prior
BOARD=TARGET
PATHS=OUT
import plane,resource
sys.path.insert(0,str(L/'can-performance'))
from ground_store import storage
PLANE=E/'ground.json'
BASE_PLANE=prior.PLANE


def signature():
    base=stamp()
    assert read(BASE_PLANE)['pcb_hash']==base['prior']
    sources=[BASE_PLANE,Path(plane.__file__),Path(__file__),L/'can-performance/ground_store.py',PATHS]
    return dict(**base,ground_inputs={str(k.relative_to(L)):sha(k)for k in sources},
        solver_hash=sha(Path(plane.__file__)),tag='power',net_hash=read(PATHS)['copper']['GND'])


def confirm(record):
    old=read(BASE_PLANE)['group']
    test=record['group']
    assert all(test[k]==old[k]for k in ('net','grid_mm','source','sink','allocated','calculation_A','full_plane'))
    assert test['full_plane']and test['grid_mm']==.075 and not test['warnings']
    assert test['residual']<1.e-6 and abs(test['omitted_fraction'])<.0005
    total=test['watts']
    assert abs(total-test['mohm']*.001*test['calculation_A']**2)<total*1.e-6
    assert all(record[k]==v for k,v in signature().items())
    print('film_ground.py',test['source'],test['sink'],old['mohm'],test['mohm'],test['residual'],flush=True)
    return record


def build(folder):
    before=signature()
    b=load_board(BOARD)
    assert len(b.stackup.copper)==8 and not b.warnings and not b.stackup.defaults_used
    with storage(folder):
        group=plane.trial(finish(b),'power',.075)
    doc=confirm(dict(**before,group=group))
    PLANE.write_text(json.dumps(doc,sort_keys=True,allow_nan=False)+'\n')
    print('film_ground.py peak MiB',round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1048576),flush=True)


if __name__=='__main__':
    assert __debug__
    validate()
    if '--check'not in sys.argv:build(Path(sys.argv[1]))
    confirm(read(PLANE))
