"""Build the wider Main revision from the original inputs. Verify the separate native project."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import subprocess
import shutil
import review_main as first
import vent_wide as wide
from review_main import L,E,TARGET,SHEET,LIB,sha,read,cli,dump
from vent_build import native,project,inputs

OUT=L/'wide-review'
RECEIPT=E/'wide-review.json'
DIFF=E/'main-wide.patch'
CHECK=E/'main-wide-check.json'
AUDIT=E/'main-wide-audit.json'
GEO=E/'main-wide-geometry.json'


def proposal():
    original,_,proof=first.proposal()
    assert original==first.common.content(first.OUT)
    record=read(CHECK)
    survey=read(AUDIT)
    assert sha(AUDIT)==read(GEO)['audit_hash']
    assert record['inputs']=={**inputs(),'vent_wide.py':sha(Path(wide.__file__))}
    assert record['feed']==read(first.CHECK)['base'] and record['drive']==original[str(SHEET)]
    assert record['checks']==read(first.CHECK)['checks']==survey['checks']
    assert record['kicad']==cli('version').strip() and not record['release'] and not record['hardware_verified']
    assert record['pcb']==survey['pcb_hash']==read(GEO)['pcb_hash']
    assert set(survey['moved_since_vent'])==set(wide.MOVE)
    return {**original,str(TARGET):record['pcb']},original,proof


def rebuild(folder):
    board=project(folder)
    first_pcb=folder/'original.pcb'
    first_pcb.write_bytes(board.read_bytes())
    board.write_text(wide.board(board.read_text()))
    assert sha(board)==read(CHECK)['before']
    delta=subprocess.run(['diff','-U3',first_pcb,board],capture_output=True)
    assert delta.returncode==1 and not delta.stderr
    patch=('--- a/'+board.name+'\n+++ b/'+board.name+'\n').encode()+b''.join(delta.stdout.splitlines(True)[2:])
    local=folder/DIFF.name
    local.write_bytes(patch)
    board.write_bytes(first_pcb.read_bytes())
    subprocess.run(['patch','-p1','-F','0','-i',str(local)],cwd=folder,check=True)
    assert sha(board)==read(CHECK)['before']
    assert native(folder,board)==read(CHECK)['checks']
    assert sha(board)==read(CHECK)['pcb']
    return board,patch


def create(work,expected,proof):
    with TemporaryDirectory(dir=L,prefix='.review_wide_')as here,TemporaryDirectory(dir=work)as cache:
        board,patch=rebuild(Path(cache))
        tree=Path(here)
        for key,digest in expected.items():
            name=Path(key)
            src=board if name==TARGET else first.OUT/name
            assert sha(src)==digest
            f=tree/name
            f.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,f)
        for folder in (tree,tree/'main',tree/'library',tree/'library/Renegade_B1.pretty'):
            (folder/'CONTEXT.md').write_text("""# Main board with wider copper setbacks

Owner: Board integration.

## Inputs
Use the paired Drive resistors, C141 move, Ø4 mm cutouts and the revised tone and relay paths.

## Process
Keep all native rules, footprints and symbols together. Check the isolated project with native/review_wide.py. Retain only this review candidate and the previous centered design for comparison.

## Outputs
Compare the candidate with the revised Power and Control project and the original Reverb project. Keep fabrication and power on hold.

## Human check
Check the clearance at C14, both ground windows and the space between DR_TREBLE_TOP and COIL_CH. Confirm actual stack alignment and vent capacity separately.
""")
        first.inspect(tree,expected,proof)
        if not DIFF.exists():DIFF.write_bytes(patch)
        assert DIFF.read_bytes()==patch and not OUT.exists()
        tree.rename(OUT)


def run(folder,stage):
    expected,parent,proof=proposal()
    if not OUT.exists():
        assert stage and not RECEIPT.exists()
        create(folder,expected,proof)
    checks,links=first.inspect(OUT,expected,proof)
    assert (expected,parent,proof)==proposal()
    result=dict(assembly='Main with wider ground setbacks',candidate=expected,source=parent,checks=checks,
        patch_origin=read(CHECK)['feed'],libraries=links,board_hash=expected[str(TARGET)],kicad=read(CHECK)['kicad'],
        inputs={str(p.relative_to(L)):sha(p)for p in [Path(__file__),Path(first.__file__),Path(first.common.__file__),
          Path(wide.__file__),CHECK,AUDIT,GEO,DIFF,first.RECEIPT]},hardware_verified=False,operation_authorized=False,release=False)
    if stage and not RECEIPT.exists():dump(RECEIPT,result)
    assert read(RECEIPT)==result
    print('review_wide.py',len(expected),result['board_hash'],checks,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]).resolve(),sys.argv[2:]==['--stage'])
