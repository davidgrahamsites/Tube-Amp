"""Materialize one checked Power design for review. Never change an existing design."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import shutil
import subprocess
import sys

L=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(L/'clearance/factory'))
import hv_build as trial
from hv_build import sha, read, KICAD
from work import LAND

LIVE=L/'cad'
OUT=L/'power-review'
RECEIPT=L/'evidence/power-review.json'
TARGET=Path('power')/trial.SOURCE.name
CHANGED=Path('power/01_rectifier.kicad_sch')
SUFFIXES={'.kicad_pro','.kicad_dru','.kicad_sch','.kicad_pcb','.kicad_mod','.kicad_sym'}
TABLES={'fp-lib-table','sym-lib-table'}


def content(root):
    paths=[p for p in root.rglob('*') if p.suffix in SUFFIXES or p.name in TABLES]
    assert all(not p.is_symlink() and p.resolve().is_relative_to(root.resolve())for p in paths)
    return {str(p.relative_to(root)):sha(p)for p in sorted(paths)}


def proposal():
    d=read(trial.CHECK)
    parent=read(trial.parent.CHECK)
    mate=read(trial.MATE.CHECK)
    copper=read(trial.OUT/'thermal-inputs.json')
    assert copper['pcb_hash']==d['audit']['board_hash']
    assert d['source_hash']==parent['audit']['board_hash']==copper['spread_source']
    assert not d['release'] and not copper['release'] and not d['hardware_verified']
    for k,r in [(trial.PATCH,d),(trial.parent.PATCH,parent),(trial.MATE.PATCH,mate)]:
        assert sha(k)==r['patch_sha256']
    q=mate['replay_byte_match_before_refill']
    assert set(q)==set(map(str,[TARGET,CHANGED,LAND]))
    paths=[p for p in (LIVE/'power').iterdir()if p.suffix in SUFFIXES or p.name in TABLES]
    paths.extend((LIVE/LAND.parent).glob('*.kicad_mod'))
    paths.append(LIVE/'library/B1_power.kicad_sym')
    before={str(p.relative_to(LIVE)):sha(p)for p in sorted(paths)}
    assert before[str(TARGET)]==copper['source_hash'] and str(LAND)not in before
    out={**before,str(TARGET):copper['pcb_hash'],str(CHANGED):q[str(CHANGED)],str(LAND):q[str(LAND)]}
    assert before[str(CHANGED)]!=out[str(CHANGED)]
    return out,before,d


def install(root,expected):
    with trial.build(False)as (board,proof):
        assert sha(board)==proof['audit']['board_hash']
        for name,digest in expected.items():
            key=Path(name)
            src=(board.parent.parent if key in (CHANGED,TARGET,LAND)else LIVE)/key
            assert sha(src)==digest
            to=root/key
            to.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src,to)
        assert content(root)==expected
    for key in (Path('.'),Path('power'),Path('library'),LAND.parent):
        section='Power and Control' if str(key)in ('.','power')else 'Power review library'
        (root/key/'CONTEXT.md').write_text(f"""# {section}

Owner: Board integration. This is the review candidate. Keep the B1 inputs intact.

## Inputs
Use the Power and Control project, the J1109 plug changes, the copper changes and the In6 ground windows.

## Process
Keep the schematic, rules, footprint library and filled board together. Use the review_power.py check in the layout native folder. Keep fabrication and power on hold.

## Outputs
Use this revision only for reviewing the new Power design. The active Main and Reverb files stay unchanged.

## Human check
Compare the left-facing J1109 path and the two inner ground cuts with the clearance report. Confirm D3 through D6 use the intended lead spacing.
""")


def inspect(root,expected,receipt):
    assert content(root)==expected
    project=root/TARGET.parent
    paths=[]
    for name in sorted(TABLES):
        for path in re.findall(r'\(uri "([^"]+)"\)',(project/name).read_text()):
            assert path.startswith('${KIPRJMOD}/')
            p=(project/path.split('/',1)[1]).resolve()
            assert p.exists() and p.is_relative_to(L.parents[2].resolve())
            paths.append(str(p.relative_to(L.parents[2])))
    assert len(paths)==7 and (root/LAND).is_file()
    checks={}
    with TemporaryDirectory(dir=trial.CACHE,prefix='review_power_')as cache:
        for kind,action,suffix in [('sch',['erc'],'.kicad_sch'),
                     ('pcb',['drc','--all-track-errors','--schematic-parity'],'.kicad_pcb')]:
            out=Path(cache)/(kind+'.json')
            args=[KICAD,kind,*action,'--format','json','--severity-all','--exit-code-violations','-o',out,
                  (root/TARGET).with_suffix(suffix)]
            result=subprocess.run(args,capture_output=True,text=True)
            if result.returncode!=0:
                print(result.stdout,result.stderr,flush=True)
                if out.exists():print(str(read(out).get('violations',[]))[:1200])
                result.check_returncode()
            q=read(out)
            check=dict(exit=result.returncode,severities=q['included_severities'])
            if kind=='pcb':
                check.update({k:len(q[k])for k in ('violations','schematic_parity','unconnected_items','ignored_checks')})
            else:
                check.update(inherited_ignored=[v['key']for v in q['ignored_checks']],sheets=len(q['sheets']),
                       violations=sum(len(r['violations'])for r in q['sheets']))
            assert check==receipt['erc_drc'][kind],check
            checks[kind]=check
    assert expected==content(root)
    return checks,paths


def run(write):
    expected,original,proof=proposal()
    if not OUT.exists():
        assert write and not RECEIPT.exists()
        with TemporaryDirectory(dir=L,prefix='.review_power_')as tmp:
            temp=Path(tmp)
            install(temp,expected)
            inspect(temp,expected,proof)
            assert not OUT.exists()
            temp.rename(OUT)
    checks,links=inspect(OUT,expected,proof)
    assert (expected,original,proof)==proposal()
    result=dict(assembly='Power and Control, one review candidate',main_changed=False,reverb_changed=False,
       source=original,candidate=expected,libraries=links,checks=checks,board_hash=proof['audit']['board_hash'],
       kicad=proof['kicad_version'],dependencies={str(p.relative_to(L)):sha(p)for p in [
         Path(__file__),trial.CHECK,trial.MATE.CHECK,trial.parent.CHECK,trial.OUT/'thermal-inputs.json']},
       hardware_verified=False,release=False,operation_authorized=False)
    if write and not RECEIPT.exists():
        RECEIPT.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert read(RECEIPT)==result
    print('review_power.py',len(expected),result['board_hash'],checks,flush=True)


if __name__=='__main__':run(sys.argv[1:]==['--stage'])
