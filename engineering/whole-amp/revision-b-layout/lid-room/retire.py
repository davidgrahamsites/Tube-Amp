"""Remove superseded, identified scratch sets only after the project has passed native replay."""
from panel import *


def remove(name):
    assert name in ('quiet','feed','free','lock')
    check=read(E/'project.json')
    assert check['replay']and all(sha(OUT/k)==v for k,v in check['candidate'].items())
    native=read(E/'main-audit.json')
    assert sha(OUT/NATIVE)==native['pcb_hash']==check['candidate'][str(NATIVE)]
    trial=read(E/(name+'.json'))
    folder=L/('.panel-'+name)
    assert not folder.is_symlink()and not any(x.is_symlink()for x in folder.rglob('*'))
    assert not trial['counts']and trial['name']==name and trial['pcb']==sha(folder/NATIVE)
    if name=='lock':
        installed=read(L/'installed-heat/evidence/project.json')
        assert installed['replay']and installed['trials']['main']==sha(E/'project.json')
        assert installed['boards']['main']['board_hash']==sha(L/'mated-review'/NATIVE)==trial['pcb']
    approved={str(r)for r in source()}|{'drc.json','erc.json','drc.log','erc.log','main/Main_B.kicad_prl'}
    members={str(q.relative_to(folder))for q in folder.rglob('*')if q.is_file()}
    assert not members-approved
    assert all(sha(folder/k)==v for k,v in check['candidate'].items()if k!=str(NATIVE))
    assert not (read(folder/'drc.json')['violations']or read(folder/'drc.json')['unconnected_items'])
    shutil.rmtree(folder)
    print('retire.py',name,trial['pcb'][:12])


if __name__=='__main__':
    assert __debug__
    for name in sys.argv[1:]:remove(name)
