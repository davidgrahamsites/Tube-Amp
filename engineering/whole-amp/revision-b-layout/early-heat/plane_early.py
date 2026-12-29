"""Run the reference pair on the complete ground net including both relief slots."""
from pathlib import Path
import sys,json,resource
from early_heat import check,NATIVE,L,CAN,E,BASE,read,sha,manifest,save
sys.path[:0]=[str(L/'current'),str(CAN)]
from adapter import load_board,finish,version
from ground_store import storage
import plane


def stamp():
    data=manifest(Path(__file__),Path(plane.__file__),CAN/'ground_store.py',CAN/'evidence/pose-return.json',CAN/'evidence/wide-branches.json',
        *[L/'current'/(stem+'.py')for stem in ('adapter','dissipation','foil')])
    return dict(**data,revision=version(),tag='power',solver_hash=sha(Path(plane.__file__)))


def verify(info):
    group=info['group']
    prev=read(CAN/'evidence/pose-return.json')
    control=read(CAN/'evidence/wide-branches.json')
    assert prev['revision']==control['revision']==version() and control['pcb_hash']==info['prior']
    assert prev['ground']==control['copper']['GND']
    assert all(info[k]==v for k,v in stamp().items())
    for key in ('source','sink','net','calculation_A','allocated','full_plane','grid_mm'):
        assert group[key]==prev['group'][key]
    assert group['grid_mm']==.075 and not group['warnings'] and group['residual']<1.e-6
    assert abs(group['omitted_fraction'])<.0005
    total=group['watts']
    assert abs(total-group['mohm']*.001*group['calculation_A']**2)<1.e-6*total
    print('plane_early.py',group['source'],group['sink'],prev['group']['mohm'],group['mohm'],group['residual'],flush=True)


def build(cache):
    note=stamp()
    b=load_board(NATIVE)
    assert len(b.stackup.copper)==8 and not b.warnings and not b.stackup.defaults_used and len(b.edge.interiors)==2
    with storage(cache):
        row=plane.trial(finish(b),'power',.075)
    doc=dict(**note,group=row)
    verify(doc)
    save('ground.json',doc)
    print('plane_early.py peak MiB',round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1048576),flush=True)


if __name__=='__main__':
    assert __debug__
    if '--check' not in sys.argv:build(Path(sys.argv[1]))
    verify(read(E/'ground.json'))
