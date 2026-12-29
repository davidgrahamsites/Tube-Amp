"""Keep one verified T05-H candidate. Replay published files in a disposable directory."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from subprocess import run
import sys
from plan_h import HERE,G,E,SOURCE,PCB,PRO,SCH,BLOCK,TAG,OVERLAY,PAGE,read,save,sha,identity,source,routes
from project_h import verify
from seal_g import files

DEST=HERE/'board'
SEAL=E/'seal.json'
PACKET=('identity.json','additions.json','placement.json','legends.json','geometry.json',
        'electrical.json','apertures.json','drc.json','erc.json','copper.js')


def bind():
    g=source()
    paths=[HERE/p for p in ('project_h.py','plan_h.py','native_h.py','readback_h.py','windows_h.py','seal_h.py')]
    paths+=[G/p for p in ('native_g.py','legends_g.py','verify_board_g.py','windows_g.py',
                         'board_model_g.py','seal_g.py')]
    paths+=[SOURCE/'seal.json',OVERLAY/PAGE,E/'921770.json',E/'34318.json']
    return {str(p.relative_to(HERE.parent)):sha(p)for p in paths}


def manifest(board,e):
    project=read(board/PRO)
    rules=project['board']['design_settings']
    assert not rules['drc_exclusions'] and not project['erc']['erc_exclusions']
    assert all('ignore'not in s['rule_severities'].values()for s in (project['erc'],rules))
    assert read(e/'identity.json')==identity()
    assert read(e/'electrical.json')['erc']==0
    assert read(e/'electrical.json')['links']==608
    assert read(e/'apertures.json')['plotted_shapes']==2448
    assert read(e/'geometry.json')['board_sha256']==sha(board/PCB)
    assert read(e/'geometry.json')['changed']==routes()['added']
    assert not any(read(e/'drc.json')[key]for key in ('ignored_checks','violations','unconnected_items','schematic_parity'))
    return dict(revision=TAG,files=files(board),evidence={name:sha(e/name)for name in PACKET},
        inputs=bind(),**BLOCK)


def place(home,where,pack):
    for name in pack:
        d=where/name
        d.parent.mkdir(parents=True,exist_ok=True)
        assert not d.exists(),d
        copyfile(home/name,d)


def publish(folder):
    assert not SEAL.exists()and not DEST.exists()
    data=manifest(folder,folder)
    assert verify(folder)==read(folder/'electrical.json')
    place(folder,DEST,data['files'])
    place(folder,E,PACKET)
    assert data==manifest(DEST,E)
    save(SEAL,data)


def replay(cli,kpy):
    locked=manifest(DEST,E)
    assert read(SEAL)==locked
    with TemporaryDirectory(prefix='trial-ub-')as tmp:
        work=Path(tmp)/'carrier-h'
        place(DEST,work,locked['files'])
        place(E,work,PACKET)
        (work/'plots').mkdir()
        design=routes()
        save(work/'fine.json',design)
        save(work/'both.json',dict(positions=design['positions']))
        def job(*args):run(args,check=True,cwd=work)
        job(cli,'sch','export','netlist','--format','kicadxml','-o','request.xml',SCH)
        job(cli,'sch','erc','--severity-all','--format','json','-o','erc.json',SCH)
        assert verify(work)==read(E/'electrical.json')
        job(cli,'pcb','drc','--refill-zones','--all-track-errors','--schematic-parity',
            '--severity-all','--format','json','-o','drc.json',PCB)
        job(kpy,'-B',HERE/'readback_h.py',work,'--check')
        job(cli,'pcb','export','svg','--mode-multi','--black-and-white','--exclude-drawing-sheet',
            '--drill-shape-opt','0','--layers','F.Cu,F.Mask,F.Paste,B.Cu,B.Mask,B.Paste','-o','plots/',PCB)
        job(sys.executable,'-B',HERE/'windows_h.py',work,'--check')
        assert files(work)==locked['files']
    assert manifest(DEST,E)==locked


if __name__=='__main__':
    assert __debug__
    if sys.argv[1:2]==['--install']:publish(Path(sys.argv[2]).resolve())
    elif sys.argv[1:2]==['--replay']:replay(*sys.argv[2:])
    else:assert sys.argv[1:]==['--check']
    assert read(SEAL)==manifest(DEST,E)
    print('seal_h.py',TAG,'30 native files verified. 608 links. Hold.')
