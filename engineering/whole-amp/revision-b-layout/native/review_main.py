"""Install the verified Main trial without replacing the routed baseline."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import shutil
import vent_build as vents
from vent_build import MAIN,sha,read,E,dump,cli
import review_power as common

L=E.parent
OUT=L/'main-review'
BASE=L/'cad'
TARGET=Path('main')/MAIN.name
SHEET=TARGET.with_name(vents.film.SHEET)
LIB=Path('library/B1_main.kicad_sym')
CHANGE=E/'main-vent.patch'
CHECK=E/'main-vent-check.json'
RECEIPT=E/'main-review.json'
INHERITED=['single_global_label','four_way_junction','simulation_model_issue','footprint_filter']


def proposal():
    change=read(CHECK)
    survey=read(E/'main-vent-audit.json')
    assert change['inputs']==vents.inputs()
    assert change['base']==read(vents.PAIR)['prepared_pcb']
    assert change['patch_sha256']==sha(CHANGE)
    assert change['pcb']==survey['pcb_hash'] and survey['checks']==change['checks']
    assert survey['source_hash']==sha(MAIN)
    assert not change['release'] and not change['hardware_verified']
    assert change['kicad']==cli('version').strip()
    q=change['checks']
    assert q['ignored']==INHERITED and not any(v for k,v in q.items()if k!='ignored')
    files=[f for f in MAIN.parent.iterdir() if f.suffix in common.SUFFIXES or f.name in common.TABLES]
    files.extend((BASE/LIB.parent/'Renegade_B1.pretty').glob('*.kicad_mod'))
    files.append(BASE/LIB)
    original={str(f.relative_to(BASE)):sha(f) for f in sorted(files)}
    expected={**original,str(TARGET):change['pcb'],str(SHEET):change['drive']}
    assert {k for k,v in original.items() if expected[k]!=v}=={str(TARGET),str(SHEET)}
    ok=dict(exit=0,severities=['error','warning','exclusion'],violations=0)
    receipt=dict(erc_drc=dict(
      sch=dict(**ok,inherited_ignored=INHERITED,sheets=len(list(MAIN.parent.glob('*.kicad_sch')))),
      pcb=dict(**ok,schematic_parity=0,unconnected_items=0,ignored_checks=0)))
    return expected,original,receipt


def inspect(root,expected,proof):
    with patch.object(common,'TARGET',TARGET),patch.object(common,'LAND',LIB):
        return common.inspect(root,expected,proof)


def prepare(root,expected,proof,trial):
    with TemporaryDirectory(dir=trial)as tmp:
        work=Path(tmp)
        board=vents.project(work)
        import subprocess
        subprocess.run(['patch','-p1','-F','0','-i',str(CHANGE)],cwd=work,check=True)
        assert sha(board)==read(CHECK)['before']
        assert vents.native(work,board)==read(CHECK)['checks']
        for name,digest in expected.items():
            key=Path(name)
            path=work/key.name if key in (SHEET,TARGET)else BASE/key
            assert sha(path)==digest,(key,sha(path),digest)
            to=root/key
            to.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,to)
    for folder in (root,root/'main',root/'library',root/'library/Renegade_B1.pretty'):
        (folder/'CONTEXT.md').write_text("""# Main review project

Owner: Board integration.

## Inputs
Use the B1 Main project, the paired Drive resistors, the C141 move and the two centered Main cutouts.

## Process
Keep the project rules, symbols, footprints and filled board together. Check them with native/review_main.py in the layout folder. Keep power and fabrication on hold.

## Outputs
Review the Main candidate with the separate Power and Control candidate and the original Reverb board. Preserve the routed B1 records.

## Human check
Check R21, R22, R145 and R146 against the Drive schematic. Check the openings above C29 and C30 against the stacked assembly. Confirm the vent design and mechanical tolerances before release.
""")
    inspect(root,expected,proof)


def run(cache,stage):
    expected,original,proof=proposal()
    if not OUT.exists():
        assert stage and not RECEIPT.exists()
        with TemporaryDirectory(dir=L,prefix='.review_main_') as temp:
            root=Path(temp)
            prepare(root,expected,proof,cache)
            assert not OUT.exists()
            root.rename(OUT)
    checks,links=inspect(OUT,expected,proof)
    assert (expected,original,proof)==proposal()
    result=dict(assembly='Main paired Drive resistors and vent trial',source=original,candidate=expected,
        libraries=links,checks=checks,board_hash=expected[str(TARGET)],kicad=read(CHECK)['kicad'],
        dependencies={str(p.relative_to(L)):sha(p)for p in [Path(__file__),Path(common.__file__),
               CHANGE,CHECK,vents.PAIR,vents.SOURCE,E/'main-vent-audit.json',E/'main-vent-geometry.json']},
        hardware_verified=False,release=False,operation_authorized=False)
    if stage and not RECEIPT.exists():dump(RECEIPT,result)
    assert read(RECEIPT)==result
    print('review_main.py',len(expected),result['board_hash'],checks,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]).resolve(),sys.argv[2:]==['--stage'])
