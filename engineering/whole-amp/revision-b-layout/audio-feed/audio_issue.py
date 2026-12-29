"""Prepare the Power project with the wider positive feed. Validate all sheets and the exact board."""
from audio_trace import *
import shutil
from unittest.mock import patch
validate=base.validate
DOC=E/'project.json'


def contracts(where):
    for loc in ('','power','library','library/Renegade_B1.pretty'):
        ref='../'*(1+len(Path(loc).parts))+'audio-feed/CONTEXT.md'
        (where/loc/'CONTEXT.md').write_text(f"""# Power supply trace review

## Inputs
Open the [positive supply comparison]({ref}). Keep the library paths relative to the Power project.

## Process
Recheck the revised positive audio feed, all enabled KiCad rules and the common pin assumptions.

## Outputs
These files form a single Power review candidate. Keep the original direct route for comparison.

## Human check
Find the In2 path from the via to J1102 pin 1. Check its gap at Q201 pin 3 and the connector orientation. Keep fabrication and power on hold.
""")


def issue(cli,model,verify):
    prior=base.verify()
    record=read(SIGN)
    target=model/'board'/EXTRA/PCB.name
    assert sha(target)==record['pcb_hash']==read(E/'paths.json')['pcb_hash']
    assert record['prior']==sha(PRIOR)and all(sha(L/k)==v for k,v in record['inputs'].items())
    assert read(E/'power-audit.json')['pcb_hash']==sha(target)
    files=[Path(__file__),SIGN,E/'power-audit.json',E/'power-geometry.json',E/'paths.json',base.DOC,
        Path(validate.__file__),Path(base.__file__),L/'film-heat/film_source.py']
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L)as folder:
        root=Path(folder)
        child=root
        assert NEXT.exists()==verify
        if not verify:
            pcb=stage(child,prior)
            assert sha(pcb)==record['before']
            shutil.copyfile(target,pcb)
            contracts(child)
        chosen=NEXT if verify else child
        rows=base.files(chosen)
        old=prior['candidate']
        assert len(rows)==59 and rows=={**old,str(PCB):sha(target)}
        with patch.object(validate,'OUT',chosen):result=validate.validate(cli,'power',root)
        assert result['board_hash']==sha(target) and rows==base.files(chosen)
        if not verify:
            final=root/'verified'
            for k in rows:
                dest=final/k
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(root/k,dest)
            contracts(final)
            assert base.files(final)==rows and not NEXT.exists()
            final.rename(NEXT)
        for k in result['libraries']:
            path=(NEXT/'power'/k.split('/',1)[1]).resolve()
            assert path.exists()
            result['libraries'][k]=str(path.relative_to(L.parents[2]))
        assert base.files(NEXT)==rows
        info=dict(factory={str(f.relative_to(L)):sha(f)for f in files},candidate=rows,prior=old,
           readback=result,inputs=record['inputs'],**HOLD)
        base.publish(DOC,info,verify)
    print('audio_issue.py',len(rows),result['checks'],flush=True)


if __name__=='__main__':
    assert __debug__
    issue(sys.argv[1],Path(sys.argv[2]),'--check'in sys.argv)
