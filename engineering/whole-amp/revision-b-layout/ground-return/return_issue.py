"""Rebuild the ground trial. Verify each dependency, all rule severities and a separate native read."""
from return_trial import *
import hashlib,subprocess,shutil
from unittest.mock import patch
from film_source import read,publish
sys.path.insert(0,str(L/'board-set'))
import validate
OUT=L/'ground-review'
BOARD=OUT/PCB
DOC=E/'project.json'
EXPECTED='d07216f255a52336c74c0ee3000f26df7e9037c436efb41e0d265824c2b44ea1'


def source():
    _,doc=inspect()
    files=[Path(__file__),HERE/'return_trial.py',L/'power-fit/fit_native.py',L/'film-fit/trial.py',
        L/'film-heat/film_source.py',L/'film-fit/evidence/project.json',L/'board-set/validate.py',E/'rejected.json']
    assert read(files[-1])['before']==hashlib.sha256(route(TARGET.read_text(),False).encode()).hexdigest()
    return dict(parent=sha(TARGET),inputs=doc['candidate'],kicad=validate.VERSION,
        factory={str(p.relative_to(L)):sha(p)for p in files},**HOLD)


def files(where):
    return {str(p.relative_to(where)):sha(p) for p in where.rglob('*')
        if p.is_file()and p.parent!=where and p.name not in ('CONTEXT.md','PowerControl_B.kicad_prl')}


def contracts(out):
    for k in ('','power','library','library/Renegade_B1.pretty'):
        ref='../'*(1+len(Path(k).parts))+'ground-return/CONTEXT.md'
        (out/k/'CONTEXT.md').write_text(f"""# Power return trial

## Inputs
Follow the [Power return path study]({ref}). The film assembly supplies the placement and all schematic dependencies.

## Process
Keep these KiCad files together. Only the board copper changes. Use the supplied custom rules and local libraries.

## Outputs
Use this design to compare the ground return against the signed film bank trial.

## Human check
Inspect the new via between JP025 and J1111. Check the route around B_PRE. Leave hardware on hold.
""")


def verify():
    r=read(DOC)
    assert all(r[k]==v for k,v in source().items())
    assert files(OUT)==r['candidate']and sha(BOARD)==EXPECTED==r['readback']['board_hash']
    assert {k for k,v in r['candidate'].items()if r['inputs'][k]!=v}=={str(PCB)}
    return r


def build(cli,cache,check):
    key=source()
    assert len(key['inputs'])==59 and key['kicad']=='10.0.6' and check==OUT.exists()
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L)as folder:
        root=Path(folder)
        pcb=issue(root)
        initial=sha(pcb)
        result=trial.refill(cli,pcb)
        assert not any(result[k]for k in ('violations','ignored_checks','unconnected_items','schematic_parity'))
        assert sha(pcb)==EXPECTED==sha(cache/'board/return/PowerControl_B.kicad_pcb')
        print('return_issue.py refill',EXPECTED,flush=True)
        rows=files(root)
        assert len(rows)==59 and set(rows)==set(key['inputs'])
        assert {k for k,v in rows.items()if key['inputs'][k]!=v}=={str(PCB)}
        with patch.object(validate,'OUT',OUT if check else root):
            data=validate.validate(cli,'power',root)
        assert rows==files(root) and data['board_hash']==EXPECTED and key==source()
        if not check:
            stage=root/'proposed'
            for k in rows:
                to=stage/k
                to.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(root/k,to)
            contracts(stage)
            assert not OUT.exists()and files(stage)==rows
            stage.rename(OUT)
        for k in data['libraries']:
            path=(OUT/'power'/k.split('/',1)[1]).resolve()
            assert path.is_file()or path.is_dir()
            data['libraries'][k]=str(path.relative_to(L.parents[2]))
        for k in ('sch','pcb'):
            assert not data['checks'][k]['exit'] and not data['checks'][k]['violations']
        report=dict(**key,candidate=rows,readback=data,unfilled=initial,
            refill_severities=result['included_severities'],via=VIA,connection=END)
        publish(DOC,report,check)
    saved=verify()
    print('return_issue.py',len(saved['candidate']),saved['readback']['checks'],flush=True)


if __name__=='__main__':
    assert __debug__
    build(sys.argv[1],Path(sys.argv[2]),'--check'in sys.argv)
