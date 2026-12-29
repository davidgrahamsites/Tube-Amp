"""Reproduce the first layout. Keep only the measured limits and hashes after the revision."""
from pathlib import Path
import json,sys
from tempfile import TemporaryDirectory
from trial import V,L,BOARD,E,LOCK,read,sha,build,refill
from place import LIMITED
from fitting import board_fit,OUT,FLAGS
from receipts import INITIAL,baseline
def summary(path,unfilled,checks):
    assert sha(path)==INITIAL
    a=board_fit(path)
    assert min(a['plug_to_fixed_header'][0],a['plug_pairs'][0][0])<.5
    assert a['isolation']['min_web']<1.3
    return dict(candidate=INITIAL,parent=LOCK,unfilled=unfilled,checks=checks,
                plug_to_fixed_header=a['plug_to_fixed_header'],closest_plugs=a['plug_pairs'][0],
                center_stress=a['center_displacement']['0.25']['minimum'],
                web=a['isolation']['min_web'],reason='Header reserve below 0.50 mm. Thin web between two adjacent cuts.',
                **FLAGS)

def main(cli,check):
    assert LIMITED
    target=E/'limited.json'
    if check:
        with TemporaryDirectory(prefix='.film-fit-',dir=L)as tmp:
            board=build(Path(tmp))
            pre=sha(board)
            d=refill(cli,board)
            checks={k:len(d[k])for k in ('violations','ignored_checks','unconnected_items','schematic_parity')}
            assert not any(checks.values())
            result=summary(board,pre,checks)
    else:
        d=baseline()
        pcb=d['readback']['checks']['pcb']
        assert not pcb['exit']
        checks={k:pcb[k]for k in ('violations','ignored_checks','unconnected_items','schematic_parity')}
        assert not any(checks.values())
        result=summary(OUT/BOARD,d['unfilled'],checks)
        assert not target.exists()
        target.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    assert read(target)==result
    print('limited.py',result['candidate'],result['web'],result['closest_plugs'],flush=True)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in (['--record'],['--check'])
    main(sys.argv[1],sys.argv[2]=='--check')

