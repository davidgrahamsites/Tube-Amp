"""Issue the separate design once. On replay, compare every byte with that design."""
import json,sys,subprocess,shutil
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from trial import inputs,build,refill,V,E,M,BOARD,L,LOCK,sha,read,CLAIM
from readback import inspect
from place import LIMITED
from receipts import INITIAL,baseline,receipt
sys.path.insert(0,str(L/'board-set'))
import validate

OUT=L/'film-review'

def inventory(folder):
    files={str(x.relative_to(folder)):sha(x) for x in folder.rglob("*")if x.is_file() and x.parent!=folder
           and x.name not in ('CONTEXT.md','PowerControl_B.kicad_prl')}
    assert not any(x.is_symlink() for x in folder.rglob("*"))
    parent=inputs()
    assert files.keys()==parent.keys()
    assert {k for k,h in files.items()if parent[k]!=h}=={str(BOARD)}
    return dict(sorted(files.items()))

def contracts(folder):
    names={'':'Power film fit project','power':'Power and Control project','library':'Power library',
           'library/Renegade_B1.pretty':'Power footprints'}
    for part,title in names.items():
        path=folder/part
        assert path.is_dir()
        ref=('../'*(1+len(Path(part).parts)))+'film-fit/CONTEXT.md'
        (path/'CONTEXT.md').write_text(f"""# {title}

The Power layout owner maintains this design proposal.

## Inputs

Use the [Power film fit trial]({ref}) and the signed mated Power files.

## Process

Keep this folder with its parent project and the original local library structure. Check it with KiCad 10.0.6. Verify changed board geometry against the receipt. Do not replace the current board collection.

## Outputs

Keep the separate review design and its complete local dependencies. Keep the receipts in the trial folder.

## Human check

Compare J1106, the four Panasonic capacitors, the 17 isolation cuts and H4 with the drawing. Hold purchase, fabrication, assembly, connection and operation.
""")

def main(cli,check,replace):
    assert __debug__ and validate.VERSION=="10.0.6"
    assert not LIMITED and (check or replace)==OUT.is_dir()
    if replace:
        assert read(E/"limited.json")["candidate"]==INITIAL
        assert inventory(OUT)==baseline()["candidate"]
    with TemporaryDirectory(prefix='.film-fit-',dir=L)as t:
        stage=Path(t)
        source=inputs()
        board=build(stage)
        start=sha(board)
        print("issue.py checking all rules and the fresh zone fill",flush=True)
        result=refill(cli,board)
        for k in ('violations','ignored_checks','unconnected_items','schematic_parity'):
            assert not result[k],(k,result[k][:5])
        files=inventory(stage)
        print("issue.py candidate",files[str(BOARD)],flush=True)
        root=OUT if check else stage
        assert inventory(root)==files
        identity=inspect(cli,root,stage)
        print("issue.py read back",identity['moved_footprints'],"moves",identity['moved_lands'],"land sites",flush=True)
        with patch.object(validate,"OUT",root):
            status=validate.validate(cli,'power',stage)
        assert inventory(root)==files and source==inputs()
        assert files[str(BOARD)]==identity['candidate']==status['board_hash']
        if replace:
            assert inventory(OUT)==baseline()['candidate']
            assert status['board_hash']!=INITIAL
            subprocess.run([sys.executable,'-B',V/'fitting.py','--probe',board],check=True)
            board.replace(OUT/BOARD)
        elif not check:
            assert not OUT.exists()
            target=stage/'candidate'
            for k in files:
                to=target/k
                to.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(stage/k,to)
            contracts(target)
            assert inventory(target)==files
            target.rename(OUT)
        for key in status['libraries']:
            path=(OUT/'power'/key.split('/',1)[1]).resolve()
            assert path.exists()
            status['libraries'][key]=str(path.relative_to(L.parents[2]))
        assert files==inventory(OUT)
        factory=[V/q for q in ('place.py','trace.py','trial.py','issue.py','readback.py','limited.py','receipts.py')]
        factory += [L/'power-fit'/q for q in ('fit_native.py','pincheck.py')]
        factory += [L/'board-set/validate.py']
        record=dict(parent=LOCK,feed_receipt=sha(CLAIM),inputs=source,candidate=files,unfilled=start,
                 readback=status,kicad=validate.VERSION,refill_severities=result['included_severities'],
                 factory={str(p.relative_to(L)):sha(p) for p in factory})
        receipt('identity',identity,check,replace)
        receipt('project',record,check,replace)
        print('issue.py checked',len(files),'files',status['checks'],flush=True)

if __name__=='__main__':
    assert sys.argv[2:] in (['--issue'],['--check'],['--replace-limited'])
    main(sys.argv[1],sys.argv[2]=='--check',sys.argv[2]=='--replace-limited')

