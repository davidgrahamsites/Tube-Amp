"""Replace the single failed Power route after an independent refill. Preserve both controls."""
from contextlib import contextmanager
from copy import deepcopy
from integrate_boards import HERE,L,E,ROOT,CHECK,files,sha,read,HOLD,TemporaryDirectory,validate,Path,sys,patch
import json,shutil,subprocess
sys.path.insert(0,str(L/'feed-width'))
import width
BOARD=width.BOARD
POWER=ROOT/BOARD
EXPECTED='4bf7a5ee38d10ccb138a0d64a85fabec639f199164eabc7bd79aa8493522bd1b'
OUT=E/'revised.json'
IDENT=E/'power-positions.json'
REJECT=E/'breaker.json'


def base():
    previous=read(CHECK)
    sources,records=files()
    assert previous['trials']==records and all(sha(L/k)==v for k,v in previous['files'].items())
    assert previous['candidate'][str(BOARD)]==width.BASE==sha(width.ROOT/BOARD)==read(REJECT)['trial']
    assert previous['replay']and not any(previous[k]for k in HOLD)
    assert read(REJECT)['paths']['BRK_OUT']['trial-0.05']['worst_mohm']>25.
    assert all(sha(ROOT/k)==v for k,v in previous['candidate'].items()if k!=str(BOARD))
    assert not ROOT.is_symlink()and not any(p.is_symlink()for p in ROOT.rglob('*'))
    return previous


@contextmanager
def scratch():
    with TemporaryDirectory(prefix='.feedwidth-check-',dir=L)as d:
        folder=Path(d)
        yield folder


def replay(cli,folder):
    path=width.build(folder)
    assert sha(path)=='f5ec91d626db318cee8a52d8e401807f887bbc143134a52bfe94a8149ba6ab4a'
    result=width.refill(cli,path)
    assert sha(path)==EXPECTED
    print('corrected.py independent refill',sha(path),flush=True)
    return path,result


def prepare(cli,adopt):
    prior=base()
    with scratch()as stage:
        pcb,summary=replay(cli,stage)
        if adopt and sha(POWER)!=EXPECTED:
            assert sha(POWER)==width.BASE and not OUT.exists()
            assert not any('lck'in q.name or q.name.endswith('.lock') for q in POWER.parent.iterdir())
            assert all(sha(stage/k)==v for k,v in width.lock().items()if k!=str(BOARD))
            pcb.replace(POWER)
        assert sha(POWER)==EXPECTED
    with TemporaryDirectory()as folder,patch.object(validate,'OUT',ROOT):
        check=validate.validate(cli,'power',Path(folder))
    assert check==dict(prior['boards']['power'],board_hash=EXPECTED)
    assert base()==prior
    result=deepcopy(prior)
    result['boards']['power']=check
    result['candidate'][str(BOARD)]=EXPECTED
    original=L/'power-fit/evidence/identity.json'
    ref=read(original)
    assert ref['candidate']==width.BASE
    pins=dict(parent=sha(original),candidate=EXPECTED,moves=ref['moves'],no_connects=ref['no_connects'],**HOLD)
    result.update(control=sha(CHECK),refill=summary,correction_inputs={str(k.relative_to(L)):sha(k)for k in
        [Path(__file__),Path(width.__file__),L/'power-fit/fit_native.py',REJECT,CHECK,original]})
    for path,doc in [(IDENT,pins),(OUT,result)]:
        raw=json.dumps(doc,sort_keys=True,indent=1,allow_nan=False)+'\n'
        if adopt and not path.exists():path.write_text(raw)
        assert path.read_text()==raw
    print('corrected.py',len(result['candidate']),'files',sum(v['checks']['sch']['sheets']for v in result['boards'].values()),'sheets',sha(OUT))


def verify_control(cli):
    from integrate_boards import verify
    import integrate_boards as combined
    # Recreate the earlier input in a disposable sibling. Its Power board failed the 25 mΩ screen.
    prior=base()
    with TemporaryDirectory(prefix='.panel-control-',dir=L)as d:
        work=Path(d)
        for k,v in prior['candidate'].items():
            source=width.ROOT if k==str(BOARD)else ROOT
            (work/k).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/k,work/k)
            assert sha(work/k)==v
        with patch.object(combined,'ROOT',work),TemporaryDirectory()as logs,patch.object(validate,'OUT',work):
            assert combined.refill(cli)==(work/combined.NATIVE).read_bytes()
            for tag,r in prior['boards'].items():
                current=validate.validate(cli,tag,Path(logs))
                expected={k:v.replace('/mated-review/',f'/{work.name}/')for k,v in r['libraries'].items()}
                assert current==dict(r,libraries=expected)


if __name__=='__main__':
    assert __debug__ and sys.argv[2]in ('--control','--adopt','--check')
    if sys.argv[2]=='--control':verify_control(sys.argv[1])
    else:prepare(sys.argv[1],sys.argv[2]=='--adopt')
