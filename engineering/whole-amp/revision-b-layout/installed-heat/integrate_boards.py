"""Join the checked Power, Main and Reverb trials without editing any prior configuration."""
from pathlib import Path
import sys,json,shutil,subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
ROOT=L/'mated-review'
sys.path[:0]=[str(L/p)for p in ('lid-room','board-set','reverb-entry')]
from leads import candidate,reference,layout,NATIVE,OUT,read,sha,HOLD,MOVE
import validate
from verify_entry import shapes
BASE=L/'board-set/evidence/project.json'
CHECK=E/'project.json'
LOCK=L/'lid-room/evidence/lock.json'
REFS={'main':(L/'lid-room',OUT),'power':(L/'power-fit',L/'power-fit-review'),
      'reverb':(L/'reverb-entry',L/'plug-review')}


def files():
    sources={}
    records={}
    original=read(BASE)
    assert all(sha(L/'boards-review'/k)==v for k,v in original['candidate'].items())
    for tag,(area,project)in REFS.items():
        receipt=area/'evidence/project.json'
        rec=read(receipt)
        assert rec['parent']==sha(BASE)and not any(rec[k]for k in HOLD)
        records[tag]=sha(receipt)
        for rel,value in rec['candidate'].items():
            assert rel.startswith((tag+'/','library/'))
            assert sha(project/rel)==value
            if rel in sources:assert sha(sources[rel])==value
            sources[rel]=project/rel
    assert len(sources)==109
    assert all('SQP10_P42'not in k for k in sources)
    mods={Path(k).stem for k in sources if k.endswith('.kicad_mod')}
    import re
    for rel,p in sources.items():
        if rel.endswith(('.kicad_sch','.kicad_pcb','.kicad_sym')):
            used=set(re.findall(r'"Renegade_B1:([^"]+)"',p.read_text()))
            assert used<=mods,(rel,used-mods)
    return sources,records


def refill(cli):
    note=read(LOCK)
    assert not note['counts']and note['base']==sha(BASE)
    with TemporaryDirectory(prefix='.panel-compare-',dir=L)as tmp:
        drawing=Path(tmp)
        drawing.rmdir()
        candidate(drawing)
        subprocess.run([cli,'pcb','drc','--severity-all','--all-track-errors','--exit-code-violations',
            '--refill-zones','--save-board','--schematic-parity','--format','json','-o',drawing/'check.json',
            drawing/NATIVE],capture_output=True,check=True)
        test=drawing/NATIVE
        assert sha(test)==note['pcb']and test.read_text().count('(filled_polygon')==6
        expected=layout((OUT/NATIVE).read_text())
        assert shapes(expected)==shapes(test.read_text())
        return test.read_bytes()


def inspect(root,reference):
    assert root.parent==L and not root.is_symlink()and not any(k.is_symlink()for k in root.rglob('*'))
    files={str(p.relative_to(root)):sha(p)for p in root.rglob('*')if p.is_file()and
           p.name!='CONTEXT.md'and p.suffix!='.kicad_prl'}
    assert set(files)==set(reference)
    assert all(files[k]==sha(q)for k,q in reference.items()if k!=str(NATIVE))
    assert files[str(NATIVE)]==read(LOCK)['pcb']
    return files


def verify(cli,active):
    sources,records=files()
    assert active==ROOT.is_dir()
    assert subprocess.check_output([cli,'version'],text=True).strip()=='10.0.6'
    actual=refill(cli)
    if not active:
        ROOT.mkdir()
        for rel,file in sources.items():
            dst=ROOT/rel
            dst.parent.mkdir(exist_ok=True,parents=True)
            if rel==str(NATIVE):dst.write_bytes(actual)
            else:shutil.copyfile(file,dst)
    assert actual==(ROOT/NATIVE).read_bytes()
    data=inspect(ROOT,sources)
    with TemporaryDirectory()as work,patch.object(validate,'OUT',ROOT):
        outcomes={tag:validate.validate(cli,tag,Path(work))for tag in REFS}
    assert inspect(ROOT,sources)==data and files()==(sources,records)
    assert sum(t['checks']['sch']['sheets']for t in outcomes.values())==55
    assert all(q['checks']['pcb']['ignored_checks']==0 for q in outcomes.values())
    programs=[Path(__file__),L/'lid-room/leads.py',L/'lid-room/forward.py',L/'board-set/validate.py',
              L/'reverb-entry/verify_entry.py',LOCK]
    payload=dict(candidate=data,parent=sha(BASE),trials=records,boards=outcomes,replay=True,moves_from_access=MOVE,
        files={str(k.relative_to(L)):sha(k)for k in programs},kicad='10.0.6',**HOLD)
    raw=json.dumps(payload,indent=1,sort_keys=True)+'\n'
    if not active:CHECK.write_text(raw)
    assert CHECK.read_text()==raw
    print('integrate_boards.py',len(data),'files 55 sheets',sha(CHECK),flush=True)


if __name__=='__main__':
    assert __debug__ and sys.argv[2]in ('--issue','--check')
    verify(sys.argv[1],sys.argv[2]=='--check')
