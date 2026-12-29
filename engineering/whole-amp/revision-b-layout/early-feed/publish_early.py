"""Publish only a checked board with unchanged parent files and correct linked libraries."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json,shutil
from mount import p,f,priority,dependencies,FILES
import identity
from trials import E,issue,HOLD,BASE
import review_power as prior
DEST=p.L/'early-review'
DOC="""# {title}

The Power and Control designer owns this unpowered layout study. Keep the [parent board]({rel}discharge-review/CONTEXT.md) intact.

## Inputs
Read the [project receipt]({rel}early-feed/evidence/project.json), [pin comparison]({rel}early-feed/evidence/identity.json) and [replay instructions]({rel}early-feed/CONTEXT.md).

## Process
Review the 40 mm Power R17 site. Trace the alternate path from C13 to C12 through R550 to R552. Keep the two 1.30 mm slots clear. Do not apply this pinout to any other board.

## Outputs
Use these files for design review only. Keep ordering, fabrication, assembly, connection and power on hold.

## Human check
Check H1 and the moved H4 on a mechanical drawing. Confirm that the 3.45 mm radius envelope covers the actual hardware. Check the drill, routed slot width, insulation, lead bend, heat and winding limits independently.
"""


def accepted(origin):
    assert p.verify()==BASE['candidate']
    doc=p.read(origin/'layout.json')
    assert doc['code']==dependencies()
    boardhash=p.sha(origin/p.BOARD)
    assert boardhash==p.read(E/'identity.json')['candidate']
    assert p.sha(Path(identity.__file__))==p.read(E/'identity.json')['method']
    changed=[p.BOARD,p.SHEET,p.SYM,p.NEW,*f.PATHS[3:],*FILES]
    assert set(map(str,changed))==set(doc['inputs'])
    wanted=dict(BASE['candidate'])
    del wanted[str(p.SRC)]
    for path in changed:
        value=p.sha(origin/path)
        if path!=p.BOARD:assert value==doc['inputs'][str(path)]
        wanted[str(path)]=value
    assert prior.content(origin)==wanted and len(wanted)==69
    for kind in ['drc','erc']:
        data=p.read(origin/(kind+'.json'))
        assert data['kicad_version']=='10.0.6'
        if kind=='drc':
            assert all(data[k]==[]for k in ('violations','unconnected_items','schematic_parity','ignored_checks'))
        else:
            assert len(data['sheets'])==26 and all(not s['violations']for s in data['sheets'])
            assert [x['key']for x in data['ignored_checks']]==BASE['checks']['sch']['inherited_ignored']
    return dict(candidate=wanted,board_hash=boardhash,changed=sorted(str(p)for p in changed),
        removed=[str(p.SRC)],factory=doc,**HOLD)


def install(source,files):
    assert not DEST.exists()
    with TemporaryDirectory(prefix='.early-review-',dir=p.L) as name:
        folder=Path(name)
        for filename,value in files.items():
            path=folder/filename
            path.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/filename,path)
            assert p.sha(path)==value
        assert prior.content(folder)==files
        for path,title in [('','Power and Control with a second C12 path'),('power','Early supply drawing and PCB'),
                ('library','Power library for the C12 study'),('library/Renegade_B1.pretty','Power resistor lands and original footprints')]:
            (folder/path/'CONTEXT.md').write_text(DOC.format(title=title,rel='../'*(1+len(Path(path).parts))))
        assert not DEST.exists()
        folder.rename(DEST)


def run():
    check='--check'in sys.argv
    if check:
        doc=p.read(E/'project.json')['staging']
    else:
        root=Path(sys.argv[1])
        doc=accepted(root)
        if not DEST.exists():install(root,doc['candidate'])
    assert p.verify()==BASE['candidate'] and prior.content(DEST)==doc['candidate']
    assert doc['factory']['code']==dependencies()
    checks,paths=prior.inspect(DEST,doc['candidate'],dict(erc_drc=BASE['checks']))
    assert paths==[s.replace('/discharge-review/','/early-review/') for s in BASE['libraries']]
    assert p.verify()==BASE['candidate']
    result=dict(parent=p.sha(p.RECORD),identity=p.sha(E/'identity.json'),method=p.sha(Path(__file__)),
        checks=checks,libraries=paths,staging=doc,board_hash=doc['board_hash'],candidate=doc['candidate'],
        kicad=BASE['kicad'],main_changed=False,reverb_changed=False,**HOLD)
    issue('project',result,check)
    print('publish_early.py',len(result['candidate']),result['board_hash'],checks,flush=True)


if __name__=='__main__':
    assert __debug__
    run()
