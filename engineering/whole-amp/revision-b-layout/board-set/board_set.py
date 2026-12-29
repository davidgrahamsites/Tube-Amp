"""Join the three native projects and their verified shared library. Export no fabrication files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys,json,re,shutil,hashlib
HERE=Path(__file__).resolve().parent
L=HERE.parent
OUT=L/'boards-review'
E=HERE/'evidence'
EARLY=L/'early-feed'
Q=L/'pair-rules/evidence'
sys.path[:0]=[str(EARLY)]
import seat,identity,publish_early as src
from publish_early import prior,p,BASE,HOLD
from pitch import sha,read
NAME={'power':'PowerControl_B','main':'Main_B','reverb':'Reverb_B'}
PARENT={'power':L/'slot-review','main':L/'wide-review','reverb':L/'cad'}
DATA=[EARLY/'evidence/slot/project.json',L/'evidence/wide-review.json',L/'evidence/reverb-audit.json']
ROOTS=('','power','main','reverb','library','library/Renegade_B1.pretty')
DOC="""# {title}

The PCB integration owner maintains the three electric Renegade designs. Keep the schematic, project, rules, footprints and filled board together.

## Inputs
Read [the integration contract]({rel}board-set/CONTEXT.md) and [checks]({rel}board-set/evidence/CONTEXT.md). The board set uses the wider Main, the protected C12 path on Power and Control, and the electric Reverb design.

## Process
Open each project from its own board folder. Resolve the libraries in the project tree. Keep the original drawing set and trial evidence unchanged.

## Outputs
Use this design for review. Keep purchasing, fabrication, assembly, connection and power on hold.

## Human check
Check the Power H4 tray support at X 3.70 mm and Y 72.20 mm from the PCB drawing origin. Check the two slots and the added 1 MΩ string. Identify R17 by the board name and value. Confirm that the return carrier stays separate.
"""


def source():
    slot,wide,reverb=map(read,DATA)
    assert prior.content(PARENT['power'])==slot['candidate'] and prior.content(PARENT['main'])==wide['candidate']
    assert not any(a['hardware_verified']or a.get('release')for a in (slot,wide,reverb))
    assert reverb['pcb_hash']==sha(PARENT['reverb']/'reverb/Reverb_B.kicad_pcb')
    assert slot['factory']==sha(EARLY/'publish_early.py') and slot['parent']==sha(p.RECORD)
    assert slot['checks']==BASE['checks']
    truth=read(Q/'truth.json')
    assert not truth['release']and not truth['hardware_verified']
    for key,item in truth['results'].items():
        assert item['review']['mismatch_count']==0
        stem=PARENT[key]/key/NAME[key]
        assert item['project']==sha(stem.with_suffix('.kicad_pro'))
        assert item['rules']==sha(Q/(NAME[key]+'.kicad_dru'))
    names=[*DATA,Q/'truth.json',Path(__file__),Path(identity.__file__),Path(src.__file__),Path(prior.__file__)]
    return {str(q.relative_to(L)):sha(q)for q in names}


def issue(name,doc,readonly):
    file=E/(name+'.json')
    if not readonly and not file.exists():file.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    assert read(file)==json.loads(json.dumps(doc,allow_nan=False)),name
    print('board_set.py',name,'verified',flush=True)


def compare(root,cli,readonly):
    with seat.drawing():
        row=identity.run(cli,root)
    row['method']=sha(Path(identity.__file__))
    assert row['candidate']==sha(root/p.BOARD)and row['source']==sha(p.PARENT/p.BOARD)
    assert row['changes']['H4'][0]['y_mm']==seat.HOLE[1]
    assert (row['tracks'],row['vias'],row['faults_detected'])==(1053,78,23)
    assert row['after']==read(EARLY/'evidence/slot/identity.json')['after']
    issue('identity',row,readonly)
    return row


def proposal(origin,readonly):
    if readonly:
        item=read(E/'project.json')['staging']
        assert item['factory']['code']==seat.factory()
    else:
        with patch.multiple(src,E=E,dependencies=seat.factory):
            item=src.accepted(origin)
    first=read(DATA[0])['candidate']
    assert first.keys()==item['candidate'].keys()
    assert [k for k,v in first.items()if item['candidate'][k]!=v]==[str(p.BOARD)]
    assert sha(origin/p.BOARD)==item['board_hash']
    return item


def assets(board):
    files={}
    def add(k,path):
        key=str(k)
        assert path.is_file() and not path.is_symlink()
        if key in files:assert sha(files[key])==sha(path),key
        files[key]=path
    land=Path('library/Renegade_B1.pretty')
    for tag,parent in PARENT.items():
        for name in prior.content(parent):
            rel=Path(name)
            if rel.parts[0]==tag:
                if rel==p.BOARD:path=board
                elif rel.suffix=='.kicad_dru':path=Q/rel.name
                else:path=parent/rel
                add(rel,path)
            if rel==Path('library')/('B1_'+tag+'.kicad_sym'):add(rel,parent/rel)
            if rel.parent==land and rel.name!='PAC5_P32.kicad_mod':add(rel,parent/rel)
    assert all(k in files and sha(files[k])==v for k,v in read(DATA[0])['candidate'].items()if k!=str(p.BOARD))
    for tag,stem in NAME.items():
        pcb=files[tag+'/'+stem+'.kicad_pcb']
        needed=set(re.findall(r'\(footprint "Renegade_B1:([^"]+)"',pcb.read_text()))
        assert needed and all(str(land/(s+'.kicad_mod'))in files for s in needed)
    return files


def prepare(origin,cli,readonly):
    stamp=source()
    pins=compare(origin,cli,readonly)
    stage=proposal(origin,readonly)
    index=assets(origin/p.BOARD)
    manifest={k:sha(v)for k,v in index.items()}
    assert stage['board_hash']==pins['candidate']==manifest[str(p.BOARD)]
    if not OUT.exists():
        assert not readonly and not (E/'project.json').exists()
        with TemporaryDirectory(dir=L,prefix='.native-review-')as d:
            tmp=Path(d)
            for key,path in index.items():
                (tmp/key).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,tmp/key)
            assert prior.content(tmp)==manifest
            for name in ROOTS:
                title={'':'Electric Renegade board set','power':'Power and Control','main':'Main','reverb':'Reverb'}.get(name,'Renegade board libraries')
                (tmp/name/'CONTEXT.md').write_text(DOC.format(title=title,rel='../'*(1+len(Path(name).parts))))
            assert not OUT.exists()
            tmp.rename(OUT)
    assert prior.content(OUT)==manifest and source()==stamp
    return stage,stamp,manifest
