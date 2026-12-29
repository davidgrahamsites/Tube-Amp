"""Solve the 17-cut drawing using the original film ground endpoints and resolution."""
from direct_trial import *
from return_plane import plane,finish,load_board,storage,read,version,check,CTRL
ROUTE=E/'route.json'
FILE=E/'ground.json'


def header(path):
    inspect()
    trx=read(ROUTE)
    assert all(sha(L/k)==v for k,v in trx['inputs'].items())
    assert sha(TARGET)==BASE==read(CTRL)['pcb_hash']==trx['prior']
    assert trx['pcb_hash']==sha(path)
    files=[CTRL,Path(plane.__file__),Path(__file__),ROUTE,L/'ground-return/return_plane.py',
           L/'can-performance/ground_store.py']
    return dict(prior=BASE,pcb_hash=sha(path),revision=version(),solver_hash=sha(Path(plane.__file__)),
        inputs={str(f.relative_to(L)):sha(f)for f in files},tag='power',**HOLD)


def run(folder,verify):
    path=folder/'board/direct/PowerControl_B.kicad_pcb'
    expected=header(path)
    if not verify:
        b=load_board(path)
        assert not b.warnings and not b.stackup.defaults_used and len(b.vias)==76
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
