"""Publish one held T05-G drawing. Check the native set and the receipts before any reuse."""
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
from subprocess import run
import json,sys
from intent_g import HERE,D,F,IR,SOURCE,NAME,LIB,read,digest,target
from electrical_g import readback
from windows_g import compare

BOARD=HERE/'board'
E=HERE/'evidence'
SEAL=E/'seal.json'
PCB=NAME+'.kicad_pcb'
SCH=NAME+'.kicad_sch'
FP=LIB+'.pretty'
DATA=['identity','fit','fine','electrical','geometry','apertures','legends','drc','erc']
PARENTS=[F/'evidence/seal.json',SOURCE,IR/'active-feed.json',HERE/'transitions/evidence/summary.json',
    HERE/'packages/evidence/lands.json',HERE/'packages/evidence/mainland.csv']
HOLD=dict(hold=True,release=False,order=False,hardware_verified=False,operation_authorized=False)


def files(folder):
    sch=sorted(folder.glob('*.kicad_sch'))
    local=sorted((folder/FP).glob('*.kicad_mod'))
    assert len(sch)==20 and len(local)==5 and not list(folder.rglob('*.lck'))
    others=[folder/r for r in (NAME+'.kicad_pro',PCB,LIB+'.kicad_sym','fp-lib-table','sym-lib-table')]
    required=sorted(sch+local+others)
    assert len(required)==30 and all(f.is_file() and not f.is_symlink()for f in required)
    assert not {p for p in folder.rglob('*.kicad_*') if p.suffix!='.kicad_prl'}-set(required)
    return {str(f.relative_to(folder)):digest(f)for f in required}


def inputs():
    parts=[*HERE.glob('*_g.py'),HERE/'anchors.json',HERE/'plane_g.hpp',HERE/'packages/package_map.py',
           *PARENTS]
    return {str(p.relative_to(D.parent)):digest(p)for p in sorted(parts)}


def proof(folder):
    return {n+'.json':digest(folder/(n+'.json'))for n in DATA}


def same(folder,where):
    erc=read(where/'electrical.json')
    geo=read(where/'geometry.json')
    drc=read(where/'drc.json')
    assert not any(drc[s]for s in ('violations','schematic_parity','ignored_checks','unconnected_items'))
    assert geo['board_sha256']==digest(folder/PCB) and geo['positions']['pads']==798
    assert erc['links']==604 and erc['pin_functions']==793 and erc['erc']==0
    assert read(where/'apertures.json')['plotted_shapes']==2430
    components,mapping=target()
    # The symbol library adds manufacturer URLs when it writes the drawing.
    from symbols_g import URL
    assert components==read(where/'fit.json')['rows']
    for part in components.values():
        library,device=part['device'].split(':')
        if library==LIB and device in URL:part['datasheet']=URL[device]
    assert components==read(where/'identity.json')['components']
    assert mapping==read(where/'identity.json')['mapping']
    rules=read(folder/(NAME+'.kicad_pro'))
    assert not rules['erc']['erc_exclusions'] and 'ignore'not in rules['erc']['rule_severities'].values()
    design=rules['board']['design_settings']
    assert not design['drc_exclusions'] and 'ignore'not in design['rule_severities'].values()
    return dict(files=files(folder),evidence=proof(where),inputs=inputs(),revision='T05-G',**HOLD)


def locked():
    receipt=read(SEAL)
    assert same(BOARD,E)==receipt
    return receipt


def install(folder):
    assert folder.is_absolute() and folder.name=='carrier-g'and HERE.parents[3]not in folder.parents
    assert all(set(p.name for p in base.iterdir())<={'CONTEXT.md','.DS_Store'} for base in (E,BOARD))
    assert readback(folder)==read(folder/'electrical.json')
    assert compare(folder)==read(folder/'apertures.json')
    receipt=same(folder,folder)
    for group,base in [('files',BOARD),('evidence',E)]:
        for rel,hashcode in receipt[group].items():
            loc=base/rel
            loc.parent.mkdir(exist_ok=True)
            assert not loc.exists()
            copyfile(folder/rel,loc)
            assert digest(loc)==hashcode
    copyfile(folder/FP/'CONTEXT.md',BOARD/FP/'CONTEXT.md')
    SEAL.write_text(json.dumps(receipt,indent=1)+'\n')
    locked()


def replay(cli,python):
    receipt=locked()
    with TemporaryDirectory(prefix='renegade-t05-')as tmp:
        folder=Path(tmp)/'carrier-g'
        plots=folder/'plots'
        pages=folder/'pages'
        plots.mkdir(parents=True)
        pages.mkdir()
        for rel in receipt['files']:
            p=folder/rel
            p.parent.mkdir(exist_ok=True)
            copyfile(BOARD/rel,p)
        for key in ('identity','fit','legends','fine','geometry'):
            f=key+'.json'
            copyfile(E/f,folder/f)
        def job(*args):
            run(args,cwd=folder,check=True,stdout=sys.stdout)
        job(cli,'sch','export','netlist','--format','kicadxml','-o','request.xml',SCH)
        job(cli,'sch','export','svg','-o','pages/',SCH)
        job(cli,'sch','erc','--format','json','--severity-all','-o','erc.json',SCH)
        assert readback(folder)==read(E/'electrical.json')
        job(cli,'pcb','drc','--refill-zones','--schematic-parity','--severity-all','--format','json','-o','drc.json',PCB)
        job(python,'-B',HERE/'verify_board_g.py',folder,'--check')
        job(cli,'pcb','export','svg','--mode-multi','--black-and-white','--exclude-drawing-sheet',
            '--drill-shape-opt','0','--layers','F.Cu,F.Mask,F.Paste,B.Cu,B.Mask,B.Paste','-o','plots/',PCB)
        assert compare(folder)==read(E/'apertures.json')
        assert digest(folder/PCB)==receipt['files'][PCB]
    assert locked()==receipt


if __name__=='__main__':
    assert __debug__
    if sys.argv[1:2]==['--install']:install(Path(sys.argv[2]).resolve())
    elif sys.argv[1:2]==['--replay']:replay(*sys.argv[2:])
    else:
        assert not sys.argv[1:]
        locked()
    print('seal_g.py 30 native files. 20 sheets. 604 links. 2430 plotted shapes. Hold.')
